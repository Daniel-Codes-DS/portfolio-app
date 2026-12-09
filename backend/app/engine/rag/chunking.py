"""Recursive section-aware text chunking for financial documents."""

import re
from typing import Dict, List

_MD_HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$")


def _is_heading_line(line: str) -> str | None:
    """Return heading text if line looks like a Markdown or section header."""
    stripped = line.strip()
    if not stripped or len(stripped) > 80:
        return None
    md_match = _MD_HEADING_RE.match(stripped)
    if md_match:
        return md_match.group(1).strip()
    # Short line ending without sentence punctuation that looks like a title
    if stripped[-1] not in ".!?;:," and len(stripped) >= 3:
        alpha_chars = [ch for ch in stripped if ch.isalpha()]
        if alpha_chars:
            upper_ratio = sum(1 for ch in alpha_chars if ch.isupper()) / len(alpha_chars)
            words = stripped.split()
            title_like = len(words) <= 8 and all(w[:1].isupper() or not w[:1].isalpha() for w in words)
            if upper_ratio >= 0.65 or title_like:
                return stripped
    return None


def _split_recursive(text: str, chunk_size: int, separators: tuple[str, ...]) -> List[str]:
    """Split text recursively down separator hierarchy until each piece <= chunk_size."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    if not separators:
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    sep = separators[0]
    parts = text.split(sep)
    if len(parts) == 1:
        return _split_recursive(text, chunk_size, separators[1:])

    pieces: List[str] = []
    for idx, part in enumerate(parts):
        segment = part if idx == len(parts) - 1 else part + sep
        if len(segment) > chunk_size:
            pieces.extend(_split_recursive(segment, chunk_size, separators[1:]))
        elif segment.strip():
            pieces.append(segment)
    return pieces


def chunk_pages(
    pages: List[Dict],
    chunk_size: int = 900,
    overlap: int = 150,
) -> List[Dict]:
    """
    Chunk extracted pages into overlapping section-aware chunks.
    Returns list of {"content": str, "page_num": int, "section": str}.
    """
    chunks: List[Dict] = []
    current_section = ""

    for page in pages:
        page_num = int(page.get("page_num", 1))
        raw_text = (page.get("text") or "").strip()
        if not raw_text:
            continue

        # Track section headers across paragraphs while splitting each page
        paragraphs = [p for p in raw_text.split("\n\n") if p.strip()]
        units: List[tuple[str, str]] = []
        for para in paragraphs:
            for line in para.splitlines():
                heading = _is_heading_line(line)
                if heading:
                    current_section = heading
            for piece in _split_recursive(para, chunk_size, ("\n\n", "\n", ". ", " ")):
                units.append((piece.strip(), current_section))

        buffer = ""
        buffer_section = current_section
        for piece, sec in units:
            if not piece:
                continue
            if not buffer:
                buffer = piece
                buffer_section = sec
                continue

            candidate = f"{buffer}\n{piece}"
            if len(candidate) <= chunk_size:
                buffer = candidate
                if sec:
                    buffer_section = sec
            else:
                if len(buffer.strip()) >= 40:
                    chunks.append(
                        {
                            "content": buffer.strip(),
                            "page_num": page_num,
                            "section": buffer_section,
                        }
                    )
                tail = buffer[-overlap:].strip() if overlap > 0 and len(buffer) > overlap else ""
                buffer = f"{tail}\n{piece}".strip() if tail and len(f"{tail}\n{piece}") <= chunk_size else piece
                buffer_section = sec or buffer_section

        if buffer and len(buffer.strip()) >= 40:
            chunks.append(
                {
                    "content": buffer.strip(),
                    "page_num": page_num,
                    "section": buffer_section,
                }
            )

    return chunks
