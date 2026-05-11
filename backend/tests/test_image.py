import base64
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image


def _make_jpeg(width: int = 32, height: int = 24) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(120, 80, 60)).save(buf, format="JPEG")
    return buf.getvalue()


def _make_png(width: int = 64, height: int = 48) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(30, 90, 150)).save(buf, format="PNG")
    return buf.getvalue()


_JPEG_BYTES = _make_jpeg()
_PNG_BYTES = _make_png()

VALID_IMAGE_JPEG = {
    "device_id": "device-001",
    "timestamp": 2000,
    "format": "jpeg",
    "image_base64": base64.b64encode(_JPEG_BYTES).decode(),
}

VALID_IMAGE_PNG = {
    "device_id": "device-001",
    "timestamp": 2001,
    "format": "png",
    "image_base64": base64.b64encode(_PNG_BYTES).decode(),
}


def test_image_rejected_without_jwt(client: TestClient) -> None:
    r = client.post("/image", json=VALID_IMAGE_JPEG)
    assert r.status_code == 401


def test_image_invalid_format(client: TestClient, auth_headers: dict) -> None:
    bad = {**VALID_IMAGE_JPEG, "format": "bmp"}
    r = client.post("/image", json=bad, headers=auth_headers)
    assert r.status_code == 422


def test_image_extra_field_rejected(client: TestClient, auth_headers: dict) -> None:
    bad = {**VALID_IMAGE_JPEG, "unexpected": "x"}
    r = client.post("/image", json=bad, headers=auth_headers)
    assert r.status_code == 422


def test_image_missing_required_field(client: TestClient, auth_headers: dict) -> None:
    bad = {k: v for k, v in VALID_IMAGE_JPEG.items() if k != "image_base64"}
    r = client.post("/image", json=bad, headers=auth_headers)
    assert r.status_code == 422


def test_image_jpeg_processed_successfully(client: TestClient, auth_headers: dict) -> None:
    r = client.post("/image", json=VALID_IMAGE_JPEG, headers=auth_headers)
    assert r.status_code == 200

    body = r.json()
    assert body["status"] == "processed"
    assert body["device_id"] == VALID_IMAGE_JPEG["device_id"]
    assert body["timestamp"] == VALID_IMAGE_JPEG["timestamp"]
    assert "record_id" in body
    assert len(body["record_id"]) == 36


def test_image_jpeg_dimensions(client: TestClient, auth_headers: dict) -> None:
    r = client.post("/image", json=VALID_IMAGE_JPEG, headers=auth_headers)
    body = r.json()
    assert body["width"] == 32
    assert body["height"] == 24


def test_image_png_dimensions(client: TestClient, auth_headers: dict) -> None:
    r = client.post("/image", json=VALID_IMAGE_PNG, headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["width"] == 64
    assert body["height"] == 48


def test_image_size_bytes_accurate(client: TestClient, auth_headers: dict) -> None:
    r = client.post("/image", json=VALID_IMAGE_JPEG, headers=auth_headers)
    assert r.json()["size_bytes"] == len(_JPEG_BYTES)


def test_image_ai_fields_present(client: TestClient, auth_headers: dict) -> None:
    r = client.post("/image", json=VALID_IMAGE_JPEG, headers=auth_headers)
    body = r.json()
    assert "ai_label" in body
    assert "ai_confidence" in body
    assert 0.0 <= body["ai_confidence"] <= 1.0


def test_image_unique_record_ids(client: TestClient, auth_headers: dict) -> None:
    r1 = client.post("/image", json=VALID_IMAGE_JPEG, headers=auth_headers)
    r2 = client.post("/image", json=VALID_IMAGE_JPEG, headers=auth_headers)
    assert r1.json()["record_id"] != r2.json()["record_id"]


def test_image_rejects_invalid_base64(client: TestClient, auth_headers: dict) -> None:
    bad = {**VALID_IMAGE_JPEG, "image_base64": "@@not-base64@@"}
    r = client.post("/image", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "no es Base64 valido" in r.json()["detail"]


def test_image_rejects_empty_decoded_payload(client: TestClient, auth_headers: dict) -> None:
    bad = {**VALID_IMAGE_JPEG, "image_base64": base64.b64encode(b"").decode()}
    r = client.post("/image", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "imagen decodificada esta vacia" in r.json()["detail"]


def test_image_rejects_corrupted_truncated_payload(client: TestClient, auth_headers: dict) -> None:
    corrupted = _JPEG_BYTES[:20]
    bad = {**VALID_IMAGE_JPEG, "image_base64": base64.b64encode(corrupted).decode()}
    r = client.post("/image", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "imagen" in r.json()["detail"].lower()


def test_image_rejects_over_side_limit(client: TestClient, auth_headers: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_INPUT_MAX_IMAGE_SIDE_PX", "128")
    huge = _make_jpeg(width=256, height=64)
    bad = {**VALID_IMAGE_JPEG, "image_base64": base64.b64encode(huge).decode()}
    r = client.post("/image", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "resolucion excede el maximo permitido por lado" in r.json()["detail"]


def test_image_rejects_over_byte_limit(client: TestClient, auth_headers: dict, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_INPUT_MAX_IMAGE_BYTES", "200")
    bad = {**VALID_IMAGE_JPEG}
    r = client.post("/image", json=bad, headers=auth_headers)
    assert r.status_code == 422
    assert "imagen excede el tamano maximo permitido" in r.json()["detail"]
