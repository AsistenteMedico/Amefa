"""load_test.py — Prueba de carga Locust para Ameba backend.

Uso básico (headless):
    locust -f scripts/load_test.py \
      --headless -u 20 -r 5 -t 60s \
      --host http://localhost:8000 \
      --exit-code-on-error 1 \
      --csv reports/locust

Uso con UI:
    locust -f scripts/load_test.py --host http://localhost:8000

Variables de entorno:
    LOAD_TEST_TOKEN   JWT Bearer token para endpoints autenticados.
                      Si no se define, los endpoints protegidos se omiten.
"""
from __future__ import annotations

import io
import os

from locust import HttpUser, between, task

_TOKEN = os.getenv("LOAD_TEST_TOKEN", "")
_AUTH_HEADERS = {"Authorization": f"Bearer {_TOKEN}"} if _TOKEN else {}


def _small_jpeg() -> bytes:
    """Genera un JPEG mínimo en memoria sin escribir en disco."""
    from PIL import Image  # type: ignore[import-untyped]

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(200, 200, 200)).save(buf, format="JPEG")
    return buf.getvalue()


_SMALL_JPEG = _small_jpeg()


class AmebaHealthUser(HttpUser):
    """Simula usuarios que solo usan el endpoint de health (sin auth)."""

    weight = 3
    wait_time = between(0.05, 0.3)

    @task
    def health(self) -> None:
        self.client.get("/health")


class AmebaConsultUser(HttpUser):
    """Simula usuarios que realizan consultas de imagen (endpoint principal)."""

    weight = 1
    wait_time = between(0.2, 1.0)

    @task(4)
    def consult_image(self) -> None:
        if not _TOKEN:
            return
        self.client.post(
            "/consult/image",
            data={"query_type": "general"},
            files={"file": ("test.jpg", io.BytesIO(_SMALL_JPEG), "image/jpeg")},
            headers=_AUTH_HEADERS,
            name="/consult/image",
        )

    @task(1)
    def metrics(self) -> None:
        if not _TOKEN:
            return
        self.client.get("/metrics", headers=_AUTH_HEADERS)
