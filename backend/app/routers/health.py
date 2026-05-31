import asyncio

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from starlette.requests import Request

from backend.observability.metrics import inc_llm_probe_event
from backend.app.runtime.container import AppContainer, get_app_container
from backend.app.services.tenant_audit_log import append_tenant_audit_event
from backend.security.access_control import require_role

router = APIRouter(prefix="", tags=["health"])


class LlmProbeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(default="Devuelve una frase breve de prueba.", min_length=3, max_length=400)


class LlmProbeResponse(BaseModel):
    status: str
    provider: str
    model: str
    confidence: str
    answer_excerpt: str


@router.get("/health")
def health(_: Request) -> dict[str, str]:
    return {"status": "ok"}


@router.post("/health/llm-probe", response_model=LlmProbeResponse)
async def health_llm_probe(
    body: LlmProbeRequest,
    token: dict[str, str] = Depends(require_role("admin")),
    container: AppContainer = Depends(get_app_container),
) -> LlmProbeResponse:
    cfg = container.config.llm
    provider = str(cfg.provider)

    if not cfg.enabled:
        inc_llm_probe_event(provider, "disabled")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="LLM is disabled")

    if provider in {"gemini", "openai_compatible"} and not cfg.api_key:
        inc_llm_probe_event(provider, "missing_key")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="LLM API key not configured")

    try:
        output = await asyncio.to_thread(
            container.llm_runtime.generate_structured_clinical_response,
            query_type="general",
            transcript=body.prompt,
            ocr_text="",
            urgency_level="low",
            recommended_action="Prueba de conectividad LLM",
            context_summary="Autoprueba de salud del servicio LLM",
            citations=[],
        )
    except Exception:
        inc_llm_probe_event(provider, "error")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="LLM probe failed")

    answer = str(output.get("patient_friendly_answer") or "").strip()
    excerpt = answer[:220] if answer else "[empty]"
    confidence = str(output.get("confidence") or "0.00").strip()

    append_tenant_audit_event(
        tenant_id=str(token.get("tenant_id") or "global"),
        actor_subject=str(token.get("sub") or ""),
        actor_role=str(token.get("role") or "admin"),
        action="health_llm_probe",
        resource="health.llm-probe",
        before=None,
        after={
            "status": "ok",
            "provider": provider,
            "model": str(cfg.model),
            "prompt_chars": len(body.prompt),
        },
    )
    inc_llm_probe_event(provider, "ok")

    return LlmProbeResponse(
        status="ok",
        provider=provider,
        model=str(cfg.model),
        confidence=confidence,
        answer_excerpt=excerpt,
    )
