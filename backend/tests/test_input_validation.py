import base64
import io

import pytest
from fastapi import HTTPException
from PIL import Image

from backend.app.services.input_validation import (
    decode_validate_and_preprocess_image_base64,
    preprocess_image_for_ocr,
    validate_audio_duration_bytes,
    validate_audio_max_bytes,
)


def _make_png(width: int, height: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color=(120, 80, 60)).save(buf, format="PNG")
    return buf.getvalue()


def test_validate_audio_duration_bytes_returns_duration() -> None:
    raw = b"\x00\x00" * 8000  # 0.5s mono @16k
    duration = validate_audio_duration_bytes(raw, sample_rate=16000, channels=1)
    assert abs(duration - 0.5) < 1e-6


def test_validate_audio_duration_bytes_raises_over_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_INPUT_MAX_AUDIO_SECONDS", "1")
    raw = b"\x00\x00" * 32000  # 2.0s mono @16k
    with pytest.raises(HTTPException) as exc:
        validate_audio_duration_bytes(raw, sample_rate=16000, channels=1)
    assert exc.value.status_code == 422
    assert "duracion excede el maximo permitido" in str(exc.value.detail)


def test_validate_audio_max_bytes_raises_over_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_INPUT_MAX_AUDIO_BYTES", "10")
    with pytest.raises(HTTPException) as exc:
        validate_audio_max_bytes(b"\x00" * 20)
    assert exc.value.status_code == 422
    assert "tamano de audio excede el maximo permitido" in str(exc.value.detail)


def test_preprocess_image_for_ocr_resizes_large_input(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_INPUT_MAX_IMAGE_SIDE_PX", "128")
    monkeypatch.setenv("AI_INPUT_MAX_IMAGE_PIXELS", "16384")

    raw = _make_png(512, 128)
    out = preprocess_image_for_ocr(raw)

    with Image.open(io.BytesIO(out)) as image:
        width, height = image.size

    assert max(width, height) <= 128
    assert width * height <= 16384


def test_preprocess_image_for_ocr_grayscale(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_PREPROCESS_GRAYSCALE", "true")
    raw = _make_png(64, 64)
    out = preprocess_image_for_ocr(raw)

    with Image.open(io.BytesIO(out)) as image:
        assert image.mode == "L"


def test_preprocess_image_for_ocr_autocontrast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_PREPROCESS_AUTOCONTRAST", "true")
    raw = _make_png(64, 64)
    out = preprocess_image_for_ocr(raw)

    with Image.open(io.BytesIO(out)) as image:
        assert image.size == (64, 64)


def test_preprocess_image_for_ocr_threshold_binary(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_OCR_PREPROCESS_THRESHOLD_ENABLED", "true")
    monkeypatch.setenv("AI_OCR_PREPROCESS_THRESHOLD_VALUE", "128")
    raw = _make_png(64, 64)
    out = preprocess_image_for_ocr(raw)

    with Image.open(io.BytesIO(out)) as image:
        values = set(image.getdata())
    assert values.issubset({0, 255})


def test_decode_validate_and_preprocess_image_base64_returns_dimensions_and_processed() -> None:
    raw = _make_png(80, 40)
    image_b64 = base64.b64encode(raw).decode()

    decoded, width, height, processed = decode_validate_and_preprocess_image_base64(image_b64)

    assert decoded == raw
    assert width == 80
    assert height == 40
    assert isinstance(processed, bytes)
    assert len(processed) > 0
