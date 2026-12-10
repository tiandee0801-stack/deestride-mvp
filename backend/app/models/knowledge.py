from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class KnowledgeDocument(SQLModel, table=True):
    __tablename__ = "knowledge_document"

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = ""
    filename: str = ""
    file_path: str = ""
    file_type: str = ""
    content: Optional[str] = None
    doc_type: str = Field(default="general")
    status: str = Field(default="uploaded")
    version: int = Field(default=1)
    created_by: Optional[str] = None
    enabled: bool = Field(default=True)
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)


class FAQ(SQLModel, table=True):
    __tablename__ = "faq"

    id: Optional[int] = Field(default=None, primary_key=True)
    question: str = ""
    answer: str = ""
    question_embedding: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[str] = None
    enabled: bool = Field(default=True)
    priority: int = Field(default=0)
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)


class TrainingContent(SQLModel, table=True):
    __tablename__ = "training_content"

    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = ""
    stage: Optional[str] = None
    content: Optional[str] = None
    video_url: Optional[str] = None
    sort_order: int = Field(default=0)
    enabled: bool = Field(default=True)
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)


class KnowledgeChunk(SQLModel, table=True):
    __tablename__ = "knowledge_chunks"

    id: Optional[int] = Field(default=None, primary_key=True)
    doc_id: int = Field(foreign_key="knowledge_document.id")
    chunk_text: str = ""
    chunk_index: int = Field(default=0)
    section_title: Optional[str] = None
    embedding: Optional[str] = None
    keywords: Optional[str] = None
    metadata_json: Optional[str] = None
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)
