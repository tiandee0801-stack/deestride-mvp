from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlmodel import Session, col, delete, select

from backend.app.core.database import get_session
from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from backend.app.schemas.knowledge import (
    KnowledgeDocDetailResponse,
    KnowledgeDocListItem,
    KnowledgeDocListResponse,
    KnowledgeDocStatusResponse,
    KnowledgeUploadResponse,
)
from backend.app.services.markdown_chunker import ChunkDraft, chunk_markdown

router = APIRouter(tags=["knowledge"])

_ALLOWED_SUFFIXES = {".md", ".markdown"}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _title_from_filename(filename: str) -> str:
    path = Path(filename)
    name = path.stem.strip()
    return name or "未命名文档"


def _validate_markdown_filename(filename: str | None) -> str:
    if not filename or not filename.strip():
        raise HTTPException(status_code=400, detail="filename is required")
    suffix = Path(filename).suffix.lower()
    if suffix not in _ALLOWED_SUFFIXES:
        raise HTTPException(status_code=400, detail="only .md and .markdown files are allowed")
    return filename


def _get_document_or_404(session: Session, doc_id: int) -> KnowledgeDocument:
    doc = session.get(KnowledgeDocument, doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="knowledge document not found")
    return doc


def _chunk_count_map(session: Session, doc_ids: list[int]) -> dict[int, int]:
    if not doc_ids:
        return {}
    rows = session.exec(
        select(KnowledgeChunk.doc_id, func.count())
        .where(col(KnowledgeChunk.doc_id).in_(doc_ids))
        .group_by(KnowledgeChunk.doc_id)
    ).all()
    return {int(doc_id): int(count) for doc_id, count in rows}


def _chunk_count(session: Session, doc_id: int) -> int:
    return _chunk_count_map(session, [doc_id]).get(doc_id, 0)


def _persist_chunks(
    session: Session,
    doc: KnowledgeDocument,
    drafts: list[ChunkDraft],
    *,
    now: datetime | None = None,
) -> int:
    timestamp = now or _utc_now()
    metadata_base = {
        "doc_type": doc.doc_type,
        "title": doc.title,
        "filename": doc.filename,
    }
    keywords_json = json.dumps([], ensure_ascii=False)

    for index, draft in enumerate(drafts):
        metadata = {**metadata_base, "section_title": draft.section_title}
        session.add(
            KnowledgeChunk(
                doc_id=doc.id,  # type: ignore[arg-type]
                chunk_text=draft.chunk_text,
                chunk_index=index,
                section_title=draft.section_title,
                embedding=None,
                keywords=keywords_json,
                metadata_json=json.dumps(metadata, ensure_ascii=False),
                created_at=timestamp,
                updated_at=timestamp,
            )
        )
    return len(drafts)


def _list_documents_stmt(
    *,
    status: str | None,
    doc_type: str | None,
    include_deleted: bool,
) -> select:
    stmt = select(KnowledgeDocument)
    if status is not None:
        stmt = stmt.where(KnowledgeDocument.status == status)
    if doc_type is not None:
        stmt = stmt.where(KnowledgeDocument.doc_type == doc_type)
    if not include_deleted:
        stmt = stmt.where(KnowledgeDocument.status != "deleted")
    return stmt


@router.get("/docs", response_model=KnowledgeDocListResponse)
def list_knowledge_documents(
    session: Annotated[Session, Depends(get_session)],
    status: str | None = Query(default=None),
    doc_type: str | None = Query(default=None),
    include_deleted: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> KnowledgeDocListResponse:
    base = _list_documents_stmt(
        status=status,
        doc_type=doc_type,
        include_deleted=include_deleted,
    )

    total = session.exec(
        select(func.count()).select_from(base.subquery())
    ).one()

    docs = list(
        session.exec(
            base.order_by(col(KnowledgeDocument.updated_at).desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )

    counts = _chunk_count_map(session, [doc.id for doc in docs if doc.id is not None])  # type: ignore[misc]

    items = [
        KnowledgeDocListItem(
            id=doc.id,  # type: ignore[arg-type]
            title=doc.title,
            filename=doc.filename,
            doc_type=doc.doc_type,
            status=doc.status,
            version=doc.version,
            created_by=doc.created_by,
            enabled=doc.enabled,
            created_at=doc.created_at,
            updated_at=doc.updated_at,
            chunk_count=counts.get(doc.id, 0),  # type: ignore[arg-type]
        )
        for doc in docs
    ]

    return KnowledgeDocListResponse(items=items, total=int(total), limit=limit, offset=offset)


@router.get("/docs/{doc_id}", response_model=KnowledgeDocDetailResponse)
def get_knowledge_document(
    doc_id: int,
    session: Annotated[Session, Depends(get_session)],
) -> KnowledgeDocDetailResponse:
    doc = _get_document_or_404(session, doc_id)
    chunks = list(
        session.exec(
            select(KnowledgeChunk)
            .where(KnowledgeChunk.doc_id == doc_id)
            .order_by(KnowledgeChunk.chunk_index)
        ).all()
    )
    return KnowledgeDocDetailResponse(
        id=doc.id,  # type: ignore[arg-type]
        title=doc.title,
        filename=doc.filename,
        content=doc.content,
        doc_type=doc.doc_type,
        status=doc.status,
        version=doc.version,
        created_by=doc.created_by,
        enabled=doc.enabled,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        chunk_count=len(chunks),
        chunks=chunks,
    )


@router.delete("/docs/{doc_id}", response_model=KnowledgeDocStatusResponse)
def delete_knowledge_document(
    doc_id: int,
    session: Annotated[Session, Depends(get_session)],
) -> KnowledgeDocStatusResponse:
    """Soft-delete: mark document deleted/disabled; keep chunks for coach history."""
    doc = _get_document_or_404(session, doc_id)
    chunk_count = _chunk_count(session, doc_id)

    doc.status = "deleted"
    doc.enabled = False
    doc.updated_at = _utc_now()
    session.add(doc)
    session.commit()

    return KnowledgeDocStatusResponse(doc_id=doc_id, status=doc.status, chunk_count=chunk_count)


@router.post("/docs/{doc_id}/restore", response_model=KnowledgeDocStatusResponse)
def restore_knowledge_document(
    doc_id: int,
    session: Annotated[Session, Depends(get_session)],
) -> KnowledgeDocStatusResponse:
    """Restore a soft-deleted or disabled document for RAG without rebuilding chunks."""
    doc = _get_document_or_404(session, doc_id)
    chunk_count = _chunk_count(session, doc_id)

    if doc.status != "deleted" and doc.enabled:
        return KnowledgeDocStatusResponse(doc_id=doc_id, status=doc.status, chunk_count=chunk_count)

    now = _utc_now()
    doc.status = "indexed"
    doc.enabled = True
    doc.updated_at = now
    session.add(doc)
    session.commit()
    session.refresh(doc)

    return KnowledgeDocStatusResponse(doc_id=doc_id, status=doc.status, chunk_count=chunk_count)


@router.post("/docs/{doc_id}/reindex", response_model=KnowledgeDocStatusResponse)
def reindex_knowledge_document(
    doc_id: int,
    session: Annotated[Session, Depends(get_session)],
) -> KnowledgeDocStatusResponse:
    doc = _get_document_or_404(session, doc_id)

    if doc.status == "deleted" or not doc.enabled:
        raise HTTPException(
            status_code=400,
            detail="cannot reindex a deleted or disabled document",
        )

    content = (doc.content or "").strip()
    if not content:
        raise HTTPException(status_code=400, detail="document content is empty")

    drafts = chunk_markdown(content)
    if not drafts:
        raise HTTPException(status_code=400, detail="no chunks produced from markdown")

    now = _utc_now()
    try:
        session.exec(delete(KnowledgeChunk).where(col(KnowledgeChunk.doc_id) == doc_id))
        chunk_count = _persist_chunks(session, doc, drafts, now=now)
        doc.status = "indexed"
        doc.updated_at = now
        session.add(doc)
        session.commit()
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        raise HTTPException(status_code=500, detail="failed to reindex knowledge document") from exc

    return KnowledgeDocStatusResponse(doc_id=doc_id, status=doc.status, chunk_count=chunk_count)


@router.post("/upload", response_model=KnowledgeUploadResponse)
async def upload_knowledge_document(
    session: Annotated[Session, Depends(get_session)],
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    doc_type: str = Form(default="general"),
    created_by: str | None = Form(default=None),
) -> KnowledgeUploadResponse:
    filename = _validate_markdown_filename(file.filename)

    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="file is empty")

    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="file must be valid UTF-8") from exc

    if not content.strip():
        raise HTTPException(status_code=400, detail="file is empty")

    doc_title = (title or "").strip() or _title_from_filename(filename)
    doc_type_value = (doc_type or "general").strip() or "general"
    created_by_value = (created_by or "").strip() or None

    drafts = chunk_markdown(content)
    if not drafts:
        raise HTTPException(status_code=400, detail="no chunks produced from markdown")

    now = _utc_now()
    doc = KnowledgeDocument(
        title=doc_title,
        filename=filename,
        file_path="",
        file_type="markdown",
        content=content,
        doc_type=doc_type_value,
        status="uploaded",
        version=1,
        created_by=created_by_value,
        enabled=True,
        created_at=now,
        updated_at=now,
    )

    try:
        session.add(doc)
        session.flush()

        doc.file_path = f"knowledge/{doc.id}/{filename}"
        chunk_count = _persist_chunks(session, doc, drafts, now=now)

        doc.status = "indexed"
        doc.updated_at = _utc_now()
        session.add(doc)
        session.commit()
        session.refresh(doc)
    except HTTPException:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        raise HTTPException(status_code=500, detail="failed to store knowledge document") from exc

    return KnowledgeUploadResponse(
        doc_id=doc.id,  # type: ignore[arg-type]
        title=doc.title,
        filename=doc.filename,
        doc_type=doc.doc_type,
        status=doc.status,
        chunk_count=chunk_count,
    )
