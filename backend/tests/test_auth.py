import os

from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET", "TEST_SECRET")
os.environ.setdefault("JWT_PREVIOUS_SECRET", "TEST_PREVIOUS_SECRET")
os.environ.setdefault("OTEL_ENABLED", "false")

from backend.app.main import app


client = TestClient(app)


def _token() -> str:
    response = client.post("/auth/token", json={"subject": "device-123"})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_audio_requires_jwt() -> None:
    response = client.post(
        "/audio",
        json={
            "device_id": "device-123",
            "timestamp": 1,
            "sample_rate": 16000,
            "channels": 1,
            "audio_base64": "QUJDREVGR0hJSg==",
        },
    )
    assert response.status_code == 401


def test_audio_accepts_valid_jwt() -> None:
    token = _token()
    response = client.post(
        "/audio",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "device_id": "device-123",
            "timestamp": 1,
            "sample_rate": 16000,
            "channels": 1,
            "audio_base64": "QUJDREVGR0hJSg==",
        },
    )
    assert response.status_code == 200
