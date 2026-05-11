import logging
import os
from functools import lru_cache
from io import BytesIO

from PIL import Image

_log = logging.getLogger(__name__)
_NO_TEXT_CONFIDENCE = 0.10


def extract_text_from_image(raw: bytes, ocr_hint: str | None = None) -> tuple[str, float]:
    """Extract text using EasyOCR/Tesseract/PaddleOCR when enabled."""
    if ocr_hint:
        return ocr_hint.strip(), 0.86

    if not raw:
        return "", 0.10

    ai_enabled = os.getenv("AI_OCR_ENABLED", "false").lower() == "true"
    if ai_enabled:
        text, conf = _extract_with_configured_engine(raw)
        if text:
            return text, conf

    return "", 0.10


def preload_ocr_model() -> None:
    """Warm up OCR model in memory to reduce first-request latency."""
    if os.getenv("AI_OCR_ENABLED", "false").lower() != "true":
        return
    engine = os.getenv("AI_OCR_ENGINE", "easyocr").strip().lower()
    if engine == "tesseract":
        _get_tesseract_ready()
        return
    if engine == "paddle":
        _get_paddle_ocr()
        return
    _get_easyocr_reader()


def _extract_with_configured_engine(raw: bytes) -> tuple[str, float]:
    engine = os.getenv("AI_OCR_ENGINE", "easyocr").strip().lower()
    if engine == "tesseract":
        text, conf = _extract_with_tesseract(raw)
        if not text:
            _log.warning("OCR: engine configured='tesseract' sin texto extraido (conf=%.2f)", conf)
        return text, conf
    if engine == "paddle":
        text, conf = _extract_with_paddle(raw)
        if not text:
            _log.warning("OCR: engine configured='paddle' sin texto extraido (conf=%.2f)", conf)
        return text, conf

    # Default and recommended path.
    text, conf = _extract_with_easyocr(raw)
    if text:
        return text, conf

    _log.warning(
        "OCR: engine configured='easyocr' no extrajo texto (conf=%.2f). Iniciando fallback chain",
        conf,
    )

    # Fallback chain for resilience.
    text, conf = _extract_with_tesseract(raw)
    if text:
        _log.info("OCR: fallback exitoso con tesseract (conf=%.2f)", conf)
        return text, conf

    _log.warning("OCR: fallback tesseract sin texto (conf=%.2f). Probando paddle", conf)
    text, conf = _extract_with_paddle(raw)
    if text:
        _log.info("OCR: fallback exitoso con paddle (conf=%.2f)", conf)
        return text, conf

    _log.error(
        "OCR: todos los engines fallaron (easyocr->tesseract->paddle). Retornando fallback vacio"
    )
    return text, conf


def _extract_with_easyocr(raw: bytes) -> tuple[str, float]:
    try:
        import numpy as np
    except ImportError as exc:
        _log.error("OCR: EasyOCR requiere numpy: %s", exc)
        return "", 0.0

    reader = _get_easyocr_reader()
    if reader is None:
        _log.error("OCR: no se pudo inicializar EasyOCR")
        return "", 0.0

    try:
        np_image = _image_to_rgb_array(raw, np)

        result = reader.readtext(np_image, detail=1, paragraph=False)
        if not result:
            return "", _NO_TEXT_CONFIDENCE

        texts: list[str] = []
        scores: list[float] = []
        for item in result:
            if len(item) < 3:
                continue
            text = str(item[1]).strip()
            if not text:
                continue
            texts.append(text)
            scores.append(float(item[2]))

        return _finalize_ocr_output(texts, scores)
    except Exception as exc:
        _log.warning("OCR: error con EasyOCR: %s", exc, exc_info=True)
        return "", 0.0


def _extract_with_tesseract(raw: bytes) -> tuple[str, float]:
    try:
        import pytesseract
    except ImportError as exc:
        _log.error("OCR: Tesseract requiere pytesseract: %s", exc)
        return "", 0.0

    if not _get_tesseract_ready():
        _log.error("OCR: binario tesseract no disponible en PATH")
        return "", 0.0

    try:
        with Image.open(BytesIO(raw)) as image:
            rgb = image.convert("RGB")
            lang = os.getenv("AI_OCR_TESSERACT_LANG", "spa+eng")
            text = pytesseract.image_to_string(rgb, lang=lang).strip()
            if not text:
                return "", _NO_TEXT_CONFIDENCE

            # Compute a soft confidence from OCR TSV metadata.
            data = pytesseract.image_to_data(rgb, lang=lang, output_type=pytesseract.Output.DICT)
            conf_values = []
            for raw_conf in data.get("conf", []):
                try:
                    conf = float(raw_conf)
                except (TypeError, ValueError):
                    continue
                if conf >= 0:
                    conf_values.append(conf / 100.0)

            avg_score = sum(conf_values) / max(len(conf_values), 1) if conf_values else 0.65
            return text, _clamp_confidence(avg_score)
    except Exception as exc:
        _log.warning("OCR: error con Tesseract: %s", exc, exc_info=True)
        return "", 0.0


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
        np_image = _image_to_rgb_array(raw, np)

        result = ocr.ocr(np_image, cls=True)
        if not result:
            return "", _NO_TEXT_CONFIDENCE

        texts: list[str] = []
        scores: list[float] = []
        for line in result:
            for item in line or []:
                content, score = item[1]
                if content:
                    texts.append(content.strip())
                    scores.append(float(score))

        return _finalize_ocr_output(texts, scores)
    except Exception as exc:
        _log.warning("OCR: error durante extraccion de texto: %s", exc, exc_info=True)
        return "", 0.0


def _image_to_rgb_array(raw: bytes, np_module):
    with Image.open(BytesIO(raw)) as image:
        return np_module.array(image.convert("RGB"))


def _clamp_confidence(score: float) -> float:
    return max(0.2, min(float(score), 0.99))


def _finalize_ocr_output(texts: list[str], scores: list[float]) -> tuple[str, float]:
    merged = " ".join(t.strip() for t in texts if t and str(t).strip())
    if not merged:
        return "", _NO_TEXT_CONFIDENCE

    avg_score = sum(scores) / max(len(scores), 1) if scores else 0.65
    return merged, _clamp_confidence(avg_score)


@lru_cache(maxsize=1)
def _get_easyocr_reader():
    try:
        import easyocr

        languages = os.getenv("AI_OCR_EASYOCR_LANGS", "es,en")
        langs = [lang.strip() for lang in languages.split(",") if lang.strip()]
        if not langs:
            langs = ["es", "en"]

        gpu_enabled = os.getenv("AI_OCR_EASYOCR_GPU", "false").lower() == "true"
        return easyocr.Reader(langs, gpu=gpu_enabled, verbose=False)
    except Exception as exc:
        _log.error("OCR: no se pudo cargar EasyOCR: %s", exc, exc_info=True)
        return None


@lru_cache(maxsize=1)
def _get_tesseract_ready() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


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
