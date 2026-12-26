import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.api import chat, documents, health
from backend.core.config import BASE, settings
from backend.services.vector_store import library

frontend = BASE.parent / "frontend"


@asynccontextmanager
async def lifespan(app):
    # Only advertise compact readiness after all three graphs actually run.
    if settings.retrieval == "compact":
        from backend.services.compact import generate

        library.build()
        generate("How long is probation?", library.passages[0].content)
    yield


app = FastAPI(title="LexAEON | UAE Law AI Assistant", version="3.1.0", redoc_url=None,
              lifespan=lifespan)
app.include_router(health.router)
app.include_router(documents.router)
app.include_router(chat.router)
app.mount("/static", StaticFiles(directory=frontend), name="static")


@app.get("/", include_in_schema=False)
@app.get("/app", include_in_schema=False)
def home():
    return FileResponse(frontend / "index.html")


@app.exception_handler(RequestValidationError)
async def invalid_input(request, exc):
    return JSONResponse({"detail": "Check the selected source and enter a question of 1–500 characters."}, 422)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method == "POST":
        upload = request.url.path.rstrip("/") == "/api/documents/upload"
        if upload and not settings.uploads:
            return JSONResponse({"detail": "Uploads are disabled in the public demo."}, 403)
        limit = settings.max_bytes + 16384 if upload else 16384
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or len(length) > 12 or int(length) > limit:
            return JSONResponse({"detail": "Request too large or missing Content-Length."}, 413)
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse({"detail": "Use this app from its own site."}, 403)
    try:
        response = await call_next(request)
    except Exception as exc:
        logging.error("Request failed (%s)", type(exc).__name__)
        return JSONResponse({"detail": "Service unavailable. Check the retrieval setup and try again."}, 503)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path != "/docs":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
    if not request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-store"
    return response
