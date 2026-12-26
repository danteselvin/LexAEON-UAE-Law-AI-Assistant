from fastapi import APIRouter, HTTPException, UploadFile

from backend.core.config import settings
from backend.schemas.schemas import UploadResponse
from backend.services.document_processor import InvalidPDF, process_upload
from backend.services.vector_store import VectorStore, library, uploads

router = APIRouter(prefix="/api/documents", tags=["Documents"])


@router.get("")
def documents():
    return library.passages


@router.post("/upload", response_model=UploadResponse)
def upload_document(file: UploadFile):
    if not settings.uploads:
        raise HTTPException(403, "Uploads are disabled in the public demo.")
    content = file.file.read(settings.max_bytes + 1)
    if len(content) > settings.max_bytes:
        raise HTTPException(413, "Select a PDF of 5 MB or less.")
    try:
        doc, chunks = process_upload(content, file.filename or "")
    except InvalidPDF as exc:
        raise HTTPException(422, str(exc)) from None
    store = VectorStore(chunks)
    store.build()
    uploads.put(doc.document_id, store)
    return doc
