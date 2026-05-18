"""
test_api_contract.py — Verifica que los contratos de la API coinciden exactamente
con los modelos del cliente Android y el firmware ESP32.

Comprueba:
  1. POST /auth/token: acepta {subject} y rechaza campos extra.
  2. POST /consult/audio: campos y tipos exactos del response.
  3. POST /consult/image: campos y tipos exactos del response.
  4. GET /consult/{id}: coincide con ConsultResult del cliente Android.
  5. Base64 estricto: el backend rechaza base64 con saltos de línea.
"""

import base64
import io
import time

import pytest
from PIL import Image


@pytest.fixture(autouse=True)
def _api_contract_isolated_container(override_fresh_storage_container) -> None:
    override_fresh_storage_container()


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _audio_b64(raw: bytes) -> str:
    """Base64 sin saltos de línea (equivalente a Base64.NO_WRAP en Android)."""
    return base64.b64encode(raw).decode()


def _jpeg_b64(width: int = 32, height: int = 24) -> str:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(80, 110, 140)).save(buf, format="JPEG")
    return _audio_b64(buf.getvalue())


def _audio_payload(**overrides) -> dict:
    payload = {
        "device_id": "android-contract-test",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "symptoms",
        "audio_base64": _audio_b64(b"\x00\x01" * 8000),
    }
    payload.update(overrides)
    return payload


def _image_payload(**overrides) -> dict:
    payload = {
        "device_id": "android-contract-test",
        "timestamp": 1700000000,
        "language": "es",
        "query_type": "medication",
        "format": "jpeg",
        "image_base64": _jpeg_b64(),
        "question": "que medicamento es este",
    }
    payload.update(overrides)
    return payload


# ─── Auth contract ─────────────────────────────────────────────────────────────

def test_auth_accepts_subject_field(client) -> None:
    """Backend TokenRequest uses 'subject'; Android AuthRequest must send only that."""
    response = client.post("/auth/token", json={"subject": "android-device-001"})
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "token_type" in data
    assert "expires_in" in data
    assert "role" in data
    assert isinstance(data["access_token"], str)
    assert isinstance(data["expires_in"], int)
    assert isinstance(data["role"], str)
    assert data["token_type"] == "bearer"
    assert data["role"] == "user"


def test_auth_rejects_device_id_device_name(client) -> None:
    """Ensure backend rejects old Android payload with device_id+device_name."""
    response = client.post(
        "/auth/token",
        json={"device_id": "dev-001", "device_name": "Pixel 6"},
    )
    assert response.status_code == 422


def test_auth_rejects_extra_fields(client) -> None:
    """extra='forbid' must reject unknown fields."""
    response = client.post(
        "/auth/token",
        json={"subject": "device-001", "extra_field": "should_fail"},
    )
    assert response.status_code == 422


# ─── ConsultAudio contract ─────────────────────────────────────────────────────

_CONSULT_RESULT_REQUIRED_FIELDS = {
    "status", "consult_id", "device_id", "timestamp", "modality",
    "query_type", "transcript", "ocr_text", "response_text",
    "urgency_level", "recommended_action", "disclaimer", "citations",
    "structured_response", "ai_confidence",
}

_CONSULT_RESULT_FIELD_TYPES = {
    "status": str,
    "consult_id": str,
    "device_id": str,
    "timestamp": int,
    "modality": str,
    "query_type": str,
    "transcript": str,
    "ocr_text": str,
    "response_text": str,
    "urgency_level": str,
    "recommended_action": str,
    "disclaimer": str,
    "citations": list,
    "structured_response": dict,
    "ai_confidence": float,
}


def _assert_consult_result_contract(data: dict) -> None:
    missing = _CONSULT_RESULT_REQUIRED_FIELDS - set(data.keys())
    assert not missing, f"Missing fields in ConsultResult: {missing}"

    for field, expected_type in _CONSULT_RESULT_FIELD_TYPES.items():
        value = data[field]
        assert isinstance(value, expected_type), (
            f"Field '{field}': expected {expected_type.__name__}, got {type(value).__name__} = {value!r}"
        )

    assert data["status"] == "completed"
    assert data["urgency_level"] in {"low", "high", "emergency"}


def test_consult_audio_contract(client, auth_headers) -> None:
    response = client.post("/consult/audio", json=_audio_payload(), headers=auth_headers)
    assert response.status_code == 200
    _assert_consult_result_contract(response.json())


def test_consult_audio_timestamp_is_integer(client, auth_headers) -> None:
    """Android sends timestamp as Long (Unix seconds), not ISO string."""
    response = client.post("/consult/audio", json=_audio_payload(), headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json()["timestamp"], int)


def test_consult_audio_rejects_iso_timestamp(client, auth_headers) -> None:
    """If Android accidentally sends timestamp as ISO string, backend must reject it."""
    payload = _audio_payload(timestamp="2023-11-15T12:34:56Z")
    response = client.post("/consult/audio", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_consult_audio_rejects_future_timestamp(client, auth_headers) -> None:
    """Backend must reject Unix timestamps in the future (often ms/seconds mismatch)."""
    payload = _audio_payload(timestamp=int(time.time()) + 3600)
    response = client.post("/consult/audio", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "futuro" in response.json()["detail"].lower()


def test_consult_audio_rejects_invalid_query_type(client, auth_headers) -> None:
    """'audio' is not a valid query_type; allowed: symptoms|medication|general."""
    payload = _audio_payload(query_type="audio")
    response = client.post("/consult/audio", json=payload, headers=auth_headers)
    assert response.status_code == 422


# ─── ConsultImage contract ─────────────────────────────────────────────────────

def test_consult_image_contract(client, auth_headers) -> None:
    response = client.post("/consult/image", json=_image_payload(), headers=auth_headers)
    assert response.status_code == 200
    _assert_consult_result_contract(response.json())


def test_consult_image_uses_question_not_question_text(client, auth_headers) -> None:
    """Backend expects 'question', not 'question_text' (old Android field name)."""
    bad_payload = _image_payload()
    bad_payload.pop("question", None)
    bad_payload["question_text"] = "que es esto"  # wrong field name
    response = client.post("/consult/image", json=bad_payload, headers=auth_headers)
    assert response.status_code == 422


def test_consult_image_rejects_invalid_query_type(client, auth_headers) -> None:
    """'image' is not a valid query_type; allowed: skin|medication|document|general."""
    payload = _image_payload(query_type="image")
    response = client.post("/consult/image", json=payload, headers=auth_headers)
    assert response.status_code == 422


def test_consult_image_rejects_future_timestamp(client, auth_headers) -> None:
    """Backend must reject Unix timestamps in the future for image consultation too."""
    payload = _image_payload(timestamp=int(time.time()) + 3600)
    response = client.post("/consult/image", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "futuro" in response.json()["detail"].lower()


def test_consult_image_accepts_optional_question(client, auth_headers) -> None:
    """'question' is optional in ConsultImagePayload."""
    payload = _image_payload()
    payload.pop("question")
    response = client.post("/consult/image", json=payload, headers=auth_headers)
    assert response.status_code == 200


# ─── Base64 strict validation ─────────────────────────────────────────────────

def test_backend_rejects_base64_with_newlines(client, auth_headers) -> None:
    """Android Base64.DEFAULT inserts \\n every 76 chars (MIME encoding).
    The backend's validate=True rejects any character outside the base64 alphabet,
    which includes \\n. Using Base64.NO_WRAP on Android avoids this."""
    raw = b"\x00\x01" * 8000
    # encodebytes produces MIME-style base64 with \\n every 76 chars,
    # matching what Android's Base64.DEFAULT produces.
    b64_with_newlines = base64.encodebytes(raw).decode()
    assert "\n" in b64_with_newlines

    payload = _audio_payload(audio_base64=b64_with_newlines)
    response = client.post("/consult/audio", json=payload, headers=auth_headers)
    assert response.status_code == 422
    assert "Base64" in response.json()["detail"]


def test_backend_accepts_base64_no_wrap(client, auth_headers) -> None:
    """Android Base64.NO_WRAP produces clean base64 that the backend accepts."""
    raw = b"\x00\x01" * 8000
    b64_no_wrap = base64.b64encode(raw).decode()  # no newlines
    assert "\n" not in b64_no_wrap

    payload = _audio_payload(audio_base64=b64_no_wrap)
    response = client.post("/consult/audio", json=payload, headers=auth_headers)
    assert response.status_code == 200


# ─── GET /consult/{id} contract ───────────────────────────────────────────────

def test_consult_get_by_id_contract(client, auth_headers) -> None:
    """Fetched ConsultResult must have the same contract as the POST response."""
    created = client.post("/consult/audio", json=_audio_payload(), headers=auth_headers)
    assert created.status_code == 200
    consult_id = created.json()["consult_id"]

    fetched = client.get(f"/consult/{consult_id}", headers=auth_headers)
    assert fetched.status_code == 200
    _assert_consult_result_contract(fetched.json())
    assert fetched.json()["consult_id"] == consult_id
