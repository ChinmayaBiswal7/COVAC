"""Vercel Serverless entrypoint exposing COVACH FastAPI `app` with full path preservation."""

import os
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

os.environ.setdefault("KAGGLEHUB_CACHE", "/tmp/kagglehub_cache")

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app as fastapi_app  # noqa: E402


async def app(scope, receive, send):
    if scope["type"] == "http":
        raw_qs = scope.get("query_string", b"").decode("utf-8", errors="ignore")
        pairs = parse_qsl(raw_qs, keep_blank_values=True)
        vpath = None
        kept = []
        for k, v in pairs:
            if k == "__vpath" and vpath is None:
                vpath = v
            else:
                kept.append((k, v))
        if vpath:
            if not vpath.startswith("/"):
                vpath = "/" + vpath
            scope = dict(scope)
            scope["path"] = vpath
            scope["raw_path"] = vpath.encode("utf-8")
            scope["query_string"] = urlencode(kept).encode("utf-8")
    await fastapi_app(scope, receive, send)
