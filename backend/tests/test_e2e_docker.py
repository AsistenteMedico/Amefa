from __future__ import annotations

import base64
import io
import os
import time

import httpx
import pytest
from PIL import Image


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_E2E_DOCKER", "false").strip().lower() != "true",
    reason="requires live docker e2e stack",
)

PUBLIC_BASE_URL = os.getenv("E2E_PUBLIC_URL", "https://127.0.0.1:18443").rstrip("/")
BACKEND_BASE_URL = os.getenv("E2E_BACKEND_URL", "http://127.0.0.1:18000").rstrip("/")
VERIFY_SSL = os.getenv("E2E_VERIFY_SSL", "false").strip().lower() == "true"


def _client(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, follow_redirects=True, verify=VERIFY_SSL, timeout=20.0)


def _issue_token(client: httpx.Client, subject: str) -> tuple[str, dict[str, object]]:
    response = client.post("/auth/token", json={"subject": subject})
    response.raise_for_status()
    body = response.json()
    return str(body["access_token"]), body


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _audio_payload() -> dict[str, object]:
    return {
        "device_id": "e2e-audio-device",
        "timestamp": int(time.time()),
        "language": "es",
        "query_type": "symptoms",
        "audio_base64": base64.b64encode(b"\x00\x01" * 12000).decode(),
        "transcript_hint": "tengo fiebre alta y tos seca",
    }


def _image_payload() -> dict[str, object]:
    buf = io.BytesIO()
    Image.new("RGB", (48, 32), color=(80, 110, 140)).save(buf, format="JPEG")
    return {
        "device_id": "e2e-image-device",
        "timestamp": int(time.time()),
        "language": "es",
        "query_type": "medication",
        "format": "jpeg",
        "image_base64": base64.b64encode(buf.getvalue()).decode(),
        "question": "que medicamento es este",
        "ocr_hint": "Paracetamol 500 mg",
    }


def test_public_health_and_auth() -> None:
    with _client(PUBLIC_BASE_URL) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        token, body = _issue_token(client, "e2e-user")
        assert token
        assert body["role"] == "user"
        assert body["token_type"] == "bearer"


def test_public_audio_consult_and_lookup() -> None:
    with _client(PUBLIC_BASE_URL) as client:
        payload = _audio_payload()
        token, _ = _issue_token(client, str(payload["device_id"]))

        created = client.post("/consult/audio", json=payload, headers=_auth_headers(token))
        assert created.status_code == 200, created.text
        body = created.json()
        assert body["status"] == "completed"
        assert body["modality"] == "audio"
        assert body["consult_id"]

        fetched = client.get(f"/consult/{body['consult_id']}", headers=_auth_headers(token))
        assert fetched.status_code == 200, fetched.text
        assert fetched.json()["consult_id"] == body["consult_id"]


def test_public_image_consult_and_admin_metrics() -> None:
    with _client(PUBLIC_BASE_URL) as client:
        admin_token, admin_body = _issue_token(client, "e2e-admin")
        assert admin_body["role"] == "admin"

        metrics = client.get("/metrics", headers=_auth_headers(admin_token))
        assert metrics.status_code == 200
        assert "http_requests_total" in metrics.text

        created = client.post("/consult/image", json=_image_payload(), headers=_auth_headers(admin_token))
        assert created.status_code == 200, created.text
        body = created.json()
        assert body["status"] == "completed"
        assert body["modality"] == "image"
        assert body["consult_id"]
        assert isinstance(body["citations"], list)