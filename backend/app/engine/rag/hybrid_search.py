"""Hybrid vector + full-text search via Supabase pgvector RPC (RRF)."""

import logging
from typing import Dict, List, Optional

from app.db import get_supabase

logger = logging.getLogger(__name__)
_VALID_MODES = {"dense", "lexical", "hybrid"}


def search(
    user_id: str,
    query_text: str,
    query_embedding: List[float],
    portfolio_id: Optional[str] = None,
    k: int = 20,
    mode: str = "hybrid",
) -> List[Dict]:
    """Execute hybrid, dense, or lexical search in Supabase filtered strictly by user_id."""
    resolved_mode = mode if mode in _VALID_MODES else "hybrid"
    supabase = get_supabase()
    params = {
        "query_text": query_text,
        "query_embedding": [float(x) for x in query_embedding],
        "match_user_id": user_id,
        "match_portfolio_id": portfolio_id,
        "match_count": int(k),
        "rrf_k": 60,
        "search_mode": resolved_mode,
    }
    resp = supabase.rpc("hybrid_search_chunks", params).execute()
    return resp.data or []
