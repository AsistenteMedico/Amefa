"""load_test.py — Prueba de carga Locust para la superficie actual de consult.

Uso básico (headless):
    locust -f scripts/load_test.py \
      --headless -u 6 -r 2 -t 20s \
      --host http://127.0.0.1:18000 \
      --exit-code-on-error 1 \
      --csv releases/validation/e2e/locust

Variables de entorno:
    LOAD_TEST_TOKEN             JWT Bearer token para endpoints autenticados.
    LOAD_TEST_INCLUDE_METRICS   Si es true, añade tráfico a /metrics.
    LOAD_TEST_DEVICE_ID         Prefijo de device_id para las consultas.
"""
from __future__ import annotations

import base64
import io
import os
import time

from locust import HttpUser, between, task

_TOKEN = os.getenv("LOAD_TEST_TOKEN", "")
_INCLUDE_METRICS = os.getenv("LOAD_TEST_INCLUDE_METRICS", "false").strip().lower() == "true"
_DEVICE_ID = os.getenv("LOAD_TEST_DEVICE_ID", "loadtest-device")
_AUTH_HEADERS = {"Authorization": f"Bearer {_TOKEN}"} if _TOKEN else {}


def _audio_b64() -> str:
    return base64.b64encode(b"\x00\x01" * 8000).decode()


def _small_jpeg_b64() -> str:
    """Genera un JPEG mínimo en memoria y lo devuelve en base64 sin saltos."""
    from PIL import Image  # type: ignore[import-untyped]

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(200, 200, 200)).save(buf, format="JPEG")
    return base64.b64encode(buf.getvalue()).decode()


def _now_timestamp() -> int:
    return int(time.time())


_SMALL_AUDIO_B64 = _audio_b64()
_SMALL_JPEG_B64 = _small_jpeg_b64()


class AmebaHealthUser(HttpUser):
    """Simula usuarios que solo usan el endpoint de health (sin auth)."""

    weight = 3
    wait_time = between(0.05, 0.3)

    @task
    def health(self) -> None:
        self.client.get("/health")


class AmebaConsultUser(HttpUser):
    """Simula usuarios que ejercitan el pipeline completo de consultas."""

    weight = 1
    wait_time = between(0.2, 1.0)

    def _fetch_consult(self, consult_id: str) -> None:
        self.client.get(
            f"/consult/{consult_id}",
            headers=_AUTH_HEADERS,
            name="/consult/{consult_id}",
        )

    @task(2)
    def consult_audio(self) -> None:
        if not _TOKEN:
            return

        payload = {
            "device_id": f"{_DEVICE_ID}-audio",
            "timestamp": _now_timestamp(),
            "language": "es",
            "query_type": "symptoms",
            "audio_base64": _SMALL_AUDIO_B64,
            "transcript_hint": "tengo fiebre y dolor de garganta",
        }

        with self.client.post(
            "/consult/audio",
            json=payload,
            headers=_AUTH_HEADERS,
            name="/consult/audio",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"unexpected status={response.status_code}")
                return
            consult_id = response.json().get("consult_id")
            if not consult_id:
                response.failure("consult_id missing")
                return
            response.success()

        self._fetch_consult(consult_id)

    @task(2)
    def consult_image(self) -> None:
        if not _TOKEN:
            return

        payload = {
            "device_id": f"{_DEVICE_ID}-image",
            "timestamp": _now_timestamp(),
            "language": "es",
            "query_type": "medication",
            "format": "jpeg",
            "image_base64": _SMALL_JPEG_B64,
            "question": "que medicamento es este",
            "ocr_hint": "Paracetamol 500 mg",
        }

        with self.client.post(
            "/consult/image",
            json=payload,
            headers=_AUTH_HEADERS,
            name="/consult/image",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"unexpected status={response.status_code}")
                return
            consult_id = response.json().get("consult_id")
            if not consult_id:
                response.failure("consult_id missing")
                return
            response.success()

        self._fetch_consult(consult_id)

    @task(1)
    def metrics(self) -> None:
        if not _TOKEN or not _INCLUDE_METRICS:
            return
        self.client.get("/metrics", headers=_AUTH_HEADERS)
