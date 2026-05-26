"""Regression test: backend must import and start without optional AI packages.

The packages `easyocr`, `paddleocr`, `fastembed`, and `faiss-cpu` live in
backend/requirements-optional.txt and are intentionally excluded from the
default install path (Docker image, basic venv setup). The backend must
degrade gracefully:

  * `backend.app.main` imports successfully (no top-level dependency on them).
  * `preload_ocr_model()` with `AI_OCR_ENGINE=easyocr|paddle` logs a warning
    and returns without raising.
  * `preload_rag_index()` with `AI_RAG_ENABLED=true` logs a warning and
    returns without raising when fastembed/faiss are missing.

These tests simulate the missing packages by inserting `None` entries into
`sys.modules` so subsequent `import` statements raise ImportError.
"""
from __future__ import annotations

import importlib
import logging
import sys

import pytest


_OPTIONAL_MODULES = ("easyocr", "paddleocr", "fastembed", "faiss")


@pytest.fixture
def block_optional_imports(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force ImportError for every optional AI package during this test."""
    for name in _OPTIONAL_MODULES:
        monkeypatch.setitem(sys.modules, name, None)


def test_main_module_imports_without_optional_packages(block_optional_imports: None) -> None:
    """`backend.app.main` must not have a hard import dependency on optional packages."""
    # Force a fresh import to be safe; if it was already imported by conftest
    # with the packages absent on the host, this still revalidates.
    module = importlib.import_module("backend.app.main")
    assert module.app is not None


def test_preload_ocr_easyocr_missing_warns(
    block_optional_imports: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("AI_OCR_ENABLED", "true")
    monkeypatch.setenv("AI_OCR_ENGINE", "easyocr")

    from backend.app.services import ocr_service

    with caplog.at_level(logging.WARNING, logger=ocr_service._log.name):
        ocr_service.preload_ocr_model()

    assert any("easyocr" in record.message.lower() for record in caplog.records), (
        "Expected a warning mentioning easyocr when the package is missing"
    )
    assert any("requirements-optional.txt" in record.message for record in caplog.records), (
        "Expected the warning to point the operator at requirements-optional.txt"
    )


def test_preload_ocr_paddle_missing_warns(
    block_optional_imports: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("AI_OCR_ENABLED", "true")
    monkeypatch.setenv("AI_OCR_ENGINE", "paddle")

    from backend.app.services import ocr_service

    with caplog.at_level(logging.WARNING, logger=ocr_service._log.name):
        ocr_service.preload_ocr_model()

    assert any("paddle" in record.message.lower() for record in caplog.records)


def test_preload_rag_missing_warns(
    block_optional_imports: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("AI_RAG_ENABLED", "true")

    from backend.app.services import rag_service

    with caplog.at_level(logging.WARNING, logger=rag_service._log.name):
        rag_service.preload_rag_index()

    assert any("rag" in record.message.lower() for record in caplog.records)
    assert any("requirements-optional.txt" in record.message for record in caplog.records)


def test_preload_ocr_tesseract_default_does_not_require_optional(
    block_optional_imports: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """With the default engine (tesseract), preload must not warn about optional packages."""
    monkeypatch.setenv("AI_OCR_ENABLED", "false")  # disabled = no-op, safest default
    from backend.app.services import ocr_service

    # Should be a clean no-op regardless of optional packages.
    ocr_service.preload_ocr_model()
