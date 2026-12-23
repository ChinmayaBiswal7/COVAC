"""Private upload validation: real magic bytes, streaming size cap, PDF page cap, and random UUID names."""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path
from fastapi import HTTPException, UploadFile

from app.config import get_settings

ALLOWED_UPLOAD_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".txt", ".md"}

_MIME_MAP = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


@dataclass
class ValidatedUpload:
    original_filename: str
    stored_filename: str
    extension: str
    mime_type: str
    content: bytes
    sha256: str
    page_count: int


def _verify_magic_bytes(ext: str, content: bytes) -> None:
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if ext == ".pdf":
        # PDF header must appear within first 1024 bytes
        if b"%PDF-" not in content[:1024]:
            raise HTTPException(status_code=400, detail="Invalid PDF signature: file content does not match PDF format.")
        return

    if ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(status_code=400, detail="Invalid PNG signature.")
        return

    if ext in {".jpg", ".jpeg"}:
        if not content.startswith(b"\xff\xd8\xff"):
            raise HTTPException(status_code=400, detail="Invalid JPEG signature.")
        return

    if ext == ".webp":
        if not (len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"):
            raise HTTPException(status_code=400, detail="Invalid WebP signature.")
        return

    if ext in {".txt", ".md"}:
        if b"\x00" in content[:4096]:
            raise HTTPException(status_code=400, detail="Binary content is not allowed in text files.")
        try:
            decoded = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail="Text files must be valid UTF-8.") from exc
        if "<script" in decoded.lower():
            raise HTTPException(status_code=400, detail="Disallowed active script content inside text upload.")
        return


def _count_pdf_pages_and_validate(content: bytes, max_pages: int) -> int:
    try:
        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:
            import fitz  # type: ignore

        doc = fitz.open(stream=content, filetype="pdf")
        pages = len(doc)
        doc.close()
    except Exception:
        try:
            import io
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(content))
            pages = len(reader.pages)
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Corrupted or unreadable PDF document.") from exc

    if pages <= 0:
        raise HTTPException(status_code=400, detail="PDF contains zero pages.")
    if pages > max_pages:
        raise HTTPException(
            status_code=400,
            detail=f"PDF has {pages} pages, exceeding the maximum allowed {max_pages} pages.",
        )
    return pages


async def validate_and_read_upload(file: UploadFile) -> ValidatedUpload:
    """Validate extension, chunk-capped size, magic bytes, PDF page limit, and assign random UUID filename."""
    settings = get_settings()
    raw_name = Path(file.filename or "document.pdf").name
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTS:
        raise HTTPException(
            status_code=400,
            detail="Supported files: PDF (.pdf), images (.png, .jpg, .jpeg, .webp), or text (.txt, .md).",
        )

    max_bytes = settings.max_upload_mb * 1024 * 1024
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file exceeds {settings.max_upload_mb} MB limit.",
            )
        chunks.append(chunk)

    content = b"".join(chunks)
    _verify_magic_bytes(ext, content)

    page_count = 1
    if ext == ".pdf":
        page_count = _count_pdf_pages_and_validate(content, settings.max_pdf_pages)

    stored_name = f"{uuid.uuid4().hex}{ext}"
    sha256 = hashlib.sha256(content).hexdigest()
    return ValidatedUpload(
        original_filename=raw_name[:200],
        stored_filename=stored_name,
        extension=ext,
        mime_type=_MIME_MAP.get(ext, "application/octet-stream"),
        content=content,
        sha256=sha256,
        page_count=page_count,
    )
