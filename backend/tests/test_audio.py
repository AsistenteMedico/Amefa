import base64
import struct

import pytest
from fastapi.testclient import TestClient

# 0.5 s of silence — 16 kHz, mono, 16-bit PCM
_HALF_SECOND = b"\x00\x00" * 8000  # 8000 samples × 2 bytes = 16000 bytes

VALID_AUDIO = {
    "device_id": "device-001",
    "timestamp": 1000,
    "sample_rate": 16000,
    "channels": 1,
    "audio_base64": base64.b64encode(_HALF_SECOND).decode(),
}


def test_audio_rejected_without_jwt(client: TestClient) -> None:
    r = client.post("/audio", json=VALID_AUDIO)
    assert r.status_code == 401


def test_audio_invalid_sample_rate(client: TestClient, auth_headers: dict) -> None:
    bad = {**VALID_AUDIO, "sample_rate": 100}  # below 8000 minimum
    r = client.post("/audio", json=bad, headers=auth_headers)
    assert r.status_code == 422


def test_audio_extra_field_rejected(client: TestClient, auth_headers: dict) -> None:
    bad = {**VALID_AUDIO, "unexpected": "x"}
    r = client.post("/audio", json=bad, headers=auth_headers)
    assert r.status_code == 422


def test_audio_missing_required_field(client: TestClient, auth_headers: dict) -> None:
    bad = {k: v for k, v in VALID_AUDIO.items() if k != "audio_base64"}
    r = client.post("/audio", json=bad, headers=auth_headers)
    assert r.status_code == 422


def test_audio_processed_successfully(client: TestClient, auth_headers: dict) -> None:
    r = client.post("/audio", json=VALID_AUDIO, headers=auth_headers)
    assert r.status_code == 200

    body = r.json()
    assert body["status"] == "processed"
    assert body["device_id"] == VALID_AUDIO["device_id"]
    assert body["timestamp"] == VALID_AUDIO["timestamp"]
    assert "record_id" in body
    assert len(body["record_id"]) == 36  # UUID v4


def test_audio_duration_calculated(client: TestClient, auth_headers: dict) -> None:
    r = client.post("/audio", json=VALID_AUDIO, headers=auth_headers)
    body = r.json()
    # 16000 bytes / 2 bytes/sample / 16000 Hz = 0.5 s
    assert abs(body["duration_seconds"] - 0.5) < 0.001


def test_audio_ai_fields_present(client: TestClient, auth_headers: dict) -> None:
    r = client.post("/audio", json=VALID_AUDIO, headers=auth_headers)
    body = r.json()
    assert "ai_label" in body
    assert "ai_confidence" in body
    assert 0.0 <= body["ai_confidence"] <= 1.0


def test_audio_unique_record_ids(client: TestClient, auth_headers: dict) -> None:
    r1 = client.post("/audio", json=VALID_AUDIO, headers=auth_headers)
    r2 = client.post("/audio", json=VALID_AUDIO, headers=auth_headers)
    assert r1.json()["record_id"] != r2.json()["record_id"]


def test_audio_stereo_channels(client: TestClient, auth_headers: dict) -> None:
    stereo = b"\x00\x00" * 8000 * 2  # stereo → 2× bytes
    payload = {**VALID_AUDIO, "channels": 2, "audio_base64": base64.b64encode(stereo).decode()}
    r = client.post("/audio", json=payload, headers=auth_headers)
    assert r.status_code == 200
    # stereo 32000 bytes / 2 / 2 / 16000 = 0.5 s
    assert abs(r.json()["duration_seconds"] - 0.5) < 0.001


def test_audio_speech_classified(client: TestClient, auth_headers: dict) -> None:
    # High-energy samples → should be classified as "speech"
    samples = struct.pack("<" + "h" * 8000, *([10000] * 8000))
    payload = {**VALID_AUDIO, "audio_base64": base64.b64encode(samples).decode()}
    r = client.post("/audio", json=payload, headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["ai_label"] == "speech"


def test_audio_rejects_invalid_base64(client: TestClient, auth_headers: dict) -> None:
    bad = {**VALID_AUDIO, "audio_base64": "@@not-base64@@"}
    r = client.post("/audio", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "no es Base64 valido" in r.json()["detail"]


def test_audio_rejects_empty_decoded_payload(client: TestClient, auth_headers: dict) -> None:
    bad = {**VALID_AUDIO, "audio_base64": base64.b64encode(b"").decode()}
    r = client.post("/audio", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "audio decodificado esta vacio" in r.json()["detail"]


def test_audio_rejects_odd_pcm_length(client: TestClient, auth_headers: dict) -> None:
    odd_pcm = b"\x01\x02\x03"
    bad = {**VALID_AUDIO, "audio_base64": base64.b64encode(odd_pcm).decode()}
    r = client.post("/audio", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "longitud de bytes impar" in r.json()["detail"]


def test_audio_rejects_duration_over_limit(client: TestClient, auth_headers: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_INPUT_MAX_AUDIO_SECONDS", "1")
    too_long_pcm = b"\x00\x00" * 32000  # 2s at 16kHz mono PCM16
    bad = {**VALID_AUDIO, "audio_base64": base64.b64encode(too_long_pcm).decode()}
    r = client.post("/audio", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "duracion excede el maximo permitido" in r.json()["detail"]
