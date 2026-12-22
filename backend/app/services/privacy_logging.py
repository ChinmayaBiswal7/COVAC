"""PII & health-data log redaction filter to keep sensitive personal data out of server logs."""

from __future__ import annotations

import logging
import re

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_CARD_RE = re.compile(r"\b(?:\d{4}[\s\-]?){3}\d{4}\b")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s\-]?)?(?:\d[\s\-]?){10,12}(?!\d)")
_AADHAAR_RE = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-_\.=]+", re.IGNORECASE)
_QUERY_KEY_RE = re.compile(r"([?&](?:key|api_key|token|access_token)=)[^&\s'\"]+", re.IGNORECASE)
_API_KEY_RE = re.compile(r"\b(?:AIza[0-9A-Za-z_\-]{20,}|AQ\.[0-9A-Za-z_\-]{20,}|sk-[0-9A-Za-z_\-]{20,}|gsk_[0-9A-Za-z_\-]{20,})\b")


def redact_pii(text: str) -> str:
    if not text:
        return ""
    out = _BEARER_RE.sub(r"\1[REDACTED_TOKEN]", text)
    out = _QUERY_KEY_RE.sub(r"\1[REDACTED_KEY]", out)
    out = _API_KEY_RE.sub("[REDACTED_API_KEY]", out)
    out = _EMAIL_RE.sub("[REDACTED_EMAIL]", out)
    out = _CARD_RE.sub("[REDACTED_CARD]", out)
    out = _AADHAAR_RE.sub("[REDACTED_ID]", out)
    out = _PAN_RE.sub("[REDACTED_PAN]", out)
    out = _PHONE_RE.sub("[REDACTED_PHONE]", out)
    return out


class PIIRedactionFilter(logging.Filter):
    """Logging filter that scrubs PII, tokens, API keys, and exception text before log emission."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_pii(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    redact_pii(a) if isinstance(a, str) else (redact_pii(str(a)) if isinstance(a, BaseException) else a)
                    for a in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: (redact_pii(v) if isinstance(v, str) else (redact_pii(str(v)) if isinstance(v, BaseException) else v))
                    for k, v in record.args.items()
                }
        if record.exc_text:
            record.exc_text = redact_pii(record.exc_text)
        return True


def install_pii_log_redaction() -> None:
    flt = PIIRedactionFilter()
    for name in ("", "uvicorn", "uvicorn.error", "uvicorn.access", "app", "httpx", "httpcore"):
        lg = logging.getLogger(name)
        if not any(isinstance(f, PIIRedactionFilter) for f in lg.filters):
            lg.addFilter(flt)
