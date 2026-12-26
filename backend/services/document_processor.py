import io
import json
import re
from uuid import uuid4

from pypdf import PdfReader

from backend.core.config import BASE, settings
from backend.schemas.models import Passage
from backend.schemas.schemas import UploadResponse


def load_library() -> list[Passage]:
    rows = json.loads((BASE / "library.json").read_text(encoding="utf-8"))
    return [
        Passage(
            document_id="library",
            source="Federal Decree-Law No. 33 of 2021",
            url=f"https://uaelegislation.gov.ae/en/legislations/1541/download#page={row['page']}",
            **row,
        )
        for row in rows
    ]


def split_page(text: str):
    """Keep neighbouring sentences together without merging PDF pages."""
    text = re.sub(r"\s+", " ", text).strip()
    paragraph = ""
    for sentence in re.split(r"(?<=[.!?])\s+(?=[^\d])", text):
        if paragraph and len(paragraph) + len(sentence) > 430:
            yield paragraph
            paragraph = ""
        while len(sentence) > 500:
            end = sentence.rfind(" ", 0, 500)
            if end < 200:
                end = 500
            yield sentence[:end]
            sentence = sentence[end:].strip()
        paragraph = (paragraph + " " + sentence).strip()
    if paragraph:
        yield paragraph


def sections(text: str):
    """Keep numbered PDF headings with their paragraphs, outside answer text."""
    heading = ""
    lines = []
    for line in text.splitlines():
        if re.fullmatch(r"\s*\d{1,3}\.\s+[A-Z][^.!?]{1,74}", line):
            if lines:
                yield heading, " ".join(lines)
            heading = line.strip()
            lines = []
        else:
            lines.append(line)
    if lines:
        yield heading, " ".join(lines)


class InvalidPDF(ValueError):
    pass


def process_upload(data: bytes, filename: str) -> tuple[UploadResponse, list[Passage]]:
    name = re.split(r"[/\\]", filename)[-1]
    name = re.sub(r"[\x00-\x1f\u202a-\u202e\u2066-\u2069]", "", name).strip()
    if not name.lower().endswith(".pdf") or not data.startswith(b"%PDF-"):
        raise InvalidPDF("Select a valid PDF file.")
    doc_id = uuid4().hex
    name = name[-120:]
    chunks = []
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise InvalidPDF("Password-protected PDFs are unsupported.")
        count = len(reader.pages)
        if count > settings.max_pages:
            raise InvalidPDF(f"Use a PDF with at most {settings.max_pages} pages.")
        for page, pdf_page in enumerate(reader.pages, 1):
            for heading, section in sections(pdf_page.extract_text() or ""):
                for part in split_page(section):
                    if len(chunks) >= settings.max_passages:
                        raise InvalidPDF("Too much text. Upload a shorter extract.")
                    chunks.append(Passage(document_id=doc_id, source=name, page=page,
                                          content=part, title=heading))
    except InvalidPDF:
        raise
    except Exception:
        raise InvalidPDF("Could not read this PDF. Try a different file.") from None
    if not chunks:
        raise InvalidPDF("No selectable text found. Run OCR on scanned pages first.")
    return UploadResponse(
        document_id=doc_id, filename=name, page_count=count, chunk_count=len(chunks)
    ), chunks
