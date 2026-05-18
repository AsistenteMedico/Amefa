import base64

from backend.app.utils.storage import InMemoryJsonStorage


class _FakeLlmRuntime:
    def generate_structured_clinical_response(self, **_kwargs):
        return {
            "patient_friendly_answer": "LLM-OVERRIDE-OK",
            "clinical_summary": "override",
            "red_flags": [],
            "next_steps": ["seguir"],
            "confidence": "0.99",
        }


def _audio_payload() -> dict:
    raw_audio = (b"\x00\x01" * 12000)
    return {
        "device_id": "device-override",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "symptoms",
        "audio_base64": base64.b64encode(raw_audio).decode(),
        "transcript_hint": "fiebre y cansancio",
    }


def test_consult_uses_container_llm_runtime_override(
    client,
    auth_headers,
    override_app_container,
    make_test_container,
) -> None:
    container = make_test_container(storage=InMemoryJsonStorage(), llm_runtime=_FakeLlmRuntime())
    override_app_container(container)

    response = client.post("/consult/audio", json=_audio_payload(), headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["response_text"] == "LLM-OVERRIDE-OK"
    assert body["structured_response"]["patient_friendly_answer"] == "LLM-OVERRIDE-OK"
