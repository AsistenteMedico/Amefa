from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response, StreamingResponse
import asyncio
import json

from backend.app.models.schemas import ConsultAudioPayload, ConsultImagePayload, ConsultResult, ConsultTextPayload
from backend.app.runtime.container import AppContainer, get_app_container
from backend.app.services.async_consult_service import (
    enqueue_audio_job,
    enqueue_image_job,
    build_signed_result_path,
    enqueue_text_job,
    get_job,
    get_job_result,
    get_public_job,
    verify_signed_result,
)
from backend.app.services.consult_service import (
    get_consult_tenant_id,
    get_consult_result,
    process_consult_audio,
    process_consult_image,
    process_consult_text,
)
from backend.app.services.tenant_plan_quota import check_and_consume_tenant_quota
from backend.app.services.tenant_plan_quota import record_tenant_usage_event
from backend.app.services.tts_service import synthesize_speech, tts_enabled
from backend.app.services.tenant_feature_flags import is_tenant_feature_enabled
from backend.observability.metrics import inc_tenant_quota_event, set_tenant_quota_remaining
from backend.security.access_control import ensure_device_access, ensure_tenant_access, require_jwt

router = APIRouter(prefix="/consult", tags=["consult"])


def _ensure_async_consult_enabled(token: dict[str, Any]) -> None:
    tenant_id = str(token.get("tenant_id") or "")
    if is_tenant_feature_enabled(tenant_id, "async_consult", default=True):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Feature 'async_consult' disabled for tenant",
    )


def _enforce_tenant_quota(token: dict[str, Any], modality: str) -> None:
    tenant_id = str(token.get("tenant_id") or "")
    quota = check_and_consume_tenant_quota(tenant_id, modality)
    plan = str(quota.get("plan") or "free")
    allowed = bool(quota.get("allowed", False))

    set_tenant_quota_remaining(
        tenant_id,
        plan,
        modality,
        "minute",
        int(quota.get("remaining_minute", 0)),
    )
    set_tenant_quota_remaining(
        tenant_id,
        plan,
        modality,
        "day",
        int(quota.get("remaining_day", 0)),
    )

    if allowed:
        inc_tenant_quota_event(tenant_id, plan, modality, "allowed")
        record_tenant_usage_event(tenant_id, modality)
        return

    inc_tenant_quota_event(tenant_id, plan, modality, "blocked")
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail=(
            f"Tenant quota exceeded for plan={plan} modality={modality} "
            f"limits(minute={quota.get('per_minute_limit')}, day={quota.get('per_day_limit')})"
        ),
    )


@router.post("/audio", response_model=ConsultResult)
async def consult_audio(
    payload: ConsultAudioPayload,
    token: dict[str, Any] = Depends(require_jwt),
    container: AppContainer = Depends(get_app_container),
) -> ConsultResult:
    _enforce_tenant_quota(token, "audio")
    ensure_device_access(token, payload.device_id)
    return await asyncio.to_thread(
        process_consult_audio,
        payload,
        storage_backend=container.storage,
        llm_generator=container.llm_runtime.generate_structured_clinical_response,
        tenant_id=str(token.get("tenant_id") or ""),
    )


@router.post("/image", response_model=ConsultResult)
async def consult_image(
    payload: ConsultImagePayload,
    token: dict[str, Any] = Depends(require_jwt),
    container: AppContainer = Depends(get_app_container),
) -> ConsultResult:
    _enforce_tenant_quota(token, "image")
    ensure_device_access(token, payload.device_id)
    return await asyncio.to_thread(
        process_consult_image,
        payload,
        storage_backend=container.storage,
        llm_generator=container.llm_runtime.generate_structured_clinical_response,
        tenant_id=str(token.get("tenant_id") or ""),
    )


@router.post("/text", response_model=ConsultResult)
async def consult_text(
    payload: ConsultTextPayload,
    token: dict[str, Any] = Depends(require_jwt),
    container: AppContainer = Depends(get_app_container),
) -> ConsultResult:
    _enforce_tenant_quota(token, "text")
    ensure_device_access(token, payload.device_id)
    return await asyncio.to_thread(
        process_consult_text,
        payload,
        storage_backend=container.storage,
        llm_generator=container.llm_runtime.generate_structured_clinical_response,
        tenant_id=str(token.get("tenant_id") or ""),
    )


@router.get("/{consult_id}", response_model=ConsultResult)
def consult_by_id(
    consult_id: str,
    token: dict[str, Any] = Depends(require_jwt),
    container: AppContainer = Depends(get_app_container),
) -> ConsultResult:
    tenant_id = get_consult_tenant_id(consult_id, storage_backend=container.storage)
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consult not found")
    ensure_tenant_access(token, tenant_id)

    record = get_consult_result(consult_id, storage_backend=container.storage)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consult not found")
    ensure_device_access(token, record.device_id)
    return record


@router.get("/{consult_id}/tts", response_class=Response)
def consult_tts(
    consult_id: str,
    token: dict[str, Any] = Depends(require_jwt),
    container: AppContainer = Depends(get_app_container),
) -> Response:
    """Devuelve la respuesta clínica en formato audio WAV sintetizado (TTS)."""
    if not tts_enabled():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TTS service not enabled. Set AI_TTS_ENABLED=true and start with --profile tts.",
        )
    tenant_id = get_consult_tenant_id(consult_id, storage_backend=container.storage)
    if tenant_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consult not found")
    ensure_tenant_access(token, tenant_id)

    record = get_consult_result(consult_id, storage_backend=container.storage)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consult not found")
    ensure_device_access(token, record.device_id)
    text = record.response_text or ""
    if not text.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No response text to synthesize")
    wav_bytes = synthesize_speech(text, language=getattr(record, "language", "es"))
    if not wav_bytes:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TTS synthesis failed — check TTS service logs.",
        )
    return Response(content=wav_bytes, media_type="audio/wav")


@router.post("/async/text", status_code=status.HTTP_202_ACCEPTED)
async def consult_text_async(
    payload: ConsultTextPayload,
    token: dict[str, Any] = Depends(require_jwt),
) -> dict[str, str | int]:
    _ensure_async_consult_enabled(token)
    _enforce_tenant_quota(token, "text")
    ensure_device_access(token, payload.device_id)

    try:
        queued_payload = payload.model_dump()
        queued_payload["tenant_id"] = str(token.get("tenant_id") or "")
        job_id = await asyncio.to_thread(enqueue_text_job, queued_payload)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Async queue unavailable: {exc}",
        ) from exc

    return {
        "job_id": job_id,
        "modality": "text",
        "status": "queued",
        "status_url": f"/consult/async/jobs/{job_id}",
        "events_url": f"/consult/async/jobs/{job_id}/events",
        "result_url": build_signed_result_path(job_id),
    }


@router.post("/async/audio", status_code=status.HTTP_202_ACCEPTED)
async def consult_audio_async(
    payload: ConsultAudioPayload,
    token: dict[str, Any] = Depends(require_jwt),
) -> dict[str, str | int]:
    _ensure_async_consult_enabled(token)
    _enforce_tenant_quota(token, "audio")
    ensure_device_access(token, payload.device_id)

    try:
        queued_payload = payload.model_dump()
        queued_payload["tenant_id"] = str(token.get("tenant_id") or "")
        job_id = await asyncio.to_thread(enqueue_audio_job, queued_payload)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Async queue unavailable: {exc}",
        ) from exc

    return {
        "job_id": job_id,
        "modality": "audio",
        "status": "queued",
        "status_url": f"/consult/async/jobs/{job_id}",
        "events_url": f"/consult/async/jobs/{job_id}/events",
        "result_url": build_signed_result_path(job_id),
    }


@router.post("/async/image", status_code=status.HTTP_202_ACCEPTED)
async def consult_image_async(
    payload: ConsultImagePayload,
    token: dict[str, Any] = Depends(require_jwt),
) -> dict[str, str | int]:
    _ensure_async_consult_enabled(token)
    _enforce_tenant_quota(token, "image")
    ensure_device_access(token, payload.device_id)

    try:
        queued_payload = payload.model_dump()
        queued_payload["tenant_id"] = str(token.get("tenant_id") or "")
        job_id = await asyncio.to_thread(enqueue_image_job, queued_payload)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Async queue unavailable: {exc}",
        ) from exc

    return {
        "job_id": job_id,
        "modality": "image",
        "status": "queued",
        "status_url": f"/consult/async/jobs/{job_id}",
        "events_url": f"/consult/async/jobs/{job_id}/events",
        "result_url": build_signed_result_path(job_id),
    }


@router.get("/async/jobs/{job_id}")
async def consult_async_job_status(
    job_id: str,
    token: dict[str, Any] = Depends(require_jwt),
) -> dict[str, Any]:
    job = await asyncio.to_thread(get_job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Async consult job not found")

    ensure_device_access(token, str(job.get("device_id", "")))
    ensure_tenant_access(token, str(job.get("tenant_id", "")))
    public_job = await asyncio.to_thread(get_public_job, job_id)
    if public_job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Async consult job not found")
    return public_job


@router.get("/async/jobs/{job_id}/events")
async def consult_async_job_events(
    job_id: str,
    request: Request,
    token: dict[str, Any] = Depends(require_jwt),
) -> StreamingResponse:
    job = await asyncio.to_thread(get_job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Async consult job not found")
    ensure_device_access(token, str(job.get("device_id", "")))
    ensure_tenant_access(token, str(job.get("tenant_id", "")))

    async def _event_stream() -> Any:
        last_payload = ""
        while True:
            if await request.is_disconnected():
                break

            snapshot = await asyncio.to_thread(get_public_job, job_id)
            if snapshot is None:
                yield "event: error\ndata: {\"detail\":\"job not found\"}\n\n"
                break

            payload = json.dumps(snapshot, ensure_ascii=False)
            if payload != last_payload:
                yield f"event: update\ndata: {payload}\n\n"
                last_payload = payload

            if snapshot.get("status") in {"completed", "failed"}:
                yield "event: done\ndata: {}\n\n"
                break

            await asyncio.sleep(1.0)

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/async/jobs/{job_id}/result-url")
async def consult_async_result_url(
    job_id: str,
    ttl_seconds: int = Query(default=300, ge=30, le=3600),
    token: dict[str, Any] = Depends(require_jwt),
) -> dict[str, str]:
    job = await asyncio.to_thread(get_job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Async consult job not found")

    ensure_device_access(token, str(job.get("device_id", "")))
    ensure_tenant_access(token, str(job.get("tenant_id", "")))
    if str(job.get("status", "")) != "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Async consult result is not ready")

    return {"result_url": build_signed_result_path(job_id, ttl_seconds=ttl_seconds)}


@router.get("/async/jobs/{job_id}/result")
async def consult_async_result(
    job_id: str,
    exp: int = Query(...),
    sig: str = Query(..., min_length=16),
    token: dict[str, Any] = Depends(require_jwt),
) -> dict[str, Any]:
    if not verify_signed_result(job_id, exp, sig):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or expired signed URL")

    job = await asyncio.to_thread(get_job, job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Async consult job not found")

    ensure_device_access(token, str(job.get("device_id", "")))
    ensure_tenant_access(token, str(job.get("tenant_id", "")))
    if str(job.get("status", "")) != "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Async consult result is not ready")

    result_payload = await asyncio.to_thread(get_job_result, job_id)
    if not result_payload:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Async consult result not found")
    return result_payload
