"""FastAPI router for Hybrid RAG document ingestion, management, and Q&A."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from typing import Literal

from app.auth import get_current_user
from app.db import get_supabase
from app.engine.rag.ingestion import delete_document, ingest_document, list_documents
from app.engine.rag.pipeline import answer_question
from app.rate_limit import check_and_record

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/rag", tags=["rag"])

_INGEST_RATE_MAX_PER_HOUR = 20
_INGEST_RATE_MIN_SECONDS = 5
_QUERY_RATE_MAX_PER_HOUR = 30
_QUERY_RATE_MIN_SECONDS = 2


class RagQueryIn(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    portfolio_id: Optional[str] = None
    top_k: int = Field(default=5, ge=1, le=10)
    mode: Literal["hybrid", "dense", "lexical"] = "hybrid"
    use_multi_query: bool = True
    use_rerank: bool = True


def _get_language(request: Request) -> str:
    lang = request.query_params.get("lang", "").strip().lower()
    if lang in ("en", "he"):
        return lang
    lang_hdr = request.headers.get("x-app-language", "").strip().lower()
    if lang_hdr in ("en", "he"):
        return lang_hdr
    return "en"


def _verify_portfolio_ownership(supabase, portfolio_id: str, user_id: str) -> None:
    resp = (
        supabase.table("portfolios")
        .select("id")
        .eq("id", portfolio_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not resp.data:
        raise HTTPException(404, "Portfolio not found")


@router.post("/documents")
async def upload_rag_document(
    file: UploadFile = File(...),
    portfolio_id: Optional[str] = Form(None),
    ticker: Optional[str] = Form(None),
    doc_type: str = Form("research"),
    title: Optional[str] = Form(None),
    user=Depends(get_current_user),
):
    check_and_record(
        user_id=user["id"],
        key="rag_ingest",
        max_per_hour=_INGEST_RATE_MAX_PER_HOUR,
        min_seconds_between=_INGEST_RATE_MIN_SECONDS,
    )

    clean_portfolio_id = portfolio_id.strip() if portfolio_id and portfolio_id.strip() else None
    if clean_portfolio_id:
        _verify_portfolio_ownership(get_supabase(), clean_portfolio_id, user["id"])

    raw = await file.read()
    if not raw:
        raise HTTPException(400, "Empty file")

    try:
        return ingest_document(
            user_id=user["id"],
            filename=file.filename or "document.txt",
            data=raw,
            portfolio_id=clean_portfolio_id,
            ticker=ticker,
            doc_type=doc_type or "research",
            title=title,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/documents")
def get_rag_documents(
    portfolio_id: Optional[str] = None,
    user=Depends(get_current_user),
):
    clean_portfolio_id = portfolio_id.strip() if portfolio_id and portfolio_id.strip() else None
    if clean_portfolio_id:
        _verify_portfolio_ownership(get_supabase(), clean_portfolio_id, user["id"])
    return list_documents(user_id=user["id"], portfolio_id=clean_portfolio_id)


@router.delete("/documents/{document_id}")
def remove_rag_document(document_id: str, user=Depends(get_current_user)):
    deleted = delete_document(user_id=user["id"], document_id=document_id)
    if not deleted:
        raise HTTPException(404, "Document not found")
    return {"deleted": True, "document_id": document_id}


@router.post("/query")
def query_rag(
    payload: RagQueryIn,
    request: Request,
    user=Depends(get_current_user),
):
    check_and_record(
        user_id=user["id"],
        key="rag_query",
        max_per_hour=_QUERY_RATE_MAX_PER_HOUR,
        min_seconds_between=_QUERY_RATE_MIN_SECONDS,
    )

    clean_portfolio_id = (
        payload.portfolio_id.strip() if payload.portfolio_id and payload.portfolio_id.strip() else None
    )
    if clean_portfolio_id:
        _verify_portfolio_ownership(get_supabase(), clean_portfolio_id, user["id"])

    language = _get_language(request)
    return answer_question(
        user_id=user["id"],
        question=payload.question.strip(),
        portfolio_id=clean_portfolio_id,
        top_k=payload.top_k,
        mode=payload.mode,
        use_multi_query=payload.use_multi_query,
        use_rerank=payload.use_rerank,
        language=language,
    )
