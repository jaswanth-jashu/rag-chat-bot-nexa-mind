from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class DocumentPageContent(BaseModel):
    page_number: int = 0
    text: str


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    document_id: str
    filename: str
    file_type: str
    size_bytes: int
    chunk_count: int
    created_at: Optional[datetime] = None
    is_legacy: bool = False


class DocumentContentResponse(DocumentResponse):
    text: str
    pages: List[DocumentPageContent] = []


class DocumentListResponse(BaseModel):
    documents: List[DocumentResponse]


class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    file_type: str
    size_bytes: int
    chunks_created: int
    message: str
