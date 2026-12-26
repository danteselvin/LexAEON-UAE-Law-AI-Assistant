from fastapi import APIRouter

from backend.core.config import settings
from backend.services.vector_store import library, model_loaded

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check():
    return {
        "status": "ok",
        "model_loaded": model_loaded(),
        "retrieval": settings.retrieval,
        "ollama_enabled": settings.ollama and settings.retrieval != "compact",
        "generator": "flan-t5-small" if settings.retrieval == "compact" else (
            "llama3.1" if settings.ollama else None
        ),
        "uploads": settings.uploads,
        "articles": len({p.article for p in library.passages}),
        "passages": len(library.passages),
    }
