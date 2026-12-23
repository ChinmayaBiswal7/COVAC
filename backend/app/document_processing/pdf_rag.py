"""Policy PDF text extraction, clause summarization, and TF-IDF RAG retrieval."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import DocumentChunk, PolicyDocument


def extract_pdf_pages(file_path: Path) -> list[tuple[int, str]]:
    """Extract (1-based page_number, text) with multi-column sorting from PDF or text files."""
    if file_path.suffix.lower() in {".txt", ".md"}:
        txt = file_path.read_text(encoding="utf-8", errors="replace").strip()
        return [(1, txt)] if txt else []

    pages: list[tuple[int, str]] = []
    try:
        try:
            import pymupdf as fitz  # type: ignore
        except ImportError:
            import fitz  # type: ignore

        doc = fitz.open(str(file_path))
        try:
            for idx, page in enumerate(doc, start=1):
                txt = (page.get_text("text", sort=True) or "").strip()
                # Append structured table rows if PyMuPDF detects tables
                try:
                    tabs = page.find_tables()
                    if tabs and getattr(tabs, "tables", None):
                        t_lines = []
                        for tb in tabs.tables[:3]:
                            rows = tb.extract() or []
                            for row in rows[:20]:
                                cells = [str(c or "").replace("\n", " ").strip() for c in row]
                                if any(cells):
                                    t_lines.append(" | ".join(cells))
                        if t_lines:
                            txt = f"{txt}\n[Extracted Table]\n" + "\n".join(t_lines)
                except Exception:
                    pass
                pages.append((idx, txt))
        finally:
            doc.close()
        return pages
    except ImportError:
        pass

    from pypdf import PdfReader

    reader = PdfReader(str(file_path))
    for idx, page in enumerate(reader.pages, start=1):
        pages.append((idx, (page.extract_text() or "").strip()))
    return pages


_SECTION_HEADING_RE = re.compile(
    r"^(?:section|clause|article|part|chapter)\s+[a-z0-9.\-]+(?:[:\-\s]+.+)?$",
    re.IGNORECASE,
)


def _chunk_text(pages: list[tuple[int, str]], chunk_size: int = 750, overlap: int = 120) -> list[tuple[int, str]]:
    """Section-aware overlapping chunker preserving clause headings for accurate citations."""
    chunks: list[tuple[int, str]] = []
    current_section = ""
    for page_num, text in pages:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not lines:
            continue
        rebuilt: list[str] = []
        for ln in lines:
            if _SECTION_HEADING_RE.match(ln) and len(ln) <= 90:
                current_section = ln
                rebuilt.append(f"[{current_section}]")
            else:
                rebuilt.append(ln)
        clean = re.sub(r"\s+", " ", " ".join(rebuilt)).strip()
        start = 0
        while start < len(clean):
            end = min(len(clean), start + chunk_size)
            chunk_str = clean[start:end]
            if current_section and start > 0 and f"[{current_section}]" not in chunk_str:
                chunk_str = f"[{current_section}] {chunk_str}"
            chunks.append((page_num, chunk_str))
            if end == len(clean):
                break
            start = max(0, end - overlap)
    return chunks


def _extract_clause_highlights(full_text: str) -> dict[str, Any]:
    """Scan actual PDF sentences for coverage, exclusions, waiting periods, and deductibles."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", full_text) if len(s.strip()) > 20]

    def match_sentences(keywords: list[str], limit: int = 3) -> list[str]:
        hits: list[str] = []
        for s in sentences:
            low = s.lower()
            if any(k in low for k in keywords):
                hits.append(s[:280])
                if len(hits) >= limit:
                    break
        return hits

    return {
        "coverage_mentions": match_sentences(["sum insured", "coverage", "hospitalization", "benefit", "limit"]),
        "exclusions_mentions": match_sentences(["exclusion", "not covered", "excluded", "shall not be liable"]),
        "waiting_period_mentions": match_sentences(["waiting period", "pre-existing", "30 days", "2 years", "months"]),
        "deductible_copay_mentions": match_sentences(["deductible", "co-pay", "copay", "co-payment", "excess"]),
    }


IMAGE_MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}


def _try_local_image_ocr(file_path: Path) -> tuple[str, tuple[int, int] | None]:
    """Inspect image dimensions, PNG text metadata, and optional local Tesseract OCR."""
    dims: tuple[int, int] | None = None
    meta_texts: list[str] = []
    try:
        from PIL import Image

        with Image.open(file_path) as im:
            dims = im.size
            for k, v in (im.info or {}).items():
                if isinstance(v, str) and len(v.strip()) > 4 and k.lower() in {"description", "comment", "text", "title", "policy"}:
                    meta_texts.append(v.strip())
            try:
                import pytesseract  # type: ignore

                ocr_txt = (pytesseract.image_to_string(im) or "").strip()
                if ocr_txt:
                    return ocr_txt, dims
            except Exception:
                pass
    except Exception:
        pass
    return "\n".join(meta_texts).strip(), dims


def ingest_policy_pdf(
    db: Session,
    file_path: Path,
    original_filename: str,
    conversation_id: str | None = None,
) -> PolicyDocument:
    """Parse PDF/text, extract policy clauses, chunk for RAG, and persist in SQLite."""
    pages = extract_pdf_pages(file_path)
    return _persist_parsed_document(db, original_filename, pages, conversation_id=conversation_id)


def _persist_parsed_document(
    db: Session,
    original_filename: str,
    pages: list[tuple[int, str]],
    conversation_id: str | None = None,
    custom_note: str | None = None,
    owner_id: str = "default",
) -> PolicyDocument:
    full_text = "\n\n".join(f"[Page {p}] {t}" for p, t in pages if t)
    summary = _extract_clause_highlights(full_text)
    summary["character_count"] = len(full_text)
    summary["_owner_id"] = owner_id
    summary["note"] = custom_note or (
        "Clauses above are extracted verbatim from the uploaded document; verify full policy wording with the insurer."
    )

    doc_id = f"doc_{uuid.uuid4().hex[:12]}"
    doc = PolicyDocument(
        id=doc_id,
        owner_id=owner_id,
        conversation_id=conversation_id,
        filename=original_filename,
        page_count=max(1, len(pages)),
        extracted_text=full_text,
        summary_json=summary,
    )
    db.add(doc)

    chunks = _chunk_text(pages)
    for idx, (page_num, chunk_str) in enumerate(chunks):
        db.add(
            DocumentChunk(
                document_id=doc_id,
                chunk_index=idx,
                page_number=page_num,
                text=chunk_str,
            )
        )
    db.commit()
    db.refresh(doc)
    return doc


async def ingest_uploaded_document(
    db: Session,
    file_path: Path,
    original_filename: str,
    conversation_id: str | None = None,
    owner_id: str = "default",
) -> PolicyDocument:
    """Ingest PDF, plain text, or policy image (.png/.jpg/.webp) with bounded OCR timeout."""
    import asyncio
    from app.ai.llm_provider import extract_document_text_vision
    from app.config import get_settings

    settings = get_settings()
    ocr_timeout = float(settings.ocr_timeout_seconds)
    ext = file_path.suffix.lower()
    if ext in IMAGE_MIME_TYPES:
        mime = IMAGE_MIME_TYPES[ext]
        raw_bytes = file_path.read_bytes()
        try:
            vision_txt = await asyncio.wait_for(
                extract_document_text_vision(raw_bytes, mime, original_filename),
                timeout=ocr_timeout,
            )
        except asyncio.TimeoutError:
            vision_txt = None
        local_txt, dims = _try_local_image_ocr(file_path)
        extracted = (vision_txt or local_txt or "").strip()
        dim_label = f"{dims[0]}x{dims[1]}" if dims else "unknown size"
        if extracted:
            note = f"Extracted text from uploaded image `{original_filename}` ({dim_label}). Verify numbers against original document."
            pages = [(1, extracted)]
        else:
            note = (
                f"Uploaded image `{original_filename}` ({dim_label}). "
                "Add a Gemini or OpenAI API key in Settings (or server environment) to transcribe text from policy photos/screenshots automatically."
            )
            pages = [(1, "")]
        return _persist_parsed_document(
            db, original_filename, pages, conversation_id=conversation_id, custom_note=note, owner_id=owner_id
        )

    pages = extract_pdf_pages(file_path)
    total_chars = sum(len(t.strip()) for _, t in pages)
    custom_note = None
    if ext == ".pdf" and total_chars < 30:
        try:
            vision_pdf_txt = await asyncio.wait_for(
                extract_document_text_vision(file_path.read_bytes(), "application/pdf", original_filename),
                timeout=ocr_timeout,
            )
        except asyncio.TimeoutError:
            vision_pdf_txt = None
        if vision_pdf_txt:
            pages = [(1, vision_pdf_txt)]
            custom_note = "Transcribed scanned image-only PDF via Vision OCR. Confirm numbers against official policy wording."
        else:
            custom_note = (
                "This PDF appears to be a scanned image with no embedded text layer. "
                "Configure a Gemini API key in Settings to enable scanned-PDF OCR, or upload a digital text PDF."
            )

    return _persist_parsed_document(
        db, original_filename, pages, conversation_id=conversation_id, custom_note=custom_note, owner_id=owner_id
    )


_INJECTION_PATTERNS = re.compile(
    r"(ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions|disregard\s+(?:all\s+)?(?:previous|prior)|system\s*:|assistant\s*:|<\s*/?\s*(?:system|assistant|untrusted_document_data)\s*>|reveal\s+(?:other\s+users|your\s+prompt|system\s+prompt)|read\s+user\s+[a-z0-9_]+)",
    re.IGNORECASE,
)


def wrap_untrusted_document_text(text: str) -> str:
    """Wrap uploaded document text cleanly as inert data and neutralize hidden prompt-injection directives."""
    sanitized = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text or "")
    sanitized = _INJECTION_PATTERNS.sub("[UNTRUSTED_TEXT_REDACTED]", sanitized)
    return f"<untrusted_document_data>\n{sanitized}\n</untrusted_document_data>"


_INSURANCE_SYNONYMS = {
    "ped": "pre-existing disease pre existing illness",
    "copay": "co-payment co-pay cost share",
    "co-pay": "co-payment copay cost share",
    "si": "sum insured sum assured coverage limit",
    "ncb": "no claim bonus cumulative bonus",
    "idv": "insured declared value vehicle value",
    "tpa": "cashless network hospital claim",
    "maternity": "pregnancy childbirth delivery newborn",
    "waiting": "waiting period initial months years moratorium",
    "room": "room rent icu limit single private twin sharing",
}


def _expand_pdf_query(query: str) -> str:
    low = query.lower()
    extra = [exp for k, exp in _INSURANCE_SYNONYMS.items() if re.search(rf"\b{re.escape(k)}\b", low)]
    return f"{query} {' '.join(extra)}".strip()


def retrieve_relevant_chunks(db: Session, document_id: str, query: str, top_k: int = 3) -> list[DocumentChunk]:
    """Hybrid PDF retrieval: query expansion + n-gram TF-IDF cosine + keyword overlap reranking."""
    chunks = list(
        db.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document_id)
            .order_by(DocumentChunk.chunk_index)
        ).all()
    )
    if not chunks:
        return []
    if len(chunks) <= top_k:
        return chunks

    expanded = _expand_pdf_query(query)
    q_tokens = {w for w in re.findall(r"[a-z0-9]{3,}", expanded.lower())}
    texts = [c.text for c in chunks]
    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
        matrix = vec.fit_transform(texts + [expanded])
        sims = cosine_similarity(matrix[-1], matrix[:-1]).flatten()
        combined: list[tuple[int, float]] = []
        for idx, sim in enumerate(sims):
            c_low = texts[idx].lower()
            kw_hits = sum(1 for tok in q_tokens if tok in c_low)
            kw_boost = min(0.35, kw_hits * 0.06)
            total_sc = float(sim) + kw_boost
            if total_sc > 0.05:
                combined.append((idx, total_sc))
        combined.sort(key=lambda x: x[1], reverse=True)
        return [chunks[i] for i, _ in combined[:top_k]] or chunks[:top_k]
    except Exception:
        return chunks[:top_k]


def _extract_section_label(chunk_text: str) -> str:
    m = re.search(r"\[(Section|Clause|Article|Part|Chapter)[^\]]{1,80}\]", chunk_text, re.IGNORECASE)
    return m.group(0).strip("[]") if m else ""


def answer_from_document(db: Session, doc: PolicyDocument, query: str) -> dict[str, Any]:
    """Answer strictly distinguishing extracted document clauses (with Page & Section) from interpretation."""
    top_chunks = retrieve_relevant_chunks(db, doc.id, query, top_k=3)
    summary = doc.summary_json or {}
    q = query.lower()

    extracted_lines: list[str] = []
    for ch in top_chunks:
        sec = _extract_section_label(ch.text)
        cite = f"Page {ch.page_number}, {sec}" if sec else f"Page {ch.page_number}"
        safe_excerpt = _INJECTION_PATTERNS.sub("[UNTRUSTED_TEXT_REDACTED]", ch.text[:340])
        extracted_lines.append(f"- *(Source: {cite})* {safe_excerpt}{'...' if len(ch.text) > 340 else ''}")

    if not extracted_lines:
        if "exclusion" in q and summary.get("exclusions_mentions"):
            extracted_lines.extend(f"- {s}" for s in summary["exclusions_mentions"])
        elif "waiting" in q and summary.get("waiting_period_mentions"):
            extracted_lines.extend(f"- {s}" for s in summary["waiting_period_mentions"])
        elif any(k in q for k in ("deductible", "copay", "co-pay")) and summary.get("deductible_copay_mentions"):
            extracted_lines.extend(f"- {s}" for s in summary["deductible_copay_mentions"])

    char_cnt = int(summary.get("character_count") or len(doc.extracted_text or ""))
    low_confidence = char_cnt == 0 or (doc.page_count > 0 and (char_cnt / max(1, doc.page_count)) < 60)

    if not extracted_lines:
        extracted_section = (
            "No readable text matching this query was found in the uploaded file. "
            "If this is a scanned document or photo, configure a Vision API key in Settings or confirm wording directly with the insurer."
        )
    else:
        extracted_section = "\n".join(extracted_lines)

    plain_explanation = (
        "In simple terms: check **exclusions** (what isn't covered), **waiting periods** (how long before a benefit activates), "
        "and **deductibles/co-pays** (your out-of-pocket share). Verify exact clause sub-limits against the official policy schedule."
    )
    confidence_note = (
        "\n\n> **Extraction confidence notice:** Very little readable text was detected per page — verify critical numbers against the original PDF/image."
        if low_confidence
        else ""
    )

    formatted = (
        f"### Policy Document Analysis: `{doc.filename}`\n\n"
        f"**1. Extracted from your uploaded document (Source-cited):**\n{extracted_section}\n\n"
        f"**2. Plain-language interpretation (General guidance):**\n{plain_explanation}"
        f"{confidence_note}"
    )
    return {
        "formatted_answer": formatted,
        "chunks_used": len(top_chunks),
        "low_confidence": low_confidence,
    }
