"""Embedding client using google-genai with L2 normalization and tenacity retry."""

from functools import lru_cache
import logging
import math
from typing import List

from google import genai
from tenacity import retry, stop_after_attempt, wait_exponential
from app.config import EMBEDDING_DIM, EMBEDDING_MODEL, GOOGLE_API_KEY

logger = logging.getLogger(__name__)


@lru_cache
def _get_genai_client() -> genai.Client:
    if not GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY is not configured for embeddings")
    return genai.Client(api_key=GOOGLE_API_KEY)


def _l2_normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-12:
        return list(vec)
    return [float(v / norm) for v in vec]


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
def _embed_batch(contents: List[str], task_type: str) -> List[List[float]]:
    client = _get_genai_client()
    resp = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=contents,
        config={"output_dimensionality": EMBEDDING_DIM, "task_type": task_type},
    )
    return [_l2_normalize(list(emb.values)) for emb in resp.embeddings]


def embed_documents(texts: List[str]) -> List[List[float]]:
    """Embed a list of document chunks using RETRIEVAL_DOCUMENT task type."""
    if not texts:
        return []
    cleaned = [t if t.strip() else " " for t in texts]
    return _embed_batch(cleaned, task_type="RETRIEVAL_DOCUMENT")


def embed_query(text: str) -> List[float]:
    """Embed a single user search query using RETRIEVAL_QUERY task type."""
    q = text.strip() or " "
    return _embed_batch([q], task_type="RETRIEVAL_QUERY")[0]
