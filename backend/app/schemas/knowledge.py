from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeUploadResponse(BaseModel):
    doc_id: int
    title: str
    filename: str
    doc_type: str
    status: str
    chunk_count: int


class KnowledgeDocStatusResponse(BaseModel):
    doc_id: int
    status: str
    chunk_count: int


class KnowledgeDocListItem(BaseModel):
    id: int
    title: str
    filename: str
    doc_type: str
    status: str
    version: int
    created_by: Optional[str] = None
    enabled: bool
    created_at: datetime
    updated_at: datetime
    chunk_count: int


class KnowledgeDocListResponse(BaseModel):
    items: list[KnowledgeDocListItem]
    total: int
    limit: int
    offset: int


class KnowledgeChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chunk_index: int
    section_title: Optional[str] = None
    chunk_text: str
    keywords: Optional[str] = None
    metadata_json: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    filename: str
    content: Optional[str] = None
    doc_type: str
    status: str
    version: int
    created_by: Optional[str] = None
    enabled: bool
    created_at: datetime
    updated_at: datetime
    chunk_count: int
    chunks: list[KnowledgeChunkRead] = Field(default_factory=list)
