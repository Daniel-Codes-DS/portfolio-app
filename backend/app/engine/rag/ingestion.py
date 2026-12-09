"""Document ingestion, PDF/text extraction, and chunk storage for RAG."""

import io
import logging
import os
import re
from typing import Dict, List, Optional

from app.db import get_supabase
from app.engine.rag.chunking import chunk_pages
from app.engine.rag.embeddings import embed_documents

logger = logging.getLogger(__name__)

MAX_DOC_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_CHUNKS_PER_DOC = 400
_EMBED_BATCH_SIZE = 50
_ONLY_PAGE_NUM_RE = re.compile(r"^\s*(?:page\s*)?\d{1,4}\s*$", re.IGNORECASE)


def _clean_page_text(raw: str) -> str:
    lines = []
    for line in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if _ONLY_PAGE_NUM_RE.match(line):
            continue
        lines.append(re.sub(r"[ \t]+", " ", line).strip())
    joined = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()


def extract_pages(filename: str, data: bytes) -> List[Dict]:
    """Extract cleaned text pages from PDF, TXT, or Markdown bytes."""
    ext = os.path.splitext(filename or "")[1].lower()
    if ext in (".txt", ".md"):
        text = _clean_page_text(data.decode("utf-8", errors="replace"))
        return [{"page_num": 1, "text": text}] if text else []

    if ext == ".pdf":
        pages: List[Dict] = []
        try:
            import fitz  # PyMuPDF

            with fitz.open(stream=data, filetype="pdf") as doc:
                for idx, page in enumerate(doc, start=1):
                    cleaned = _clean_page_text(page.get_text("text") or "")
                    if cleaned:
                        pages.append({"page_num": idx, "text": cleaned})
            return pages
        except ImportError:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            for idx, page in enumerate(reader.pages, start=1):
                cleaned = _clean_page_text(page.extract_text() or "")
                if cleaned:
                    pages.append({"page_num": idx, "text": cleaned})
            return pages

    raise ValueError(f"Unsupported file type '{ext}'. Supported: .pdf, .txt, .md")


def ingest_document(
    user_id: str,
    filename: str,
    data: bytes,
    portfolio_id: Optional[str] = None,
    ticker: Optional[str] = None,
    doc_type: str = "research",
    title: Optional[str] = None,
    extra_metadata: Optional[Dict] = None,
) -> Dict:
    """Extract, chunk, embed, and store a financial document in Supabase."""
    if len(data) > MAX_DOC_SIZE_BYTES:
        raise ValueError("File exceeds maximum allowed size of 10 MB")

    pages = extract_pages(filename, data)
    if not pages:
        raise ValueError("No readable text found in document")

    chunks = chunk_pages(pages)
    if not chunks:
        raise ValueError("Document produced no valid text chunks (minimum 40 characters)")
    if len(chunks) > MAX_CHUNKS_PER_DOC:
        raise ValueError(
            f"Document produced {len(chunks)} chunks, exceeding the {MAX_CHUNKS_PER_DOC} chunk limit"
        )

    clean_title = (title or os.path.basename(filename) or "document").strip()
    clean_ticker = ticker.strip().upper() if ticker and ticker.strip() else None
    doc_meta = {"filename": filename, "pages": len(pages), **(extra_metadata or {})}

    supabase = get_supabase()
    doc_resp = (
        supabase.table("financial_documents")
        .insert(
            {
                "user_id": user_id,
                "portfolio_id": portfolio_id,
                "ticker": clean_ticker,
                "title": clean_title,
                "doc_type": doc_type,
                "metadata": doc_meta,
                "status": "processing",
            }
        )
        .execute()
    )
    doc_id = doc_resp.data[0]["id"]

    try:
        all_embeddings: List[List[float]] = []
        texts = [c["content"] for c in chunks]
        for start in range(0, len(texts), _EMBED_BATCH_SIZE):
            batch = texts[start : start + _EMBED_BATCH_SIZE]
            all_embeddings.extend(embed_documents(batch))

        rows = []
        for idx, (chunk, emb) in enumerate(zip(chunks, all_embeddings)):
            rows.append(
                {
                    "document_id": doc_id,
                    "user_id": user_id,
                    "portfolio_id": portfolio_id,
                    "ticker": clean_ticker,
                    "chunk_index": idx,
                    "content": chunk["content"],
                    "metadata": {
                        "page_num": chunk["page_num"],
                        "section": chunk["section"],
                        "source_name": clean_title,
                        "doc_type": doc_type,
                    },
                    "embedding": emb,
                }
            )

        for start in range(0, len(rows), _EMBED_BATCH_SIZE):
            supabase.table("document_chunks").insert(rows[start : start + _EMBED_BATCH_SIZE]).execute()

        supabase.table("financial_documents").update(
            {
                "status": "ready",
                "metadata": {**doc_meta, "chunk_count": len(chunks)},
            }
        ).eq("id", doc_id).eq("user_id", user_id).execute()

        return {
            "document_id": doc_id,
            "title": clean_title,
            "ticker": clean_ticker,
            "doc_type": doc_type,
            "chunk_count": len(chunks),
            "pages": len(pages),
        }
    except Exception:
        try:
            supabase.table("financial_documents").update({"status": "failed"}).eq("id", doc_id).eq(
                "user_id", user_id
            ).execute()
        except Exception:
            logger.warning("Failed to mark document %s as failed", doc_id)
        raise


def list_documents(user_id: str, portfolio_id: Optional[str] = None) -> List[Dict]:
    """List user's financial documents (portfolio-specific + global when portfolio_id is given)."""
    supabase = get_supabase()
    query = supabase.table("financial_documents").select("*").eq("user_id", user_id)
    if portfolio_id:
        query = query.or_(f"portfolio_id.eq.{portfolio_id},portfolio_id.is.null")
    resp = query.order("created_at", desc=True).execute()
    return resp.data or []


def delete_document(user_id: str, document_id: str) -> bool:
    """Delete a financial document belonging to the authenticated user."""
    supabase = get_supabase()
    resp = (
        supabase.table("financial_documents")
        .delete()
        .eq("id", document_id)
        .eq("user_id", user_id)
        .execute()
    )
    return bool(resp.data)
