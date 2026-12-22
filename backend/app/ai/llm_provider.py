"""Provider-independent LLM service layer (Gemini, Groq, OpenAI-compatible, Local Fallback)."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from weakref import WeakKeyDictionary
import httpx

from app.config import Settings, get_settings
from app.services.observability import metrics

logger = logging.getLogger(__name__)

# In-memory runtime overrides from Settings modal (never exposed back to frontend)
_RUNTIME_OVERRIDES: dict[str, str] = {}
_LOOP_HTTP_CLIENTS: WeakKeyDictionary[asyncio.AbstractEventLoop, httpx.AsyncClient] = WeakKeyDictionary()


def _get_http_client() -> httpx.AsyncClient:
    loop = asyncio.get_running_loop()
    client = _LOOP_HTTP_CLIENTS.get(loop)
    if client is None or client.is_closed:
        client = httpx.AsyncClient(
            timeout=httpx.Timeout(20.0, connect=4.0),
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
        _LOOP_HTTP_CLIENTS[loop] = client
    return client


def set_runtime_llm_config(
    provider: str | None = None,
    gemini_api_key: str | None = None,
    groq_api_key: str | None = None,
    openai_api_key: str | None = None,
    model: str | None = None,
) -> None:
    if provider is not None:
        _RUNTIME_OVERRIDES["llm_provider"] = provider
    if gemini_api_key:
        _RUNTIME_OVERRIDES["gemini_api_key"] = gemini_api_key.strip()
    if groq_api_key:
        _RUNTIME_OVERRIDES["groq_api_key"] = groq_api_key.strip()
    if openai_api_key:
        _RUNTIME_OVERRIDES["openai_api_key"] = openai_api_key.strip()
    if model:
        _RUNTIME_OVERRIDES["model"] = model.strip()


def get_effective_llm_state(settings: Settings | None = None) -> dict:
    s = settings or get_settings()
    pref = (_RUNTIME_OVERRIDES.get("llm_provider") or s.llm_provider or "auto").lower()
    gem_key = _RUNTIME_OVERRIDES.get("gemini_api_key") or s.gemini_api_key
    groq_key = _RUNTIME_OVERRIDES.get("groq_api_key") or s.groq_api_key
    oai_key = _RUNTIME_OVERRIDES.get("openai_api_key") or s.openai_api_key

    active = "local"
    if pref == "local":
        active = "local"
    elif pref == "gemini" and gem_key:
        active = "gemini"
    elif pref == "groq" and groq_key:
        active = "groq"
    elif pref == "openai" and oai_key:
        active = "openai"
    elif pref == "auto":
        if gem_key:
            active = "gemini"
        elif groq_key:
            active = "groq"
        elif oai_key:
            active = "openai"

    model_override = _RUNTIME_OVERRIDES.get("model")
    if active == "gemini":
        model = model_override or s.gemini_model
    elif active == "groq":
        model = model_override or s.groq_model
    elif active == "openai":
        model = model_override or s.openai_model
    else:
        model = "covach-structured-v1"

    return {
        "active_provider": active,
        "configured_provider": pref,
        "active_model": model,
        "has_gemini_key": bool(gem_key),
        "has_groq_key": bool(groq_key),
        "has_openai_key": bool(oai_key),
        "_gem_key": gem_key,
        "_groq_key": groq_key,
        "_oai_key": oai_key,
        "_oai_base": s.openai_base_url,
    }


class LLMService:
    """Task-routed async generation wrapper with provider fallback, bounded timeouts, and telemetry."""

    _TASK_TEMPS = {
        "intent": 0.05,
        "extraction": 0.1,
        "comparison": 0.15,
        "financial": 0.15,
        "long_doc": 0.2,
        "explainer": 0.25,
        "hindi": 0.25,
        "general": 0.3,
    }

    async def _call_single_provider(
        self,
        provider: str,
        model_name: str,
        api_key: str,
        oai_base: str,
        system_prompt: str,
        user_prompt: str,
        temperature: float,
        timeout_s: float,
    ) -> str | None:
        client = _get_http_client()
        if provider == "gemini":
            # Use REST v1beta directly so connection pooling & zero-thinking config work without SDK overhead
            gen_cfg: dict = {"temperature": temperature}
            if "2.5" in model_name:
                gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
            r = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent",
                headers={"x-goog-api-key": api_key},
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": gen_cfg,
                },
                timeout=timeout_s,
            )
            r.raise_for_status()
            data = r.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return None
            parts = ((candidates[0].get("content") or {}).get("parts")) or []
            txt = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            return txt or None

        if provider == "groq":
            r = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model_name,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                },
                timeout=timeout_s,
            )
            r.raise_for_status()
            data = r.json()
            return (data["choices"][0]["message"]["content"] or "").strip() or None

        if provider == "openai":
            r = await client.post(
                f"{oai_base.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model_name,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": temperature,
                },
                timeout=timeout_s,
            )
            r.raise_for_status()
            data = r.json()
            return (data["choices"][0]["message"]["content"] or "").strip() or None
        return None

    async def generate(self, system_prompt: str, user_prompt: str, task: str = "general") -> str | None:
        state = get_effective_llm_state()
        primary = state["active_provider"]
        if primary == "local":
            return None

        settings = get_settings()
        temp = self._TASK_TEMPS.get(task, 0.3)
        timeout_s = 16.0 if task in {"long_doc", "comparison", "extraction"} else 10.0

        # Build prioritized provider fallback chain when multiple keys exist
        chain: list[tuple[str, str, str]] = []
        candidates = {
            "gemini": (state.get("_gem_key") or "", settings.gemini_model),
            "groq": (state.get("_groq_key") or "", settings.groq_model),
            "openai": (state.get("_oai_key") or "", settings.openai_model),
        }
        order = [primary] + [p for p in ("gemini", "groq", "openai") if p != primary]
        for prov in order:
            key, default_m = candidates.get(prov, ("", ""))
            if key:
                chosen_m = state["active_model"] if prov == primary else default_m
                chain.append((prov, chosen_m, key))

        for prov, model_name, key in chain:
            for attempt in range(2):
                try:
                    out = await self._call_single_provider(
                        prov,
                        model_name,
                        key,
                        state["_oai_base"],
                        system_prompt,
                        user_prompt,
                        temp,
                        timeout_s,
                    )
                    if out:
                        metrics.record_llm_call(prov, ok=True)
                        return out
                except Exception as exc:
                    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
                        is_transient = True
                    elif isinstance(exc, httpx.HTTPStatusError):
                        is_transient = exc.response.status_code in {429, 502, 503, 504}
                    else:
                        is_transient = False
                    metrics.record_llm_call(prov, ok=False)
                    logger.warning("LLM provider '%s' attempt %d failed (%s): %s", prov, attempt + 1, task, type(exc).__name__)
                    if attempt == 0 and is_transient:
                        await asyncio.sleep(0.1)
                        continue
                    break
        return None

    async def stream_text(self, full_text: str, chunk_size: int = 140) -> AsyncIterator[str]:
        """Stream response cleanly in natural word-boundary chunks."""
        words = full_text.split(" ")
        buf: list[str] = []
        buf_len = 0
        for w in words:
            buf.append(w)
            buf_len += len(w) + 1
            if buf_len >= chunk_size:
                yield " ".join(buf) + " "
                buf.clear()
                buf_len = 0
        if buf:
            yield " ".join(buf)


async def extract_document_text_vision(
    file_bytes: bytes,
    mime_type: str,
    filename: str,
) -> str | None:
    """Transcribe text verbatim from policy screenshots/images or scanned PDFs when a Vision key is configured."""
    import base64

    state = get_effective_llm_state()
    gem_key = state.get("_gem_key")
    oai_key = state.get("_oai_key")

    ocr_prompt = (
        f"You are a precise insurance document OCR transcriber inspecting `{filename}`. "
        "Extract and transcribe ALL visible text verbatim: insurer name, policy name, coverage/sum insured, "
        "premiums, deductibles, co-payments, waiting periods, exclusions, dates, and table values. "
        "Keep page/section structure clear. Never invent or guess unreadable numbers."
    )

    try:
        if gem_key:
            b64 = base64.b64encode(file_bytes).decode("ascii")
            gem_model = state.get("active_model") if state["active_provider"] == "gemini" else "gemini-3.1-flash-lite"
            gen_cfg: dict = {"temperature": 0.1}
            if "2.5" in gem_model:
                gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}
            client = _get_http_client()
            r = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{gem_model}:generateContent",
                headers={"x-goog-api-key": gem_key},
                json={
                    "contents": [
                        {
                            "role": "user",
                            "parts": [
                                {"text": ocr_prompt},
                                {"inlineData": {"mimeType": mime_type, "data": b64}},
                            ],
                        }
                    ],
                    "generationConfig": gen_cfg,
                },
                timeout=float(get_settings().ocr_timeout_seconds),
            )
            r.raise_for_status()
            data = r.json()
            candidates = data.get("candidates") or []
            if candidates:
                parts = ((candidates[0].get("content") or {}).get("parts")) or []
                txt = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                if txt:
                    return txt

        if oai_key and mime_type.startswith("image/"):
            b64 = base64.b64encode(file_bytes).decode("ascii")
            client = _get_http_client()
            oai_model = state.get("active_model") if state["active_provider"] == "openai" else get_settings().openai_model
            r = await client.post(
                f"{state['_oai_base'].rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {oai_key}"},
                json={
                    "model": oai_model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": ocr_prompt},
                                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                            ],
                        }
                    ],
                    "temperature": 0.1,
                },
                timeout=float(get_settings().ocr_timeout_seconds),
            )
            r.raise_for_status()
            data = r.json()
            txt = (data["choices"][0]["message"]["content"] or "").strip()
            if txt:
                return txt
    except Exception as exc:
        status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        logger.warning(
            "Vision OCR failed for %s (%s%s)",
            filename,
            type(exc).__name__,
            f", status={status}" if status is not None else "",
        )
    return None
