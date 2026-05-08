import logging
import os
from functools import lru_cache
from io import BytesIO

from PIL import Image

_log = logging.getLogger(__name__)


def extract_text_from_image(raw: bytes, ocr_hint: str | None = None) -> tuple[str, float]:
    """Extract text using PaddleOCR when enabled, with deterministic fallback."""
    if ocr_hint:
        return ocr_hint.strip(), 0.86

    if not raw:
        return "", 0.10

    ai_enabled = os.getenv("AI_OCR_ENABLED", "false").lower() == "true"
    if ai_enabled:
        text, conf = _extract_with_paddle(raw)
        if text:
            return text, conf

    return "", 0.10


def preload_ocr_model() -> None:
    """Warm up OCR model in memory to reduce first-request latency."""
    if os.getenv("AI_OCR_ENABLED", "false").lower() != "true":
        return
    _get_paddle_ocr()


def _extract_with_paddle(raw: bytes) -> tuple[str, float]:
    try:
        import numpy as np
    except ImportError as exc:
        _log.error("OCR: AI_OCR_ENABLED=true pero numpy no disponible: %s", exc)
        return "", 0.0

    ocr = _get_paddle_ocr()
    if ocr is None:
        _log.error("OCR: AI_OCR_ENABLED=true pero PaddleOCR no se pudo inicializar")
        return "", 0.0

    try:
        with Image.open(BytesIO(raw)) as image:
            rgb = image.convert("RGB")
            np_image = np.array(rgb)

        result = ocr.ocr(np_image, cls=True)
        if not result:
            return "", 0.10

        texts: list[str] = []
        scores: list[float] = []
        for line in result:
            for item in line or []:
                content, score = item[1]
                if content:
                    texts.append(content.strip())
                    scores.append(float(score))

        if not texts:
            return "", 0.10

        merged = " ".join(t for t in texts if t)
        avg_score = sum(scores) / max(len(scores), 1)
        return merged, max(0.2, min(avg_score, 0.99))
    except Exception as exc:
        _log.warning("OCR: error durante extraccion de texto: %s", exc, exc_info=True)
        return "", 0.0


@lru_cache(maxsize=1)
def _get_paddle_ocr():
    try:
        from paddleocr import PaddleOCR

        return PaddleOCR(
            use_angle_cls=True,
            lang=os.getenv("AI_OCR_LANGUAGE", "es"),
            show_log=False,
        )
    except Exception as exc:
        _log.error("OCR: no se pudo cargar PaddleOCR: %s", exc, exc_info=True)
        return None
