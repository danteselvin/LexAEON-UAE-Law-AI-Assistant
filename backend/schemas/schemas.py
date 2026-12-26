from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, StringConstraints

from backend.schemas.models import Passage


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    page_count: int
    chunk_count: int
    status: str = "ready"


class ChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    conversation_id: str = Field(default_factory=lambda: uuid4().hex, max_length=80)
    document_ids: list[Annotated[str, StringConstraints(pattern=r"^(library|[a-f0-9]{32})$")]] = Field(
        default_factory=list, max_length=1
    )


class ChatResponse(BaseModel):
    conversation_id: str
    message_id: str = Field(default_factory=lambda: uuid4().hex)
    answer: str
    sources: list[Passage]
    mode: Literal["extractive", "ollama", "flan-t5", "insufficient"]
    retrieval: Literal["hybrid", "compact", "keyword"]
    context: str | None = None
