import uuid
import logging
import os
import time
import atexit
import threading
from dataclasses import dataclass
from concurrent.futures import Future, ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from collections.abc import Callable

from backend.app.models.schemas import ConsultAudioPayload, ConsultImagePayload, ConsultResult, ConsultTextPayload
from backend.app.services.guardrails_service import assess_urgency
from backend.app.services.input_validation import (
    decode_validate_and_preprocess_image_base64,
    decode_audio_pcm_base64,
    validate_audio_max_bytes,
    validate_timestamp,
)
from backend.app.services.llm_service import generate_structured_clinical_response, get_llm_settings
from backend.app.services.ocr_service import extract_text_from_image
from backend.app.services.rag_service import retrieve_context, summarize_context
from backend.app.services.stt_service import transcribe_audio
from backend.app.services.tenant_byok_service import wrap_tenant_llm_generator
from backend.app.utils.storage import StorageBackend, get_storage_backend

try:
    from backend.observability.metrics import (
        inc_ai_consult_degraded as _inc_ai_consult_degraded,
        observe_ai_consult_budget_remaining as _observe_ai_consult_budget_remaining,
        observe_ai_input_size as _observe_ai_input_size,
        set_ai_stage_inflight as _set_ai_stage_inflight,
        observe_ai_stage_latency as _observe_ai_stage_latency,
    )
except Exception:  # pragma: no cover
    _inc_ai_consult_degraded = None  # type: ignore[assignment]
    _observe_ai_consult_budget_remaining = None  # type: ignore[assignment]
    _observe_ai_input_size = None  # type: ignore[assignment]
    _set_ai_stage_inflight = None  # type: ignore[assignment]
    _observe_ai_stage_latency = None  # type: ignore[assignment]

_MEDICAL_DISCLAIMER = (
    "Esta respuesta es orientativa y no sustituye una evaluacion medica profesional. "
    "Ante signos de alarma, acude a urgencias."
)
_log = logging.getLogger(__name__)
_stage_executor: ThreadPoolExecutor | None = None
_stage_executor_workers: int | None = None
_stage_executor_lock = threading.Lock()
_stage_semaphores: dict[str, tuple[int, threading.BoundedSemaphore]] = {}
_stage_semaphore_lock = threading.Lock()
_stage_limit_cache: dict[str, tuple[int, float]] = {}
_stage_limit_cache_lock = threading.Lock()
_stage_inflight: dict[tuple[str, str], int] = {}
_stage_inflight_lock = threading.Lock()


def _normalize_tenant_id(tenant_id: str | None) -> str | None:
    normalized = (tenant_id or "").strip().lower()
    return normalized or None


def _legacy_tenant_id_from_device(device_id: str) -> str:
    return device_id.strip().lower()


def _env_float(name: str, default: float, min_value: float = 0.0, max_value: float = 300.0) -> float:
    try:
        value = float(os.getenv(name, str(default)))
    except (ValueError, TypeError):
        value = default
    return max(min_value, min(max_value, value))


def _env_int(name: str, default: int, min_value: int = 1, max_value: int = 256) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (ValueError, TypeError):
        value = default
    return max(min_value, min(max_value, value))


def _consult_stage_executor_max_workers() -> int:
    cpu = os.cpu_count() or 4
    default_workers = max(4, min(32, cpu * 2))
    return _env_int("AI_CONSULT_STAGE_EXECUTOR_MAX_WORKERS", default_workers, 1, 64)


def _consult_stage_max_inflight(stage: str) -> int:
    now = time.monotonic()
    with _stage_limit_cache_lock:
        cached = _stage_limit_cache.get(stage)
        if cached is not None and now - cached[1] <= 1.0:
            return cached[0]

    env_name = f"AI_CONSULT_STAGE_{stage.upper()}_MAX_INFLIGHT"
    value = _env_int(env_name, 16, 1, 128)
    with _stage_limit_cache_lock:
        _stage_limit_cache[stage] = (value, now)
    return value


def _consult_stage_acquire_timeout_seconds(timeout_seconds: float | None) -> float:
    configured = _env_float("AI_CONSULT_STAGE_ACQUIRE_TIMEOUT_SECONDS", 0.10, 0.0, 5.0)
    if timeout_seconds is None or timeout_seconds <= 0:
        return configured
    return min(timeout_seconds, configured if configured > 0 else timeout_seconds)


def _get_stage_semaphore(stage: str) -> threading.BoundedSemaphore:
    limit = _consult_stage_max_inflight(stage)
    with _stage_semaphore_lock:
        item = _stage_semaphores.get(stage)
        if item is not None and item[0] == limit:
            return item[1]
        semaphore = threading.BoundedSemaphore(value=limit)
        _stage_semaphores[stage] = (limit, semaphore)
        return semaphore


def _set_stage_inflight_metric(modality: str, stage: str, delta: int) -> None:
    key = (modality, stage)
    with _stage_inflight_lock:
        current = _stage_inflight.get(key, 0)
        updated = max(0, current + delta)
        _stage_inflight[key] = updated
    if _set_ai_stage_inflight is not None:
        _set_ai_stage_inflight(stage, modality, updated)


def _get_stage_executor() -> ThreadPoolExecutor:
    global _stage_executor, _stage_executor_workers
    workers = _consult_stage_executor_max_workers()
    with _stage_executor_lock:
        if _stage_executor is not None and _stage_executor_workers == workers:
            return _stage_executor
        if _stage_executor is not None:
            _stage_executor.shutdown(wait=False, cancel_futures=True)
        _stage_executor = ThreadPoolExecutor(
            max_workers=workers,
            thread_name_prefix="consult-stage",
        )
        _stage_executor_workers = workers
        return _stage_executor


def _close_stage_executor() -> None:
    global _stage_executor, _stage_executor_workers
    with _stage_executor_lock:
        if _stage_executor is not None:
            _stage_executor.shutdown(wait=False, cancel_futures=True)
            _stage_executor = None
            _stage_executor_workers = None


atexit.register(_close_stage_executor)


def reset_consult_runtime() -> None:
    """Reset consult runtime shared state for deterministic tests and hot-reload scenarios."""
    _close_stage_executor()
    with _stage_semaphore_lock:
        _stage_semaphores.clear()
    with _stage_limit_cache_lock:
        _stage_limit_cache.clear()
    with _stage_inflight_lock:
        _stage_inflight.clear()


def _consult_total_budget_seconds() -> float:
    return _env_float("AI_CONSULT_TOTAL_BUDGET_SECONDS", 20.0, 0.1, 300.0)


def _consult_budget_stage_stt_seconds() -> float:
    return _env_float("AI_CONSULT_STAGE_STT_BUDGET_SECONDS", 6.0, 0.0, 300.0)


def _consult_budget_stage_ocr_seconds() -> float:
    return _env_float("AI_CONSULT_STAGE_OCR_BUDGET_SECONDS", 5.0, 0.0, 300.0)


def _consult_budget_stage_rag_seconds() -> float:
    return _env_float("AI_CONSULT_STAGE_RAG_BUDGET_SECONDS", 2.0, 0.0, 300.0)


def _consult_budget_stage_llm_seconds() -> float:
    return _env_float("AI_CONSULT_STAGE_LLM_BUDGET_SECONDS", 7.0, 0.0, 300.0)


@dataclass(frozen=True)
class _ConsultRuntimeConfig:
    total_budget_seconds: float
    stt_budget_seconds: float
    ocr_budget_seconds: float
    rag_budget_seconds: float
    llm_budget_seconds: float


def _consult_runtime_config() -> _ConsultRuntimeConfig:
    # Snapshot env-driven knobs once per request to avoid repeated getenv calls in hot path.
    return _ConsultRuntimeConfig(
        total_budget_seconds=_consult_total_budget_seconds(),
        stt_budget_seconds=_consult_budget_stage_stt_seconds(),
        ocr_budget_seconds=_consult_budget_stage_ocr_seconds(),
        rag_budget_seconds=_consult_budget_stage_rag_seconds(),
        llm_budget_seconds=_consult_budget_stage_llm_seconds(),
    )


class _ConsultBudget:
    def __init__(self, total_seconds: float):
        self.total_seconds = total_seconds
        self.started_at = time.perf_counter()

    def elapsed(self) -> float:
        return time.perf_counter() - self.started_at

    def remaining(self) -> float:
        return max(0.0, self.total_seconds - self.elapsed())


def _record_stage_metric(modality: str, stage: str, duration_seconds: float) -> None:
    if _observe_ai_stage_latency is None:
        return
    _observe_ai_stage_latency(stage, modality, duration_seconds)


def _inc_degraded_metric(modality: str, stage: str, reason: str = "budget") -> None:
    if _inc_ai_consult_degraded is None:
        return
    _inc_ai_consult_degraded(modality, stage, reason)


def _observe_input_metric(modality: str, metric: str, value: float) -> None:
    if _observe_ai_input_size is None:
        return
    _observe_ai_input_size(modality, metric, value)


def _observe_budget_metric(modality: str, stage: str, remaining_seconds: float) -> None:
    if _observe_ai_consult_budget_remaining is None:
        return
    _observe_ai_consult_budget_remaining(modality, stage, remaining_seconds)


def _run_stage(modality: str, stage: str, fn, timeout_seconds: float | None = None):
    """Run one consult pipeline stage with concurrency control and optional timeout.

    The stage acquires an inflight slot, records stage metrics, and executes the
    callable inline or through the shared executor depending on the configured
    timeout budget.
    """
    started = time.perf_counter()
    future: Future | None = None
    semaphore: threading.BoundedSemaphore | None = None
    acquired_slot = False
    try:
        semaphore = _get_stage_semaphore(stage)
        acquire_timeout = _consult_stage_acquire_timeout_seconds(timeout_seconds)
        acquired_slot = semaphore.acquire(timeout=acquire_timeout if acquire_timeout > 0 else None)
        if not acquired_slot:
            raise TimeoutError(
                f"Consult stage saturated stage={stage} max_inflight={_consult_stage_max_inflight(stage)}"
            )
        _set_stage_inflight_metric(modality, stage, 1)

        if timeout_seconds is None or timeout_seconds <= 0:
            result = fn()
        else:
            future = _get_stage_executor().submit(fn)
            try:
                result = future.result(timeout=timeout_seconds)
            except FuturesTimeoutError:
                def _log_late_completion(done_future: Future) -> None:
                    try:
                        done_future.result()
                        _log.warning(
                            "Consult stage completed after timeout modality=%s stage=%s timeout=%.3fs",
                            modality,
                            stage,
                            timeout_seconds,
                        )
                    except Exception:
                        _log.warning(
                            "Consult stage failed after timeout modality=%s stage=%s timeout=%.3fs",
                            modality,
                            stage,
                            timeout_seconds,
                            exc_info=True,
                        )

                future.add_done_callback(_log_late_completion)
                future.cancel()
                raise
        return result
    except FuturesTimeoutError as exc:
        raise TimeoutError(f"Consult stage timeout stage={stage} timeout={timeout_seconds}") from exc
    finally:
        if acquired_slot and semaphore is not None:
            _set_stage_inflight_metric(modality, stage, -1)
            semaphore.release()
        _record_stage_metric(modality, stage, time.perf_counter() - started)


def _should_skip_stage(modality: str, budget: _ConsultBudget, stage_name: str, required_seconds: float) -> bool:
    """Return True when the remaining request budget cannot safely run a stage."""
    remaining = budget.remaining()
    _observe_budget_metric(modality, stage_name, remaining)
    if remaining <= 0:
        _log.warning("Consult budget exhausted; skipping stage=%s", stage_name)
        return True
    if required_seconds > 0 and remaining < required_seconds:
        _log.warning(
            "Consult budget low; skipping stage=%s remaining=%.3fs required=%.3fs",
            stage_name,
            remaining,
            required_seconds,
        )
        return True
    return False


def _budget_degraded_summary(query_type: str) -> str:
    return (
        f"Analisis orientativo ({query_type}) con informacion parcial por limite de tiempo de consulta"
    )


def _build_rag_payload(query_type: str, transcript: str, ocr_text: str) -> tuple[list[object], list[str], str]:
    rag = retrieve_context(query_type, transcript, top_k=3)
    rag_chunks_local = rag.get("chunks", [])
    citations_local = rag.get("citations", [])
    summary_local = summarize_context(query_type, transcript, ocr_text, rag_chunks_local)
    return rag_chunks_local, citations_local, summary_local


def _structured_budget_fallback(
    *,
    query_type: str,
    transcript: str,
    ocr_text: str,
    urgency_level: str,
    recommended_action: str,
    context_summary: str,
    citations: list[str],
) -> dict[str, object]:
    next_steps = [recommended_action]
    if citations:
        next_steps.append("Verificar informacion en fuentes clinicas citadas.")
    return {
        "patient_friendly_answer": (
            f"Orientacion ({query_type}): {context_summary}. "
            f"Nivel de urgencia: {urgency_level}. {recommended_action}"
        ),
        "clinical_summary": context_summary,
        "red_flags": [],
        "next_steps": next_steps,
        "confidence": "0.65",
    }


def process_consult_audio(
    payload: ConsultAudioPayload,
    storage_backend: StorageBackend | None = None,
    llm_generator: Callable[..., dict[str, object]] | None = None,
    tenant_id: str | None = None,
) -> ConsultResult:
    """Process an audio consult end-to-end under the per-request time budget.

    The flow validates input, runs STT, retrieves RAG context, calls the LLM,
    and persists the normalized consult result. When a stage times out or the
    budget is exhausted, it degrades to deterministic fallbacks instead of
    failing the whole request.
    """
    runtime_cfg = _consult_runtime_config()
    budget = _ConsultBudget(runtime_cfg.total_budget_seconds)

    # Validate timestamp before processing
    validate_timestamp(payload.timestamp, label="consult_audio.timestamp")
    
    raw_audio = decode_audio_pcm_base64(payload.audio_base64)
    validate_audio_max_bytes(raw_audio, label="consult_audio")
    _observe_input_metric("audio", "audio_bytes", len(raw_audio))
    transcript_hint = (payload.transcript_hint or "").strip()

    rag_prefetch_future: Future | None = None
    if transcript_hint and runtime_cfg.rag_budget_seconds > 0:
        rag_prefetch_future = _get_stage_executor().submit(
            lambda: _build_rag_payload(payload.query_type, transcript_hint, "")
        )

    if _should_skip_stage("audio", budget, "stt", runtime_cfg.stt_budget_seconds):
        _inc_degraded_metric("audio", "stt", "budget")
        transcript = (payload.transcript_hint or "").strip()
        stt_conf = 0.20
    else:
        try:
            transcript, stt_conf = _run_stage(
                "audio",
                "stt",
                lambda: transcribe_audio(raw_audio, payload.transcript_hint),
                runtime_cfg.stt_budget_seconds,
            )
        except TimeoutError:
            _inc_degraded_metric("audio", "stt", "timeout")
            transcript = transcript_hint
            stt_conf = 0.20

    urgency, action = assess_urgency(transcript)

    _observe_input_metric("audio", "prompt_chars", len(transcript))

    if _should_skip_stage("audio", budget, "rag", runtime_cfg.rag_budget_seconds):
        _inc_degraded_metric("audio", "rag", "budget")
        rag_chunks = []
        citations = []
        summary = _budget_degraded_summary(payload.query_type)
    else:
        try:
            if rag_prefetch_future is not None and transcript == transcript_hint:
                rag_timeout = max(0.05, min(runtime_cfg.rag_budget_seconds, budget.remaining()))
                rag_chunks, citations, summary = rag_prefetch_future.result(timeout=rag_timeout)
            else:
                rag_chunks, citations, summary = _run_stage(
                    "audio",
                    "rag",
                    lambda: _build_rag_payload(payload.query_type, transcript, ""),
                    runtime_cfg.rag_budget_seconds,
                )
        except TimeoutError:
            _inc_degraded_metric("audio", "rag", "timeout")
            rag_chunks = []
            citations = []
            summary = _budget_degraded_summary(payload.query_type)
        except Exception:
            _inc_degraded_metric("audio", "rag", "error")
            rag_chunks = []
            citations = []
            summary = _budget_degraded_summary(payload.query_type)

    if rag_prefetch_future is not None and not rag_prefetch_future.done():
        rag_prefetch_future.cancel()

    if _should_skip_stage("audio", budget, "llm", runtime_cfg.llm_budget_seconds):
        _inc_degraded_metric("audio", "llm", "budget")
        structured = _structured_budget_fallback(
            query_type=payload.query_type,
            transcript=transcript,
            ocr_text="",
            urgency_level=urgency,
            recommended_action=action,
            context_summary=summary,
            citations=citations,
        )
    else:
        llm_generate = wrap_tenant_llm_generator(
            llm_generator or generate_structured_clinical_response,
            tenant_id,
            provider=get_llm_settings().provider,
        )
        try:
            structured = _run_stage(
                "audio",
                "llm",
                lambda: llm_generate(
                    query_type=payload.query_type,
                    transcript=transcript,
                    ocr_text="",
                    urgency_level=urgency,
                    recommended_action=action,
                    context_summary=summary,
                    citations=citations,
                ),
                runtime_cfg.llm_budget_seconds,
            )
        except TimeoutError:
            _inc_degraded_metric("audio", "llm", "timeout")
            structured = _structured_budget_fallback(
                query_type=payload.query_type,
                transcript=transcript,
                ocr_text="",
                urgency_level=urgency,
                recommended_action=action,
                context_summary=summary,
                citations=citations,
            )

    response_text = str(structured.get("patient_friendly_answer", "")).strip() or (
        f"{summary}. Recomendacion: {action}"
    )

    return _persist_result(
        tenant_id=tenant_id,
        device_id=payload.device_id,
        timestamp=payload.timestamp,
        language=payload.language,
        modality="audio",
        query_type=payload.query_type,
        transcript=transcript,
        ocr_text="",
        response_text=response_text,
        urgency_level=urgency,
        recommended_action=action,
        citations=list(citations),
        structured_response=_normalize_structured(structured),
        ai_confidence=round(stt_conf, 3),
        storage_backend=storage_backend,
    )


def process_consult_image(
    payload: ConsultImagePayload,
    storage_backend: StorageBackend | None = None,
    llm_generator: Callable[..., dict[str, object]] | None = None,
    tenant_id: str | None = None,
) -> ConsultResult:
    """Process an image consult end-to-end under the per-request time budget.

    The flow validates and preprocesses the image, runs OCR, enriches the
    prompt with RAG context, obtains a structured response, and persists the
    final consult. Budget pressure degrades gracefully to partial answers.
    """
    runtime_cfg = _consult_runtime_config()
    budget = _ConsultBudget(runtime_cfg.total_budget_seconds)

    # Validate timestamp before processing
    validate_timestamp(payload.timestamp, label="consult_image.timestamp")
    
    raw_image, width, height, ocr_input = decode_validate_and_preprocess_image_base64(payload.image_base64)
    _observe_input_metric("image", "image_bytes", len(raw_image))
    _observe_input_metric("image", "image_pixels", float(width * height))

    if _should_skip_stage("image", budget, "ocr", runtime_cfg.ocr_budget_seconds):
        _inc_degraded_metric("image", "ocr", "budget")
        ocr_text = (payload.ocr_hint or "").strip()
        ocr_conf = 0.20 if ocr_text else 0.10
    else:
        try:
            ocr_text, ocr_conf = _run_stage(
                "image",
                "ocr",
                lambda: extract_text_from_image(ocr_input, payload.ocr_hint),
                runtime_cfg.ocr_budget_seconds,
            )
        except TimeoutError:
            _inc_degraded_metric("image", "ocr", "timeout")
            ocr_text = (payload.ocr_hint or "").strip()
            ocr_conf = 0.20 if ocr_text else 0.10

    text_for_assessment = " ".join(part for part in [payload.question or "", ocr_text] if part)
    _observe_input_metric("image", "prompt_chars", len(text_for_assessment))
    urgency, action = assess_urgency(text_for_assessment)
    if _should_skip_stage("image", budget, "rag", runtime_cfg.rag_budget_seconds):
        _inc_degraded_metric("image", "rag", "budget")
        rag_chunks = []
        citations = []
        summary = _budget_degraded_summary(payload.query_type)
    else:
        try:
            rag_chunks, citations, summary = _run_stage(
                "image",
                "rag",
                lambda: _build_rag_payload(payload.query_type, text_for_assessment, ocr_text),
                runtime_cfg.rag_budget_seconds,
            )
        except TimeoutError:
            _inc_degraded_metric("image", "rag", "timeout")
            rag_chunks = []
            citations = []
            summary = _budget_degraded_summary(payload.query_type)

    if _should_skip_stage("image", budget, "llm", runtime_cfg.llm_budget_seconds):
        _inc_degraded_metric("image", "llm", "budget")
        structured = _structured_budget_fallback(
            query_type=payload.query_type,
            transcript=payload.question or "",
            ocr_text=ocr_text,
            urgency_level=urgency,
            recommended_action=action,
            context_summary=summary,
            citations=citations,
        )
    else:
        llm_generate = wrap_tenant_llm_generator(
            llm_generator or generate_structured_clinical_response,
            tenant_id,
            provider=get_llm_settings().provider,
        )
        try:
            structured = _run_stage(
                "image",
                "llm",
                lambda: llm_generate(
                    query_type=payload.query_type,
                    transcript=payload.question or "",
                    ocr_text=ocr_text,
                    urgency_level=urgency,
                    recommended_action=action,
                    context_summary=summary,
                    citations=citations,
                ),
                runtime_cfg.llm_budget_seconds,
            )
        except TimeoutError:
            _inc_degraded_metric("image", "llm", "timeout")
            structured = _structured_budget_fallback(
                query_type=payload.query_type,
                transcript=payload.question or "",
                ocr_text=ocr_text,
                urgency_level=urgency,
                recommended_action=action,
                context_summary=summary,
                citations=citations,
            )

    response_text = str(structured.get("patient_friendly_answer", "")).strip() or (
        f"{summary}. Recomendacion: {action}"
    )

    return _persist_result(
        tenant_id=tenant_id,
        device_id=payload.device_id,
        timestamp=payload.timestamp,
        language=payload.language,
        modality="image",
        query_type=payload.query_type,
        transcript=payload.question or "",
        ocr_text=ocr_text,
        response_text=response_text,
        urgency_level=urgency,
        recommended_action=action,
        citations=list(citations),
        structured_response=_normalize_structured(structured),
        ai_confidence=round(ocr_conf, 3),
        storage_backend=storage_backend,
    )


def process_consult_text(
    payload: ConsultTextPayload,
    storage_backend: StorageBackend | None = None,
    llm_generator: Callable[..., dict[str, object]] | None = None,
    tenant_id: str | None = None,
) -> ConsultResult:
    """Process a text consult without requiring audio/image preprocessing."""
    runtime_cfg = _consult_runtime_config()
    budget = _ConsultBudget(runtime_cfg.total_budget_seconds)

    validate_timestamp(payload.timestamp, label="consult_text.timestamp")

    transcript = payload.text.strip()
    context_hint = (payload.context_hint or "").strip()
    rag_input = "\n".join(part for part in [context_hint, transcript] if part).strip()

    _observe_input_metric("text", "prompt_chars", len(rag_input or transcript))
    urgency, action = assess_urgency(rag_input or transcript)

    if _should_skip_stage("text", budget, "rag", runtime_cfg.rag_budget_seconds):
        _inc_degraded_metric("text", "rag", "budget")
        citations = []
        summary = _budget_degraded_summary(payload.query_type)
    else:
        try:
            _, citations, summary = _run_stage(
                "text",
                "rag",
                lambda: _build_rag_payload(payload.query_type, rag_input or transcript, ""),
                runtime_cfg.rag_budget_seconds,
            )
        except TimeoutError:
            _inc_degraded_metric("text", "rag", "timeout")
            citations = []
            summary = _budget_degraded_summary(payload.query_type)
        except Exception:
            _inc_degraded_metric("text", "rag", "error")
            citations = []
            summary = _budget_degraded_summary(payload.query_type)

    if _should_skip_stage("text", budget, "llm", runtime_cfg.llm_budget_seconds):
        _inc_degraded_metric("text", "llm", "budget")
        structured = _structured_budget_fallback(
            query_type=payload.query_type,
            transcript=transcript,
            ocr_text="",
            urgency_level=urgency,
            recommended_action=action,
            context_summary=summary,
            citations=citations,
        )
    else:
        llm_generate = wrap_tenant_llm_generator(
            llm_generator or generate_structured_clinical_response,
            tenant_id,
            provider=get_llm_settings().provider,
        )
        try:
            structured = _run_stage(
                "text",
                "llm",
                lambda: llm_generate(
                    query_type=payload.query_type,
                    transcript=transcript,
                    ocr_text=context_hint,
                    urgency_level=urgency,
                    recommended_action=action,
                    context_summary=summary,
                    citations=citations,
                ),
                runtime_cfg.llm_budget_seconds,
            )
        except TimeoutError:
            _inc_degraded_metric("text", "llm", "timeout")
            structured = _structured_budget_fallback(
                query_type=payload.query_type,
                transcript=transcript,
                ocr_text=context_hint,
                urgency_level=urgency,
                recommended_action=action,
                context_summary=summary,
                citations=citations,
            )

    response_text = str(structured.get("patient_friendly_answer", "")).strip() or (
        f"{summary}. Recomendacion: {action}"
    )

    confidence_raw = str(structured.get("confidence", "0.70")).strip()
    try:
        ai_confidence = float(confidence_raw)
    except ValueError:
        ai_confidence = 0.70

    return _persist_result(
        tenant_id=tenant_id,
        device_id=payload.device_id,
        timestamp=payload.timestamp,
        language=payload.language,
        modality="text",
        query_type=payload.query_type,
        transcript=transcript,
        ocr_text=context_hint,
        response_text=response_text,
        urgency_level=urgency,
        recommended_action=action,
        citations=list(citations),
        structured_response=_normalize_structured(structured),
        ai_confidence=round(ai_confidence, 3),
        storage_backend=storage_backend,
    )


def get_consult_result(
    consult_id: str,
    storage_backend: StorageBackend | None = None,
) -> ConsultResult | None:
    backend = storage_backend or get_storage_backend()
    record = backend.get_record("consult", consult_id)
    if not record:
        return None
    return ConsultResult(**record)


def get_consult_tenant_id(
    consult_id: str,
    storage_backend: StorageBackend | None = None,
) -> str | None:
    backend = storage_backend or get_storage_backend()
    record = backend.get_record("consult", consult_id)
    if not record:
        return None

    tenant = _normalize_tenant_id(str(record.get("tenant_id", "")))
    if tenant is not None:
        return tenant

    # Backward compatibility for historical consults created before tenant support.
    legacy_device_id = str(record.get("device_id", "")).strip()
    if not legacy_device_id:
        return None
    return _legacy_tenant_id_from_device(legacy_device_id)


def _persist_result(
    *,
    tenant_id: str | None = None,
    device_id: str,
    timestamp: int,
    language: str,
    modality: str,
    query_type: str,
    transcript: str,
    ocr_text: str,
    response_text: str,
    urgency_level: str,
    recommended_action: str,
    citations: list[str],
    structured_response: dict[str, str | list[str]],
    ai_confidence: float,
    storage_backend: StorageBackend | None = None,
) -> ConsultResult:
    consult_id = str(uuid.uuid4())
    normalized_tenant = _normalize_tenant_id(tenant_id) or _legacy_tenant_id_from_device(device_id)
    record = {
        "status": "completed",
        "consult_id": consult_id,
        "tenant_id": normalized_tenant,
        "device_id": device_id,
        "timestamp": timestamp,
        "language": language,
        "modality": modality,
        "query_type": query_type,
        "transcript": transcript,
        "ocr_text": ocr_text,
        "response_text": response_text,
        "urgency_level": urgency_level,
        "recommended_action": recommended_action,
        "disclaimer": _MEDICAL_DISCLAIMER,
        "citations": citations,
        "structured_response": structured_response,
        "ai_confidence": ai_confidence,
    }
    backend = storage_backend or get_storage_backend()
    backend.store_record("consult", consult_id, record)
    return ConsultResult(**record)


def _normalize_structured(
    structured: dict[str, object],
) -> dict[str, str | list[str]]:
    return {
        "patient_friendly_answer": str(structured.get("patient_friendly_answer", "")),
        "clinical_summary": str(structured.get("clinical_summary", "")),
        "confidence": str(structured.get("confidence", "0.70")),
        "red_flags": [str(item) for item in structured.get("red_flags", [])] if isinstance(structured.get("red_flags", []), list) else [],
        "next_steps": [str(item) for item in structured.get("next_steps", [])] if isinstance(structured.get("next_steps", []), list) else [],
    }
