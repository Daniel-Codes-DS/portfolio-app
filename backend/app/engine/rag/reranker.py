"""Reranking (local Cross-Encoder / cloud Gemini LLM) and contextual compression."""

import json
import logging
import re
from typing import Dict, List

from google import genai
from app.config import (
    CROSS_ENCODER_MODEL,
    GOOGLE_API_KEY,
    INFERENCE_MODE,
    PRIMARY_MODEL,
    RERANKER_MODE,
    genai_model_name,
)

logger = logging.getLogger(__name__)

_CROSS_ENCODER = None
_CROSS_ENCODER_UNAVAILABLE = False
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


def _can_use_cross_encoder() -> bool:
    if _CROSS_ENCODER_UNAVAILABLE:
        return False
    try:
        import sentence_transformers  # noqa: F401
        return True
    except ImportError:
        return False


def resolve_reranker_mode() -> str:
    """Resolve effective reranker mode from config and installed libraries."""
    if RERANKER_MODE in ("cross_encoder", "llm", "none"):
        if RERANKER_MODE == "cross_encoder" and not _can_use_cross_encoder():
            return "llm"
        return RERANKER_MODE
    # auto
    if INFERENCE_MODE == "local" and _can_use_cross_encoder():
        return "cross_encoder"
    return "llm"


def _get_cross_encoder():
    global _CROSS_ENCODER, _CROSS_ENCODER_UNAVAILABLE
    if _CROSS_ENCODER is not None:
        return _CROSS_ENCODER
    try:
        from sentence_transformers import CrossEncoder

        _CROSS_ENCODER = CrossEncoder(CROSS_ENCODER_MODEL)
        return _CROSS_ENCODER
    except Exception as exc:
        logger.warning("CrossEncoder unavailable (%s); falling back to LLM rerank", exc)
        _CROSS_ENCODER_UNAVAILABLE = True
        return None


def _llm_rerank(query: str, candidates: List[Dict], top_k: int) -> List[Dict]:
    if not GOOGLE_API_KEY:
        return candidates[:top_k]

    passages = "\n".join(
        f"[{i}] {(c.get('content') or '')[:600].replace(chr(10), ' ')}"
        for i, c in enumerate(candidates)
    )
    prompt = (
        "Score each passage's relevance to the query on a 0-10 integer scale.\n"
        f"Query: {query}\n\nPassages:\n{passages}\n\n"
        'Return ONLY valid JSON: {"scores": [s0, s1, ...]} with exact length '
        f"{len(candidates)}."
    )
    client = genai.Client(api_key=GOOGLE_API_KEY)
    resp = client.models.generate_content(
        model=genai_model_name(PRIMARY_MODEL),
        contents=prompt,
        config={"temperature": 0.0},
    )
    raw = (resp.text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
    parsed = json.loads(raw)
    scores = parsed.get("scores", [])
    if not isinstance(scores, list) or len(scores) != len(candidates):
        raise ValueError("LLM rerank returned mismatched score count")

    scored = []
    for cand, sc in zip(candidates, scores):
        item = dict(cand)
        item["rerank_score"] = float(sc)
        scored.append(item)
    scored.sort(key=lambda x: x["rerank_score"], reverse=True)
    return scored[:top_k]


def rerank(query: str, candidates: List[Dict], top_k: int = 5) -> List[Dict]:
    """Rerank retrieved candidates and attach `rerank_score`. Never raises."""
    if not candidates:
        return []
    mode = resolve_reranker_mode()
    if mode == "none":
        return [dict(c, rerank_score=float(c.get("rrf_score") or 0.0)) for c in candidates[:top_k]]

    try:
        if mode == "cross_encoder":
            model = _get_cross_encoder()
            if model is not None:
                pairs = [(query, c.get("content") or "") for c in candidates]
                scores = model.predict(pairs)
                scored = []
                for cand, sc in zip(candidates, scores):
                    item = dict(cand)
                    item["rerank_score"] = float(sc)
                    scored.append(item)
                scored.sort(key=lambda x: x["rerank_score"], reverse=True)
                return scored[:top_k]
        return _llm_rerank(query, candidates, top_k)
    except Exception as exc:
        logger.warning("Rerank failed (%s); preserving input order", exc)
        return [dict(c, rerank_score=float(c.get("rrf_score") or 0.0)) for c in candidates[:top_k]]


def compress(query: str, content: str, max_sentences: int = 4) -> str:
    """Contextual compression: keep sentences with highest query token overlap in original order."""
    text = (content or "").strip()
    if not text:
        return ""
    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    if len(sentences) <= max_sentences:
        return text

    q_tokens = {tok.lower() for tok in _TOKEN_RE.findall(query) if len(tok) > 1}
    if not q_tokens:
        return " ".join(sentences[:max_sentences])

    scored_indices = []
    for idx, sent in enumerate(sentences):
        s_tokens = {tok.lower() for tok in _TOKEN_RE.findall(sent) if len(tok) > 1}
        overlap = len(q_tokens & s_tokens)
        scored_indices.append((overlap, -idx, idx))

    scored_indices.sort(reverse=True)
    chosen = sorted(idx for _, _, idx in scored_indices[: max(1, max_sentences)])
    return " ".join(sentences[idx] for idx in chosen)
