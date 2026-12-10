"""MVP lexical retrieval over knowledge_chunks (placeholder for vector search)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from sqlalchemy.sql import Select
from sqlmodel import Session, col, select

from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument

_RETRIEVABLE_DOC_STATUS = "indexed"

_SECTION_TITLE_BOOST = 0.12
_KEYWORD_HIT_BOOST = 0.06
_KEYWORD_HIT_CAP = 0.24
_METADATA_HIT_BOOST = 0.04


@dataclass
class ChunkRetrievalItem:
    chunk_id: int
    doc_id: int
    title: str
    filename: str
    doc_type: str
    section_title: str | None
    chunk_text: str
    score: float
    match_reason: str
    metadata_json: str | None = None


@dataclass
class ChunkRetrievalResult:
    matched: bool
    query: str
    top_k: int
    results: list[ChunkRetrievalItem] = field(default_factory=list)


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _lexical_ratio(query: str, text: str) -> float:
    q = _normalize_text(query)
    t = _normalize_text(text)
    if not q or not t:
        return 0.0
    return SequenceMatcher(None, q, t).ratio()


def _parse_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if isinstance(parsed, list):
        return [str(x).strip() for x in parsed if str(x).strip()]
    return []


def _parse_metadata(raw: str | None) -> dict[str, str]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    if not isinstance(parsed, dict):
        return {}
    return {str(k): str(v) for k, v in parsed.items() if v is not None}


def _extract_keywords(query: str) -> list[str]:
    """Simple keyword tokens for Chinese/English queries without external segmenters."""
    normalized = _normalize_text(query)
    if not normalized:
        return []

    tokens: list[str] = []
    seen: set[str] = set()

    def add(token: str) -> None:
        t = token.strip().lower()
        if len(t) < 2 or t in seen:
            return
        seen.add(t)
        tokens.append(t)

    for part in re.split(r"[\s,，。！？；;、.!?]+", normalized):
        if not part:
            continue
        if re.fullmatch(r"[\u4e00-\u9fff]+", part):
            if len(part) <= 4:
                add(part)
            else:
                for size in (4, 3, 2):
                    for i in range(0, len(part) - size + 1):
                        add(part[i : i + size])
        else:
            add(part)

    return tokens


def _keyword_hits(query: str, keywords: list[str], *texts: str | None) -> tuple[int, list[str]]:
    normalized = _normalize_text(query)
    hit_terms: list[str] = []
    count = 0

    for kw in keywords:
        if kw and kw.lower() in normalized:
            count += 1
            hit_terms.append(f"query:{kw}")

    for text in texts:
        if not text:
            continue
        t = _normalize_text(text)
        for kw in keywords:
            if kw.lower() in t:
                count += 1
                hit_terms.append(f"text:{kw}")

    return count, hit_terms


def _score_chunk(
    query: str,
    keywords: list[str],
    chunk: KnowledgeChunk,
    doc: KnowledgeDocument,
) -> tuple[float, str]:
    chunk_text = (chunk.chunk_text or "").strip()
    section_title = chunk.section_title or ""
    kw_list = _parse_json_list(chunk.keywords)
    meta = _parse_metadata(chunk.metadata_json)
    meta_blob = " ".join(meta.values())

    base = _lexical_ratio(query, chunk_text)
    title_ratio = _lexical_ratio(query, section_title) if section_title else 0.0
    score = max(base, title_ratio * 0.85)

    reasons: list[str] = []
    if base > 0:
        reasons.append(f"text_ratio:{base:.3f}")
    if title_ratio > 0:
        reasons.append(f"title_ratio:{title_ratio:.3f}")

    if section_title and any(kw in section_title for kw in keywords):
        score = min(1.0, score + _SECTION_TITLE_BOOST)
        reasons.append("section_title_hit")

    hit_count, hit_terms = _keyword_hits(query, keywords, chunk_text, section_title, meta_blob, *kw_list)
    if hit_count:
        boost = min(_KEYWORD_HIT_CAP, hit_count * _KEYWORD_HIT_BOOST)
        score = min(1.0, score + boost)
        reasons.append("keyword:" + ",".join(sorted(set(hit_terms))[:6]))

    for kw in kw_list:
        if kw.lower() in _normalize_text(query):
            score = min(1.0, score + _METADATA_HIT_BOOST)
            reasons.append(f"chunk_keyword:{kw}")
            break

    if not reasons:
        reasons.append("low_signal")

    return score, ";".join(reasons)


def retrieval_candidate_rows_stmt() -> Select:
    """Chunks eligible for RAG: parent document must be indexed and enabled."""
    return (
        select(KnowledgeChunk, KnowledgeDocument)
        .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.doc_id)
        .where(KnowledgeDocument.status == _RETRIEVABLE_DOC_STATUS)
        .where(KnowledgeDocument.enabled.is_(True))
        .where(col(KnowledgeChunk.chunk_text) != "")
    )


def find_deleted_chunk_retrieval_leaks(session: Session, *, sample_limit: int = 8) -> list[str]:
    """Regression guard: deleted/disabled document chunks must never rank in retrieval."""
    errors: list[str] = []
    ineligible_docs = list(
        session.exec(
            select(KnowledgeDocument)
            .where(
                (KnowledgeDocument.status != _RETRIEVABLE_DOC_STATUS)
                | (KnowledgeDocument.enabled.is_(False))
            )
            .order_by(col(KnowledgeDocument.updated_at).desc())
            .limit(sample_limit)
        ).all()
    )

    for doc in ineligible_docs:
        if doc.id is None:
            continue
        chunks = list(
            session.exec(
                select(KnowledgeChunk)
                .where(KnowledgeChunk.doc_id == doc.id)
                .where(col(KnowledgeChunk.chunk_text) != "")
                .order_by(KnowledgeChunk.chunk_index)
            ).all()
        )
        for chunk in chunks:
            if chunk.id is None:
                continue
            probe = (chunk.section_title or doc.title or "").strip()
            if not probe:
                continue
            result = retrieve_chunks(f"{probe}适合什么阶段？", session, top_k=8)
            hit_ids = {item.chunk_id for item in result.results}
            if chunk.id in hit_ids:
                errors.append(
                    "ineligible document chunk still retrievable: "
                    f"doc_id={doc.id} chunk_id={chunk.id} status={doc.status!r} "
                    f"enabled={doc.enabled} probe={probe!r}"
                )
    return errors


def retrieve_chunks(query: str, session: Session, top_k: int = 3) -> ChunkRetrievalResult:
    """Return top lexical matches from indexed, enabled knowledge documents."""
    keywords = _extract_keywords(query)

    rows = session.exec(retrieval_candidate_rows_stmt()).all()

    scored: list[tuple[float, int, ChunkRetrievalItem]] = []

    for chunk, doc in rows:
        chunk_text = (chunk.chunk_text or "").strip()
        if not chunk_text:
            continue

        score, match_reason = _score_chunk(query, keywords, chunk, doc)
        if score <= 0:
            continue

        item = ChunkRetrievalItem(
            chunk_id=chunk.id,  # type: ignore[arg-type]
            doc_id=doc.id,  # type: ignore[arg-type]
            title=doc.title,
            filename=doc.filename,
            doc_type=doc.doc_type,
            section_title=chunk.section_title,
            chunk_text=chunk_text,
            score=score,
            match_reason=match_reason,
            metadata_json=chunk.metadata_json,
        )
        scored.append((score, chunk.chunk_index, item))

    scored.sort(key=lambda row: (-row[0], row[1]))
    top = [item for _, _, item in scored[: max(1, top_k)]]

    if not top or top[0].score <= 0:
        return ChunkRetrievalResult(matched=False, query=query, top_k=top_k, results=[])

    return ChunkRetrievalResult(matched=True, query=query, top_k=top_k, results=top)
