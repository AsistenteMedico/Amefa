from __future__ import annotations

from backend.app.models.schemas import ConsultAudioPayload
from backend.app.services import consult_service


class _FakeStorage:
    def __init__(self) -> None:
        self.saved: dict[str, dict[str, object]] = {}

    def store_record(self, kind: str, record_id: str, record: dict[str, object]) -> None:
        self.saved[f"{kind}:{record_id}"] = dict(record)

    def get_record(self, kind: str, record_id: str) -> dict[str, object] | None:
        return self.saved.get(f"{kind}:{record_id}")

    def clear_storage(self, kind: str | None = None) -> None:
        self.saved.clear()

    def shutdown(self) -> None:
        return


def test_process_consult_audio_uses_injected_storage(monkeypatch) -> None:
    payload = ConsultAudioPayload(
        device_id="device-1",
        timestamp=1700000000,
        language="es",
        query_type="symptoms",
        audio_base64="AAABAAIA",
        transcript_hint="fiebre y dolor de garganta",
    )

    monkeypatch.setattr(consult_service, "decode_audio_pcm_base64", lambda _x: b"\x00\x01" * 800)
    monkeypatch.setattr(consult_service, "validate_audio_max_bytes", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(consult_service, "validate_timestamp", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(consult_service, "transcribe_audio", lambda *_args, **_kwargs: ("fiebre y tos", 0.8))
    monkeypatch.setattr(consult_service, "assess_urgency", lambda *_args, **_kwargs: ("low", "hidratarse"))
    monkeypatch.setattr(consult_service, "retrieve_context", lambda *_args, **_kwargs: {"chunks": [], "citations": []})
    monkeypatch.setattr(consult_service, "summarize_context", lambda *_args, **_kwargs: "resumen")
    monkeypatch.setattr(
        consult_service,
        "generate_structured_clinical_response",
        lambda **_kwargs: {
            "patient_friendly_answer": "ok",
            "clinical_summary": "resumen",
            "red_flags": [],
            "next_steps": ["hidratarse"],
            "confidence": "0.7",
        },
    )

    fake = _FakeStorage()
    result = consult_service.process_consult_audio(payload, storage_backend=fake)

    assert result.status == "completed"
    assert fake.get_record("consult", result.consult_id) is not None
