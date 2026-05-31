from __future__ import annotations

import logging
import time

from backend.app.models.schemas import ConsultAudioPayload, ConsultImagePayload, ConsultTextPayload
from backend.app.runtime.container import get_app_container
from backend.app.services.async_consult_service import (
    claim_next_job,
    complete_text_job,
    fail_job,
    mark_job_stage,
)
from backend.app.services.consult_service import process_consult_audio, process_consult_image, process_consult_text


_log = logging.getLogger("backend.async_worker")


def run_forever(poll_timeout_seconds: int = 5) -> None:
    _log.info("Async consult worker started")
    while True:
        try:
            job = claim_next_job(modalities=("text", "audio", "image"), block_seconds=poll_timeout_seconds)
            if not job:
                continue

            job_id = str(job.get("job_id", "")).strip()
            if not job_id:
                continue

            modality = str(job.get("modality", "text")).strip().lower() or "text"

            mark_job_stage(job_id, stage="validating", progress=20)
            raw_payload = dict(job.get("payload", {}))

            mark_job_stage(job_id, stage="processing", progress=65)
            container = get_app_container()
            tenant_id = str(raw_payload.get("tenant_id") or str(job.get("tenant_id") or ""))
            if modality == "audio":
                payload = ConsultAudioPayload(**raw_payload)
                result = process_consult_audio(
                    payload,
                    storage_backend=container.storage,
                    llm_generator=container.llm_runtime.generate_structured_clinical_response,
                    tenant_id=tenant_id,
                )
            elif modality == "image":
                payload = ConsultImagePayload(**raw_payload)
                result = process_consult_image(
                    payload,
                    storage_backend=container.storage,
                    llm_generator=container.llm_runtime.generate_structured_clinical_response,
                    tenant_id=tenant_id,
                )
            else:
                payload = ConsultTextPayload(**raw_payload)
                result = process_consult_text(
                    payload,
                    storage_backend=container.storage,
                    llm_generator=container.llm_runtime.generate_structured_clinical_response,
                    tenant_id=tenant_id,
                )

            mark_job_stage(job_id, stage="finalizing", progress=90)
            complete_text_job(job_id, result.model_dump())
            _log.info("Async consult completed job_id=%s modality=%s", job_id, modality)
        except Exception as exc:  # pragma: no cover - runtime resilience
            try:
                if "job_id" in locals() and job_id:
                    fail_job(job_id, str(exc))
            except Exception:
                pass
            _log.exception("Async consult worker error: %s", exc)
            time.sleep(1.0)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_forever()
