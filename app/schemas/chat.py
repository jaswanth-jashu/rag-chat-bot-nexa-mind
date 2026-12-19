from typing import List, Optional
from pydantic import BaseModel, Field


class CitationSource(BaseModel):
    document_id: str
    filename: str
    page_number: int = 0
    chunk_id: str
    snippet: Optional[str] = None


class ChatRequest(BaseModel):
    question: str = Field(..., max_length=2000, description="User query question string")
    conversation_id: Optional[str] = Field(None, max_length=100, description="Optional conversation memory session ID")


class ChatResponse(BaseModel):
    question: str
    answer: str
    mode: str
    sources: List[CitationSource] = []
    conversation_id: str
