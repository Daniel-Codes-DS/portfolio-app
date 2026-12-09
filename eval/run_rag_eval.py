"""Evaluation harness comparing dense, lexical, hybrid (RRF), and hybrid+rerank RAG."""

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Dict, List

# Allow execution from repo root or backend/
_THIS_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _THIS_DIR.parent
_BACKEND_DIR = _REPO_ROOT / "backend"
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

from app.db import get_supabase  # noqa: E402
from app.engine.rag.embeddings import embed_query  # noqa: E402
from app.engine.rag.hybrid_search import search  # noqa: E402
from app.engine.rag.ingestion import delete_document, ingest_document, list_documents  # noqa: E402
from app.engine.rag.pipeline import answer_question  # noqa: E402
from app.engine.rag.reranker import rerank, resolve_reranker_mode  # noqa: E402

DEFAULT_EVAL_USER_ID = "3c836d52-57ee-4202-bc6f-2de1dae8e4c1"
CORPUS_DIR = _THIS_DIR / "corpus"
GOLDEN_PATH = _THIS_DIR / "golden_qa.json"
RESULTS_DIR = _THIS_DIR / "results"


def _verify_golden_evidence(qa_items: List[Dict]) -> None:
    """Assert every evidence substring exists verbatim in its expected corpus document."""
    cache: Dict[str, str] = {}
    for item in qa_items:
        doc_name = item["expected_doc"]
        if doc_name not in cache:
            path = CORPUS_DIR / doc_name
            assert path.exists(), f"Missing corpus file: {path}"
            cache[doc_name] = path.read_text(encoding="utf-8")
        ev = item["evidence"]
        assert ev in cache[doc_name], f"Evidence not found verbatim in {doc_name} for {item['id']}: {ev!r}"


def _ensure_corpus_ingested(user_id: str, reuse: bool) -> List[str]:
    existing = list_documents(user_id=user_id, portfolio_id=None)
    existing_by_title = {d["title"]: d["id"] for d in existing if (d.get("metadata") or {}).get("eval")}

    doc_ids: List[str] = []
    for md_path in sorted(CORPUS_DIR.glob("*.md")):
        title = md_path.name
        if reuse and title in existing_by_title:
            doc_ids.append(existing_by_title[title])
            print(f"[reuse] {title} ({existing_by_title[title]})")
            continue

        if title in existing_by_title:
            delete_document(user_id, existing_by_title[title])

        ticker = title.split("_")[0].upper() if title.split("_")[0] in ("voo", "aapl", "msft") else "BND"
        res = ingest_document(
            user_id=user_id,
            filename=title,
            data=md_path.read_bytes(),
            portfolio_id=None,
            ticker=ticker,
            doc_type="10k" if "10k" in title else "etf_factsheet",
            title=title,
            extra_metadata={"eval": True},
        )
        doc_ids.append(res["document_id"])
        print(f"[ingested] {title}: {res['chunk_count']} chunks -> {res['document_id']}")
        time.sleep(0.5)
    return doc_ids


def _compute_metrics(ranks: List[int | None], k: int = 5) -> Dict[str, float]:
    n = len(ranks)
    if n == 0:
        return {"recall_at_5": 0.0, "mrr_at_5": 0.0, "ndcg_at_5": 0.0}
    hits = sum(1 for r in ranks if r is not None and r <= k)
    mrr = sum((1.0 / r) for r in ranks if r is not None and r <= k) / n
    # Single binary relevant item per query -> IDCG = 1.0
    ndcg = sum((1.0 / math.log2(r + 1)) for r in ranks if r is not None and r <= k) / n
    return {
        "recall_at_5": round(hits / n, 4),
        "mrr_at_5": round(mrr, 4),
        "ndcg_at_5": round(ndcg, 4),
    }


def _find_evidence_rank(chunks: List[Dict], evidence: str) -> int | None:
    ev_low = evidence.lower()
    for idx, ch in enumerate(chunks, start=1):
        if ev_low in (ch.get("content") or "").lower():
            return idx
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate Hybrid RAG vs Dense/Lexical/Rerank")
    parser.add_argument("--user-id", default=DEFAULT_EVAL_USER_ID)
    parser.add_argument("--reuse", action="store_true", help="Reuse already ingested eval docs")
    parser.add_argument("--generate", type=int, default=10, help="Run full answer_question on N queries")
    parser.add_argument("--cleanup", action="store_true", help="Delete ingested eval docs when done")
    args = parser.parse_args()

    qa_items = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    _verify_golden_evidence(qa_items)
    print(f"Verified {len(qa_items)} golden QA evidence strings verbatim against corpus.")

    doc_ids = _ensure_corpus_ingested(args.user_id, reuse=args.reuse)

    modes = ["dense", "lexical", "hybrid", "hybrid+rerank"]
    ranks_by_mode: Dict[str, List[int | None]] = {m: [] for m in modes}

    print(f"Running retrieval evaluation across {len(qa_items)} queries (reranker={resolve_reranker_mode()})...")
    for idx, item in enumerate(qa_items, start=1):
        q = item["question"]
        ev = item["evidence"]
        q_emb = embed_query(q)

        for mode in ("dense", "lexical"):
            res = search(args.user_id, q, q_emb, portfolio_id=None, k=5, mode=mode)
            ranks_by_mode[mode].append(_find_evidence_rank(res, ev))

        hybrid_20 = search(args.user_id, q, q_emb, portfolio_id=None, k=20, mode="hybrid")
        ranks_by_mode["hybrid"].append(_find_evidence_rank(hybrid_20[:5], ev))

        reranked_5 = rerank(q, hybrid_20, top_k=5)
        ranks_by_mode["hybrid+rerank"].append(_find_evidence_rank(reranked_5, ev))

        if idx % 10 == 0:
            print(f"  processed {idx}/{len(qa_items)} queries...")
        time.sleep(0.25)

    retrieval_summary = {m: _compute_metrics(ranks_by_mode[m], k=5) for m in modes}

    # Optional end-to-end generation + groundedness evaluation
    gen_items = qa_items[: max(0, min(args.generate, len(qa_items)))]
    gen_records = []
    if gen_items:
        print(f"Running end-to-end generation + groundedness on {len(gen_items)} queries...")
        for item in gen_items:
            ans = answer_question(
                user_id=args.user_id,
                question=item["question"],
                portfolio_id=None,
                top_k=5,
                mode="hybrid",
                use_multi_query=True,
                use_rerank=True,
                language=item.get("language", "en"),
            )
            answer_low = (ans.get("answer") or "").lower()
            kw_list = item.get("answer_keywords") or []
            kw_hits = sum(1 for kw in kw_list if kw.lower() in answer_low)
            kw_rate = kw_hits / len(kw_list) if kw_list else 1.0
            gen_records.append(
                {
                    "id": item["id"],
                    "language": item.get("language", "en"),
                    "groundedness": ans.get("groundedness", 0.0),
                    "keyword_hit_rate": round(kw_rate, 3),
                    "warnings": ans.get("warnings", []),
                    "latency_ms": ans.get("latency_ms", 0),
                }
            )
            time.sleep(0.6)

    mean_groundedness = (
        round(sum(r["groundedness"] for r in gen_records) / len(gen_records), 4) if gen_records else None
    )
    mean_kw_hit = (
        round(sum(r["keyword_hit_rate"] for r in gen_records) / len(gen_records), 4) if gen_records else None
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "num_queries": len(qa_items),
        "reranker_mode": resolve_reranker_mode(),
        "retrieval": retrieval_summary,
        "generation": {
            "num_evaluated": len(gen_records),
            "mean_groundedness": mean_groundedness,
            "mean_keyword_hit_rate": mean_kw_hit,
            "details": gen_records,
        },
    }
    (RESULTS_DIR / "rag_eval_results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# Hybrid RAG Evaluation Report",
        "",
        f"- Queries: {len(qa_items)} (English + Hebrew)",
        f"- Reranker: `{resolve_reranker_mode()}`",
        "",
        "## Retrieval Comparison (@5)",
        "",
        "| Mode | Recall@5 | MRR@5 | NDCG@5 |",
        "| :--- | ---: | ---: | ---: |",
    ]
    for mode in modes:
        m = retrieval_summary[mode]
        lines.append(f"| {mode} | {m['recall_at_5']:.4f} | {m['mrr_at_5']:.4f} | {m['ndcg_at_5']:.4f} |")

    if gen_records:
        lines.extend(
            [
                "",
                "## Generation & Groundedness",
                "",
                f"- Evaluated queries: {len(gen_records)}",
                f"- Mean Groundedness: **{mean_groundedness:.4f}**",
                f"- Mean Answer Keyword Hit Rate: **{mean_kw_hit:.4f}**",
            ]
        )

    report_md = "\n".join(lines) + "\n"
    (RESULTS_DIR / "rag_eval_report.md").write_text(report_md, encoding="utf-8")
    print("\n" + report_md)

    if args.cleanup:
        for did in doc_ids:
            delete_document(args.user_id, did)
        print(f"Cleaned up {len(doc_ids)} eval documents.")


if __name__ == "__main__":
    main()
