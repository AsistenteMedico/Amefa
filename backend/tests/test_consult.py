import base64
import io

import pytest
from PIL import Image

from backend.app.services import consult_service
from backend.app.routers import consult as consult_router


@pytest.fixture(autouse=True)
def _consult_isolated_container(override_fresh_storage_container) -> None:
    override_fresh_storage_container()


def _audio_payload() -> dict:
    raw_audio = (b"\x00\x01" * 12000)
    return {
        "device_id": "device-123",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "symptoms",
        "audio_base64": base64.b64encode(raw_audio).decode(),
    }


def _image_payload() -> dict:
    buf = io.BytesIO()
    Image.new("RGB", (32, 24), color=(80, 110, 140)).save(buf, format="JPEG")
    raw_image = buf.getvalue()
    return {
        "device_id": "device-123",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "medication",
        "format": "jpeg",
        "image_base64": base64.b64encode(raw_image).decode(),
        "question": "que es este medicamento y para que sirve",
    }


def _text_payload() -> dict:
    return {
        "device_id": "device-123",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "general",
        "text": "Tengo dolor de cabeza y algo de fiebre desde ayer",
        "context_hint": "Paciente sin alergias conocidas",
    }


def test_consult_audio_requires_jwt(client) -> None:
    response = client.post("/consult/audio", json=_audio_payload())
    assert response.status_code == 401


def test_consult_text_requires_jwt(client) -> None:
    response = client.post("/consult/text", json=_text_payload())
    assert response.status_code == 401


def test_consult_audio_success(client, auth_headers) -> None:
    payload = _audio_payload()
    payload["transcript_hint"] = "tengo fiebre alta y dolor de garganta"
    response = client.post("/consult/audio", json=payload, headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["modality"] == "audio"
    assert data["query_type"] == "symptoms"
    assert data["consult_id"]
    assert data["response_text"]
    assert data["urgency_level"] in {"low", "high", "emergency"}
    assert "orientativa" in data["disclaimer"].lower()
    assert "structured_response" in data
    assert data["structured_response"]["patient_friendly_answer"]
    assert isinstance(data["structured_response"]["next_steps"], list)


def test_consult_audio_emergency_guardrail(client, auth_headers) -> None:
    payload = _audio_payload()
    payload["transcript_hint"] = "dolor de pecho y no puedo respirar"
    response = client.post("/consult/audio", json=payload, headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["urgency_level"] == "emergency"
    assert "urgencias" in data["recommended_action"].lower()


def test_consult_image_success_and_citations(client, auth_headers) -> None:
    payload = _image_payload()
    payload["ocr_hint"] = "Paracetamol 500 mg"
    response = client.post("/consult/image", json=payload, headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["modality"] == "image"
    assert data["query_type"] == "medication"
    assert "Paracetamol" in data["ocr_text"]
    assert any("DailyMed" in item for item in data["citations"])
    assert "clinical_summary" in data["structured_response"]


def test_consult_text_success(client, auth_headers) -> None:
    response = client.post("/consult/text", json=_text_payload(), headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert data["modality"] == "text"
    assert data["query_type"] == "general"
    assert data["consult_id"]
    assert data["transcript"] == _text_payload()["text"]
    assert data["ocr_text"] == _text_payload()["context_hint"]
    assert data["response_text"]
    assert data["structured_response"]["patient_friendly_answer"]


def test_consult_get_by_id(client, auth_headers) -> None:
    payload = _image_payload()
    payload["ocr_hint"] = "Ibuprofeno 400 mg"
    created = client.post("/consult/image", json=payload, headers=auth_headers)
    assert created.status_code == 200
    consult_id = created.json()["consult_id"]

    fetched = client.get(f"/consult/{consult_id}", headers=auth_headers)
    assert fetched.status_code == 200
    assert fetched.json()["consult_id"] == consult_id


def test_consult_get_unknown_returns_404(client, auth_headers) -> None:
    response = client.get("/consult/does-not-exist", headers=auth_headers)
    assert response.status_code == 404


def test_consult_image_invalid_format_422(client, auth_headers) -> None:
    payload = _image_payload()
    payload["format"] = "bmp"
    response = client.post("/consult/image", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_consult_audio_rejects_invalid_base64(client, auth_headers) -> None:
    payload = _audio_payload()
    payload["audio_base64"] = "@@not-base64@@"
    response = client.post("/consult/audio", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "no es Base64 valido" in response.json()["detail"]


def test_consult_audio_rejects_odd_pcm_length(client, auth_headers) -> None:
    payload = _audio_payload()
    payload["audio_base64"] = base64.b64encode(b"\x01\x02\x03").decode()
    response = client.post("/consult/audio", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "longitud de bytes impar" in response.json()["detail"]


def test_consult_image_rejects_invalid_base64(client, auth_headers) -> None:
    payload = _image_payload()
    payload["image_base64"] = "@@not-base64@@"
    response = client.post("/consult/image", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "no es Base64 valido" in response.json()["detail"]


def test_consult_image_rejects_corrupted_truncated_payload(client, auth_headers) -> None:
    payload = _image_payload()
    payload["image_base64"] = base64.b64encode(b"not-a-real-image").decode()
    response = client.post("/consult/image", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "imagen" in response.json()["detail"].lower()


def test_consult_audio_rejects_over_byte_limit(client, auth_headers, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_INPUT_MAX_AUDIO_BYTES", "100")
    payload = _audio_payload()
    response = client.post("/consult/audio", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "tamano de audio excede el maximo permitido" in response.json()["detail"]


def test_consult_image_rejects_over_side_limit(client, auth_headers, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_INPUT_MAX_IMAGE_SIDE_PX", "16")
    payload = _image_payload()
    response = client.post("/consult/image", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "resolucion excede el maximo permitido por lado" in response.json()["detail"]


def test_consult_audio_budget_skips_stt_rag_llm(
    client,
    auth_headers,
    monkeypatch: pytest.MonkeyPatch,
    override_llm_runtime,
    fake_llm_runtime,
) -> None:
    monkeypatch.setenv("AI_CONSULT_TOTAL_BUDGET_SECONDS", "0.1")
    monkeypatch.setenv("AI_CONSULT_STAGE_STT_BUDGET_SECONDS", "1.0")
    monkeypatch.setenv("AI_CONSULT_STAGE_RAG_BUDGET_SECONDS", "1.0")
    monkeypatch.setenv("AI_CONSULT_STAGE_LLM_BUDGET_SECONDS", "1.0")

    monkeypatch.setattr(consult_service, "transcribe_audio", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("STT should be skipped")))
    monkeypatch.setattr(consult_service, "retrieve_context", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("RAG should be skipped")))
    override_llm_runtime(fake_llm_runtime(should_raise=True))

    degraded_calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        consult_service,
        "_inc_degraded_metric",
        lambda modality, stage, reason="budget": degraded_calls.append((modality, stage, reason)),
    )

    payload = _audio_payload()
    payload["transcript_hint"] = "dolor de garganta"
    response = client.post("/consult/audio", json=payload, headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert "informacion parcial por limite de tiempo" in body["response_text"].lower()
    assert ("audio", "stt", "budget") in degraded_calls
    assert ("audio", "rag", "budget") in degraded_calls
    assert ("audio", "llm", "budget") in degraded_calls


def test_consult_image_budget_skips_ocr_rag_llm(
    client,
    auth_headers,
    monkeypatch: pytest.MonkeyPatch,
    override_llm_runtime,
    fake_llm_runtime,
) -> None:
    monkeypatch.setenv("AI_CONSULT_TOTAL_BUDGET_SECONDS", "0.1")
    monkeypatch.setenv("AI_CONSULT_STAGE_OCR_BUDGET_SECONDS", "1.0")
    monkeypatch.setenv("AI_CONSULT_STAGE_RAG_BUDGET_SECONDS", "1.0")
    monkeypatch.setenv("AI_CONSULT_STAGE_LLM_BUDGET_SECONDS", "1.0")

    monkeypatch.setattr(consult_service, "extract_text_from_image", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("OCR should be skipped")))
    monkeypatch.setattr(consult_service, "retrieve_context", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("RAG should be skipped")))
    override_llm_runtime(fake_llm_runtime(should_raise=True))

    degraded_calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        consult_service,
        "_inc_degraded_metric",
        lambda modality, stage, reason="budget": degraded_calls.append((modality, stage, reason)),
    )

    payload = _image_payload()
    payload["ocr_hint"] = "Paracetamol"
    response = client.post("/consult/image", json=payload, headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert "informacion parcial por limite de tiempo" in body["response_text"].lower()
    assert ("image", "ocr", "budget") in degraded_calls
    assert ("image", "rag", "budget") in degraded_calls
    assert ("image", "llm", "budget") in degraded_calls


def test_consult_audio_records_stage_latency_metrics(
    client,
    auth_headers,
    monkeypatch: pytest.MonkeyPatch,
    override_llm_runtime,
    fake_llm_runtime,
) -> None:
    monkeypatch.setenv("AI_CONSULT_TOTAL_BUDGET_SECONDS", "30")
    monkeypatch.setenv("AI_CONSULT_STAGE_STT_BUDGET_SECONDS", "0")
    monkeypatch.setenv("AI_CONSULT_STAGE_RAG_BUDGET_SECONDS", "0")
    monkeypatch.setenv("AI_CONSULT_STAGE_LLM_BUDGET_SECONDS", "0")

    monkeypatch.setattr(consult_service, "transcribe_audio", lambda *_args, **_kwargs: ("texto", 0.8))
    monkeypatch.setattr(consult_service, "retrieve_context", lambda *_args, **_kwargs: {"chunks": [], "citations": []})
    monkeypatch.setattr(consult_service, "summarize_context", lambda *_args, **_kwargs: "resumen")
    override_llm_runtime(
        fake_llm_runtime(
            {
                "patient_friendly_answer": "ok",
                "clinical_summary": "sum",
                "red_flags": [],
                "next_steps": [],
                "confidence": "0.8",
            }
        )
    )

    stage_calls: list[tuple[str, str, float]] = []
    monkeypatch.setattr(
        consult_service,
        "_record_stage_metric",
        lambda modality, stage, duration: stage_calls.append((modality, stage, duration)),
    )

    payload = _audio_payload()
    payload["transcript_hint"] = "texto"
    response = client.post("/consult/audio", json=payload, headers=auth_headers)

    assert response.status_code == 200
    stages = {(modality, stage) for modality, stage, _ in stage_calls}
    assert ("audio", "stt") in stages
    assert ("audio", "rag") in stages
    assert ("audio", "llm") in stages


def test_consult_sync_text_rejected_when_quota_exceeded(client, auth_headers, monkeypatch) -> None:
    monkeypatch.setattr(
        consult_router,
        "check_and_consume_tenant_quota",
        lambda *_args, **_kwargs: {
            "allowed": False,
            "plan": "free",
            "remaining_minute": 0,
            "remaining_day": 0,
            "per_minute_limit": 120,
            "per_day_limit": 5000,
        },
    )

    response = client.post("/consult/text", json=_text_payload(), headers=auth_headers)
    assert response.status_code == 429
    assert "Tenant quota exceeded" in response.json()["detail"]


def test_consult_audio_records_input_metrics(client, auth_headers, monkeypatch: pytest.MonkeyPatch) -> None:
    metric_calls: list[tuple[str, str, float]] = []
    monkeypatch.setattr(
        consult_service,
        "_observe_input_metric",
        lambda modality, metric, value: metric_calls.append((modality, metric, float(value))),
    )

    payload = _audio_payload()
    payload["transcript_hint"] = "dolor de garganta"
    response = client.post("/consult/audio", json=payload, headers=auth_headers)

    assert response.status_code == 200
    recorded = {(m, k) for m, k, _ in metric_calls}
    assert ("audio", "audio_bytes") in recorded
    assert ("audio", "prompt_chars") in recorded


def test_consult_image_records_input_metrics(client, auth_headers, monkeypatch: pytest.MonkeyPatch) -> None:
    metric_calls: list[tuple[str, str, float]] = []
    monkeypatch.setattr(
        consult_service,
        "_observe_input_metric",
        lambda modality, metric, value: metric_calls.append((modality, metric, float(value))),
    )

    payload = _image_payload()
    payload["ocr_hint"] = "Paracetamol"
    response = client.post("/consult/image", json=payload, headers=auth_headers)

    assert response.status_code == 200
    recorded = {(m, k) for m, k, _ in metric_calls}
    assert ("image", "image_bytes") in recorded
    assert ("image", "image_pixels") in recorded
    assert ("image", "prompt_chars") in recorded


def test_consult_audio_records_budget_remaining_metrics(client, auth_headers, monkeypatch: pytest.MonkeyPatch) -> None:
    budget_calls: list[tuple[str, str, float]] = []
    monkeypatch.setattr(
        consult_service,
        "_observe_budget_metric",
        lambda modality, stage, remaining: budget_calls.append((modality, stage, float(remaining))),
    )

    payload = _audio_payload()
    payload["transcript_hint"] = "dolor de garganta"
    response = client.post("/consult/audio", json=payload, headers=auth_headers)

    assert response.status_code == 200
    stages = {(m, s) for m, s, _ in budget_calls}
    assert ("audio", "stt") in stages
    assert ("audio", "rag") in stages
    assert ("audio", "llm") in stages
