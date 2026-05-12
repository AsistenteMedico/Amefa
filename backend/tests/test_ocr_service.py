import pytest

from backend.app.services import ocr_service


def test_ocr_policy_never_skips_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_ENGINE", "easyocr")
    monkeypatch.setenv("AI_OCR_FALLBACK_MODE", "never")

    monkeypatch.setattr(ocr_service, "_extract_with_easyocr", lambda _raw: ("", 0.0))

    called = {"tesseract": 0, "paddle": 0}

    def _tesseract(_raw):
        called["tesseract"] += 1
        return "T", 0.9

    def _paddle(_raw):
        called["paddle"] += 1
        return "P", 0.9

    monkeypatch.setattr(ocr_service, "_extract_with_tesseract", _tesseract)
    monkeypatch.setattr(ocr_service, "_extract_with_paddle", _paddle)

    text, conf = ocr_service._extract_with_configured_engine(b"raw")
    assert text == ""
    assert conf == 0.0
    assert called["tesseract"] == 0
    assert called["paddle"] == 0


def test_ocr_policy_on_low_confidence_fallbacks(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_ENGINE", "easyocr")
    monkeypatch.setenv("AI_OCR_FALLBACK_MODE", "on_low_confidence")
    monkeypatch.setenv("AI_OCR_MIN_CONFIDENCE_FOR_ACCEPT", "0.45")

    monkeypatch.setattr(ocr_service, "_extract_with_easyocr", lambda _raw: ("texto borroso", 0.20))
    monkeypatch.setattr(ocr_service, "_extract_with_tesseract", lambda _raw: ("texto mejor", 0.72))

    called = {"paddle": 0}

    def _paddle(_raw):
        called["paddle"] += 1
        return "", 0.0

    monkeypatch.setattr(ocr_service, "_extract_with_paddle", _paddle)

    text, conf = ocr_service._extract_with_configured_engine(b"raw")
    assert text == "texto mejor"
    assert conf == 0.72
    assert called["paddle"] == 0


def test_ocr_policy_on_error_fallbacks_only_on_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_ENGINE", "easyocr")
    monkeypatch.setenv("AI_OCR_FALLBACK_MODE", "on_error")

    monkeypatch.setattr(ocr_service, "_extract_with_easyocr", lambda _raw: ("", 0.10))

    called = {"tesseract": 0}

    def _tesseract(_raw):
        called["tesseract"] += 1
        return "fallback", 0.60

    monkeypatch.setattr(ocr_service, "_extract_with_tesseract", _tesseract)
    monkeypatch.setattr(ocr_service, "_extract_with_paddle", lambda _raw: ("", 0.0))

    text, conf = ocr_service._extract_with_configured_engine(b"raw")
    assert text == ""
    assert conf == 0.10
    assert called["tesseract"] == 0

    monkeypatch.setattr(ocr_service, "_extract_with_easyocr", lambda _raw: ("", 0.0))
    text2, conf2 = ocr_service._extract_with_configured_engine(b"raw")
    assert text2 == "fallback"
    assert conf2 == 0.60
    assert called["tesseract"] == 1


def test_ocr_policy_respects_engine_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_ENGINE", "easyocr")
    monkeypatch.setenv("AI_OCR_FALLBACK_MODE", "on_low_confidence")
    monkeypatch.setenv("AI_OCR_MIN_CONFIDENCE_FOR_ACCEPT", "0.45")
    monkeypatch.setenv("AI_OCR_MAX_ENGINES_PER_REQUEST", "2")

    monkeypatch.setattr(ocr_service, "_extract_with_easyocr", lambda _raw: ("", 0.0))

    called = {"tesseract": 0, "paddle": 0}

    def _tesseract(_raw):
        called["tesseract"] += 1
        return "", 0.0

    def _paddle(_raw):
        called["paddle"] += 1
        return "texto paddle", 0.80

    monkeypatch.setattr(ocr_service, "_extract_with_tesseract", _tesseract)
    monkeypatch.setattr(ocr_service, "_extract_with_paddle", _paddle)

    text, conf = ocr_service._extract_with_configured_engine(b"raw")
    assert text == ""
    assert conf == 0.0
    assert called["tesseract"] == 1
    assert called["paddle"] == 0


def test_ocr_configured_engine_tesseract_does_not_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_ENGINE", "tesseract")

    monkeypatch.setattr(ocr_service, "_extract_with_tesseract", lambda _raw: ("ok", 0.61))

    called = {"easy": 0, "paddle": 0}

    def _easy(_raw):
        called["easy"] += 1
        return "", 0.0

    def _paddle(_raw):
        called["paddle"] += 1
        return "", 0.0

    monkeypatch.setattr(ocr_service, "_extract_with_easyocr", _easy)
    monkeypatch.setattr(ocr_service, "_extract_with_paddle", _paddle)

    text, conf = ocr_service._extract_with_configured_engine(b"raw")
    assert text == "ok"
    assert conf == 0.61
    assert called["easy"] == 0
    assert called["paddle"] == 0


def test_ocr_fallback_emits_metrics(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_ENGINE", "easyocr")
    monkeypatch.setenv("AI_OCR_FALLBACK_MODE", "on_low_confidence")
    monkeypatch.setenv("AI_OCR_MIN_CONFIDENCE_FOR_ACCEPT", "0.45")
    monkeypatch.setenv("AI_OCR_MAX_ENGINES_PER_REQUEST", "2")

    monkeypatch.setattr(ocr_service, "_extract_with_easyocr", lambda _raw: ("", 0.0))
    monkeypatch.setattr(ocr_service, "_extract_with_tesseract", lambda _raw: ("texto", 0.8))
    monkeypatch.setattr(ocr_service, "_extract_with_paddle", lambda _raw: ("", 0.0))

    metric_calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        ocr_service,
        "_inc_ocr_fallback_metric",
        lambda from_engine, to_engine, outcome: metric_calls.append((from_engine, to_engine, outcome)),
    )

    text, conf = ocr_service._extract_with_configured_engine(b"raw")
    assert text == "texto"
    assert conf == 0.8
    assert ("easyocr", "tesseract", "attempt") in metric_calls
    assert ("easyocr", "tesseract", "success") in metric_calls


def test_ocr_fallback_skips_when_overloaded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_ENGINE", "easyocr")
    monkeypatch.setenv("AI_OCR_FALLBACK_MODE", "on_low_confidence")
    monkeypatch.setenv("AI_OCR_MIN_CONFIDENCE_FOR_ACCEPT", "0.45")
    monkeypatch.setenv("AI_OCR_FALLBACK_MAX_INFLIGHT", "1")

    monkeypatch.setattr(ocr_service, "_extract_with_easyocr", lambda _raw: ("", 0.0))
    monkeypatch.setattr(ocr_service, "_get_ocr_inflight", lambda: 3)

    called = {"tesseract": 0, "paddle": 0}

    def _tesseract(_raw):
        called["tesseract"] += 1
        return "texto", 0.7

    def _paddle(_raw):
        called["paddle"] += 1
        return "", 0.0

    monkeypatch.setattr(ocr_service, "_extract_with_tesseract", _tesseract)
    monkeypatch.setattr(ocr_service, "_extract_with_paddle", _paddle)

    metric_calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        ocr_service,
        "_inc_ocr_fallback_metric",
        lambda from_engine, to_engine, outcome: metric_calls.append((from_engine, to_engine, outcome)),
    )

    text, conf = ocr_service._extract_with_configured_engine(b"raw")
    assert text == ""
    assert conf == 0.0
    assert called["tesseract"] == 0
    assert called["paddle"] == 0
    assert ("easyocr", "none", "skipped_overload") in metric_calls
