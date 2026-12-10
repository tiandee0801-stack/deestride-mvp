"""Prepare stable indexed knowledge for backend/eval RAG cases (idempotent).

Run from project root:
  backend/.venv/bin/python backend/scripts/prepare_eval_knowledge.py

Writes to local backend/data/app.db — development and eval only.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from sqlmodel import Session, col, delete, select  # noqa: E402

from backend.app.core.database import get_engine  # noqa: E402
from backend.app.models.knowledge import KnowledgeChunk, KnowledgeDocument  # noqa: E402
from backend.app.routers.knowledge import _persist_chunks  # noqa: E402
from backend.app.services.markdown_chunker import chunk_markdown  # noqa: E402

_EVAL_FILENAME = "eval_ankle_rehab_knowledge.md"
_EVAL_TITLE = "Eval Ankle Rehab Knowledge"
_EVAL_DOC_TYPE = "eval"
_CREATED_BY = "prepare-eval-knowledge"

_EVAL_MARKDOWN = """# 踝关节康复阶段
阶段1：基础恢复期，目标是消肿、恢复活动度、恢复正常走路。
阶段2：力量和平衡期，目标是恢复小腿力量、脚踝稳定性、单脚控制能力。
阶段3：跑跳准备期，目标是恢复慢跑、变向、轻跳和落地控制。

# 单脚站立
单脚站立适合力量和平衡期，用于提升踝关节稳定性、平衡能力和单脚控制能力。
如果单脚站立时晃动很大，可以先扶墙、缩短时间，或降低难度。
如果出现明显疼痛、肿胀加重或失控，应停止训练并反馈教练。

# 风险提示
如果训练后肿胀加重、走路变差、明显疼痛增加、无法负重、麻木或不稳感明显增加，应暂停或降低训练强度，并及时反馈教练。
本系统不做医学诊断，不能替代医生、康复师或线下检查。
"""

_MIN_CHUNKS = 3


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _apply_chunks(session: Session, doc: KnowledgeDocument, content: str, now: datetime) -> int:
    drafts = chunk_markdown(content)
    if len(drafts) < _MIN_CHUNKS:
        raise RuntimeError(
            f"expected at least {_MIN_CHUNKS} chunks, got {len(drafts)}; check eval markdown"
        )
    session.exec(delete(KnowledgeChunk).where(col(KnowledgeChunk.doc_id) == doc.id))
    return _persist_chunks(session, doc, drafts, now=now)


def prepare_eval_knowledge(session: Session) -> tuple[KnowledgeDocument, int, str]:
    """Upsert eval document by filename. Returns (doc, chunk_count, 'created'|'updated')."""
    now = _utc_now()
    existing = session.exec(
        select(KnowledgeDocument).where(KnowledgeDocument.filename == _EVAL_FILENAME)
    ).first()

    if existing is not None and existing.id is not None:
        existing.title = _EVAL_TITLE
        existing.content = _EVAL_MARKDOWN
        existing.doc_type = _EVAL_DOC_TYPE
        existing.file_type = "markdown"
        existing.status = "indexed"
        existing.enabled = True
        existing.updated_at = now
        if not existing.created_by:
            existing.created_by = _CREATED_BY
        if not existing.file_path:
            existing.file_path = f"knowledge/{existing.id}/{_EVAL_FILENAME}"
        session.add(existing)
        session.flush()
        chunk_count = _apply_chunks(session, existing, _EVAL_MARKDOWN, now)
        session.commit()
        session.refresh(existing)
        return existing, chunk_count, "updated"

    doc = KnowledgeDocument(
        title=_EVAL_TITLE,
        filename=_EVAL_FILENAME,
        file_path="",
        file_type="markdown",
        content=_EVAL_MARKDOWN,
        doc_type=_EVAL_DOC_TYPE,
        status="uploaded",
        version=1,
        created_by=_CREATED_BY,
        enabled=True,
        created_at=now,
        updated_at=now,
    )
    session.add(doc)
    session.flush()
    doc.file_path = f"knowledge/{doc.id}/{_EVAL_FILENAME}"
    doc.status = "indexed"
    session.add(doc)
    session.flush()
    chunk_count = _apply_chunks(session, doc, _EVAL_MARKDOWN, now)
    session.commit()
    session.refresh(doc)
    return doc, chunk_count, "created"


def main() -> None:
    with Session(get_engine()) as session:
        doc, chunk_count, action = prepare_eval_knowledge(session)

    print("prepare_eval_knowledge: ok")
    print(f"  action: {action}")
    print(f"  doc_id: {doc.id}")
    print(f"  title: {doc.title}")
    print(f"  filename: {doc.filename}")
    print(f"  status: {doc.status}")
    print(f"  enabled: {doc.enabled}")
    print(f"  doc_type: {doc.doc_type}")
    print(f"  chunk_count: {chunk_count}")
    print(
        "  note: writes to local backend/data/app.db — for development and eval only; "
        "run before backend/eval/run_rag_eval.py if RAG cases need indexed chunks."
    )


if __name__ == "__main__":
    main()
