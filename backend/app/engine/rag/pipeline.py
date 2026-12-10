"""End-to-end Advanced RAG pipeline: Multi-Query, Hybrid RRF, Reranking, Compression & Groundedness."""

import json
import logging
import re
import time
from typing import Dict, List, Optional

from google import genai
from app.config import FALLBACK_MODEL, GOOGLE_API_KEY, PRIMARY_MODEL, genai_model_name
from app.engine.rag.embeddings import embed_query
from app.engine.rag.hybrid_search import search
from app.engine.rag.reranker import compress, rerank, resolve_reranker_mode

logger = logging.getLogger(__name__)

_CITATION_RE = re.compile(r"\[(\d+)\]")
_NUMBER_RE = re.compile(r"(?<!\[)\b\d[\d,]*(?:\.\d+)?%?(?!\])")
_HEBREW_RE = re.compile(r"[\u0590-\u05FF]")


def _generate_multi_queries(question: str) -> List[str]:
    """Generate 3 alternative search queries (including English variant for Hebrew questions)."""
    if not GOOGLE_API_KEY:
        return [question]

    has_hebrew = bool(_HEBREW_RE.search(question))
    lang_note = (
        "Since the question is in Hebrew and financial filings are often in English, "
        "include at least 2 concise English search queries alongside 1 Hebrew query."
        if has_hebrew
        else "Produce 3 diverse concise search phrasings using financial synonyms."
    )
    prompt = (
        f"{lang_note}\n"
        f"Question: {question}\n\n"
        'Return ONLY a JSON array of 3 strings, e.g. ["q1", "q2", "q3"].'
    )
    try:
        client = genai.Client(api_key=GOOGLE_API_KEY)
        resp = client.models.generate_content(
            model=genai_model_name(PRIMARY_MODEL),
            contents=prompt,
            config={"temperature": 0.2},
        )
        raw = (resp.text or "").strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.lower().startswith("json"):
                raw = raw[4:].strip()
        variants = json.loads(raw)
        if isinstance(variants, list):
            cleaned = [str(v).strip() for v in variants if str(v).strip()][:3]
            if cleaned:
                # Always keep the original question first
                out = [question]
                for v in cleaned:
                    if v not in out:
                        out.append(v)
                return out[:4]
    except Exception as exc:
        logger.warning("Multi-query expansion failed (%s); using original query", exc)
    return [question]


def _fuse_rrf(result_lists: List[List[Dict]], rrf_k: int = 60, limit: int = 20) -> List[Dict]:
    """Fuse ranked chunk lists across multiple query expansions using Reciprocal Rank Fusion."""
    scores: Dict[str, float] = {}
    best_item: Dict[str, Dict] = {}

    for results in result_lists:
        for rank, item in enumerate(results, start=1):
            cid = str(item.get("id"))
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (rrf_k + rank)
            if cid not in best_item:
                best_item[cid] = dict(item)

    fused = []
    for cid, total_score in sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:limit]:
        entry = best_item[cid]
        entry["multi_rrf_score"] = total_score
        fused.append(entry)
    return fused


def _evaluate_groundedness(answer: str, sources: List[Dict], full_contents: List[str]) -> tuple[float, List[str]]:
    """Verify citation bounds and numeric grounding against retrieved source text."""
    warnings: List[str] = []
    max_idx = len(sources)

    cited_nums = [int(m) for m in _CITATION_RE.findall(answer)]
    invalid_cites = [n for n in cited_nums if n < 1 or n > max_idx]
    if not cited_nums:
        citation_ok = 0.0
        warnings.append("התשובה אינה כוללת ציטוטי מקור [n]" if max_idx > 0 else "אין מקורות לציטוט")
    elif invalid_cites:
        citation_ok = 0.0
        warnings.append(f"זוהו הפניות למקור לא קיים: {sorted(set(invalid_cites))}")
    else:
        citation_ok = 1.0

    # Extract multi-digit / decimal / percentage numbers outside [n] markers
    ans_no_cites = _CITATION_RE.sub("", answer)
    raw_nums = _NUMBER_RE.findall(ans_no_cites)
    nums = [n for n in raw_nums if len(n.replace(",", "").replace(".", "").replace("%", "")) >= 2 or "%" in n or "." in n]

    if not nums:
        numeric_ratio = 1.0
    else:
        ctx_norm = " ".join(full_contents).replace(",", "")
        found = 0
        missing = []
        for num in nums:
            clean = num.replace(",", "")
            if clean in ctx_norm or clean.rstrip("%") in ctx_norm:
                found += 1
            else:
                missing.append(num)
        numeric_ratio = found / len(nums)
        if missing:
            warnings.append(f"מספרים בתשובה שלא אומתו במדויק במקורות: {', '.join(missing[:5])}")

    score = round(0.5 * citation_ok + 0.5 * numeric_ratio, 3)
    return score, warnings


def answer_question(
    user_id: str,
    question: str,
    portfolio_id: Optional[str] = None,
    top_k: int = 5,
    mode: str = "hybrid",
    use_multi_query: bool = True,
    use_rerank: bool = True,
    language: str = "he",
) -> Dict:
    """Run full Hybrid RAG pipeline and return cited, groundedness-checked answer."""
    t0 = time.perf_counter()
    queries = _generate_multi_queries(question) if use_multi_query else [question]

    result_lists: List[List[Dict]] = []
    for q in queries:
        q_emb = embed_query(q)
        hits = search(
            user_id=user_id,
            query_text=q,
            query_embedding=q_emb,
            portfolio_id=portfolio_id,
            k=20,
            mode=mode,
        )
        if hits:
            result_lists.append(hits)

    fused = _fuse_rrf(result_lists, limit=20) if len(result_lists) > 1 else (result_lists[0][:20] if result_lists else [])

    if not fused:
        no_docs_msg = (
            "לא נמצאו מסמכים רלוונטיים במאגר עבור שאלה זו. ניתן להעלות דוחות PDF או קובצי טקסט כדי לתחקר אותם."
            if language == "he"
            else "No relevant documents were found for this question. Upload PDF or text documents to query them."
        )
        return {
            "answer": no_docs_msg,
            "sources": [],
            "groundedness": 1.0,
            "warnings": [],
            "queries_used": queries,
            "reranker_used": "none",
            "latency_ms": int((time.perf_counter() - t0) * 1000),
        }

    if use_rerank:
        reranked = rerank(question, fused, top_k=top_k)
        reranker_used = resolve_reranker_mode()
    else:
        reranked = [dict(c, rerank_score=float(c.get("rrf_score") or 0.0)) for c in fused[:top_k]]
        reranker_used = "none"

    sources: List[Dict] = []
    context_blocks: List[str] = []
    full_contents: List[str] = []

    for idx, chunk in enumerate(reranked, start=1):
        meta = chunk.get("metadata") or {}
        source_name = meta.get("source_name") or "מסמך"
        page_num = meta.get("page_num") or 1
        section = meta.get("section") or ""
        raw_content = chunk.get("content") or ""
        compressed = compress(question, raw_content, max_sentences=4)

        full_contents.append(raw_content)
        context_blocks.append(f"[{idx}] ({source_name}, עמ' {page_num})\n{compressed}")
        sources.append(
            {
                "n": idx,
                "document_id": chunk.get("document_id"),
                "source_name": source_name,
                "ticker": chunk.get("ticker"),
                "page_num": page_num,
                "section": section,
                "snippet": compressed,
                "rerank_score": round(float(chunk.get("rerank_score") or 0.0), 4),
                "rrf_score": round(float(chunk.get("rrf_score") or 0.0), 4),
            }
        )

    lang_rule = (
        "Write the answer entirely in HEBREW (professional financial Hebrew; keep English ticker symbols/metrics as-is)."
        if language == "he"
        else "Write the answer entirely in clear, professional ENGLISH."
    )
    not_found_phrase = (
        "המידע אינו מופיע במסמכים שהועלו."
        if language == "he"
        else "This information does not appear in the uploaded documents."
    )
    prompt = (
        "You are an institutional financial research assistant.\n"
        "STRICT RULES:\n"
        "1. Answer ONLY using facts explicitly present in the numbered context passages below.\n"
        "2. Cite source numbers inline like [1] or [2] immediately after every factual claim or number.\n"
        f"3. If the context does not contain the answer, state: \"{not_found_phrase}\"\n"
        "4. Use strictly descriptive-analytical language. NEVER give buy/sell instructions or personal investment advice.\n"
        f"5. {lang_rule}\n\n"
        f"Context:\n{chr(10).join(context_blocks)}\n\n"
        f"Question: {question}"
    )

    client = genai.Client(api_key=GOOGLE_API_KEY)
    try:
        resp = client.models.generate_content(
            model=genai_model_name(PRIMARY_MODEL),
            contents=prompt,
            config={"temperature": 0.2},
        )
    except Exception as exc:
        logger.warning("RAG primary model failed (%s); retrying with fallback %s", exc, FALLBACK_MODEL)
        resp = client.models.generate_content(
            model=genai_model_name(FALLBACK_MODEL),
            contents=prompt,
            config={"temperature": 0.2},
        )
    answer_text = (resp.text or "").strip() or not_found_phrase

    groundedness, warnings = _evaluate_groundedness(answer_text, sources, full_contents)
    latency_ms = int((time.perf_counter() - t0) * 1000)

    return {
        "answer": answer_text,
        "sources": sources,
        "groundedness": groundedness,
        "warnings": warnings,
        "queries_used": queries,
        "reranker_used": reranker_used,
        "latency_ms": latency_ms,
    }
