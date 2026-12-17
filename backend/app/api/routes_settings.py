"""LLM provider configuration endpoints (secrets never returned; mutations require Admin role)."""

from fastapi import APIRouter, Depends

from app.ai.llm_provider import get_effective_llm_state, set_runtime_llm_config
from app.api.routes_auth import AuthUser, get_current_user, require_admin
from app.schemas.schemas import LLMSettingsSchema, UpdateLLMSettingsRequest

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("/llm", response_model=LLMSettingsSchema)
def get_llm_settings(user: AuthUser = Depends(get_current_user)):
    s = get_effective_llm_state()
    return LLMSettingsSchema(
        active_provider=s["active_provider"],
        configured_provider=s["configured_provider"],
        active_model=s["active_model"],
        has_gemini_key=s["has_gemini_key"],
        has_groq_key=s["has_groq_key"],
        has_openai_key=s["has_openai_key"],
    )


@router.post("/llm", response_model=LLMSettingsSchema)
def update_llm_settings(
    payload: UpdateLLMSettingsRequest,
    admin_user: AuthUser = Depends(require_admin),
):
    set_runtime_llm_config(
        provider=payload.provider,
        gemini_api_key=payload.gemini_api_key,
        groq_api_key=payload.groq_api_key,
        openai_api_key=payload.openai_api_key,
        model=payload.model,
    )
    return get_llm_settings(user=admin_user)
