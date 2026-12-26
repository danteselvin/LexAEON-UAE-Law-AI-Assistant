import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from backend.schemas.schemas import ChatRequest, ChatResponse
from backend.services.llm_service import generate_answer
from backend.services.vector_store import library, uploads

router = APIRouter(prefix="/api/chat", tags=["Chat"])


@router.post("/message")
def send_message(data: ChatRequest) -> ChatResponse:
    scope = data.document_ids[0] if data.document_ids else "library"
    store = library if scope == "library" else uploads.get(scope)
    if store is None:
        raise HTTPException(404, "PDF unavailable or expired. Upload it again.")
    return generate_answer(data, store)


@router.post("/message/stream")
def stream_message(data: ChatRequest):
    # Validate the complete answer before emitting any text.
    result = send_message(data)
    events = [
        {"type": "content", "data": result.answer, "context": result.context},
        {"type": "sources", "data": result.model_dump()["sources"]},
        {"type": "done", "conversation_id": result.conversation_id, "mode": result.mode},
    ]
    return StreamingResponse(
        (f"data: {json.dumps(event)}\n\n" for event in events), media_type="text/event-stream"
    )
