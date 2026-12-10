"""MVP Markdown chunking for knowledge base ingestion."""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING_LINE = re.compile(r"^#{1,6}\s+(.+?)\s*$")
_MIN_CHARS = 800
_MAX_CHARS = 1200


@dataclass(frozen=True)
class ChunkDraft:
    chunk_text: str
    section_title: str | None


def _strip_chunk(text: str) -> str:
    return text.strip()


def _split_long_text(text: str, *, min_chars: int, max_chars: int) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        return []

    parts: list[str] = []
    current: list[str] = []
    current_len = 0

    def flush() -> None:
        nonlocal current, current_len
        if current:
            parts.append("\n\n".join(current))
            current = []
            current_len = 0

    for para in paragraphs:
        para_len = len(para)
        extra = 2 if current else 0
        if para_len > max_chars:
            flush()
            start = 0
            while start < para_len:
                parts.append(para[start : start + max_chars])
                start += max_chars
            continue
        if current and current_len + extra + para_len > max_chars:
            flush()
        current.append(para)
        current_len += extra + para_len

    flush()

    merged: list[str] = []
    buffer = ""
    for part in parts:
        if not buffer:
            buffer = part
            continue
        if len(buffer) + 2 + len(part) <= max_chars:
            buffer = f"{buffer}\n\n{part}"
        else:
            if len(buffer) >= min_chars or not merged:
                merged.append(buffer)
            else:
                merged[-1] = f"{merged[-1]}\n\n{buffer}"
            buffer = part
    if buffer:
        if merged and len(buffer) < min_chars and len(merged[-1]) + 2 + len(buffer) <= max_chars:
            merged[-1] = f"{merged[-1]}\n\n{buffer}"
        else:
            merged.append(buffer)

    return [p for p in merged if _strip_chunk(p)]


def _sections_from_markdown(content: str) -> list[tuple[str | None, str]]:
    lines = content.splitlines()
    has_heading = any(_HEADING_LINE.match(line) for line in lines)

    if not has_heading:
        body = _strip_chunk(content)
        return [(None, body)] if body else []

    sections: list[tuple[str | None, str]] = []
    current_title: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_lines, current_title
        body = _strip_chunk("\n".join(current_lines))
        if body or current_title is not None:
            sections.append((current_title, body))
        current_lines = []

    for line in lines:
        match = _HEADING_LINE.match(line)
        if match:
            flush()
            current_title = match.group(1).strip()
        else:
            current_lines.append(line)
    flush()
    return [(t, b) for t, b in sections if _strip_chunk(b)]


def chunk_markdown(
    content: str,
    *,
    min_chars: int = _MIN_CHARS,
    max_chars: int = _MAX_CHARS,
) -> list[ChunkDraft]:
    """Split Markdown into chunks for storage."""
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    sections = _sections_from_markdown(normalized)

    drafts: list[ChunkDraft] = []
    for section_title, body in sections:
        body = _strip_chunk(body)
        if not body:
            continue
        if len(body) <= max_chars:
            drafts.append(ChunkDraft(chunk_text=body, section_title=section_title))
            continue
        for piece in _split_long_text(body, min_chars=min_chars, max_chars=max_chars):
            drafts.append(ChunkDraft(chunk_text=piece, section_title=section_title))

    return [d for d in drafts if _strip_chunk(d.chunk_text)]
