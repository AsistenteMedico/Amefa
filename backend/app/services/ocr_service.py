import logging
import os
from io import BytesIO
import threading

from PIL import Image

try:
    from backend.observability.metrics import inc_ai_ocr_fallback as _inc_ai_ocr_fallback
except Exception:  # pragma: no cover
    _inc_ai_ocr_fallback = None  # type: ignore[assignment]

_log = logging.getLogger(__name__)
_NO_TEXT_CONFIDENCE = 0.10
_OCR_FALLBACK_MODES = {"always", "on_error", "on_low_confidence", "never"}
_easyocr_lock = threading.Lock()
_paddle_lock = threading.Lock()
_ocr_inflight_lock = threading.Lock()
_easyocr_reader = None
_paddle_ocr = None
_ocr_inflight = 0


def extract_text_from_image(raw: bytes, ocr_hint: str | None = None) -> tuple[str, float]:
    """Extract text using EasyOCR/Tesseract/PaddleOCR when enabled."""
    if ocr_hint:
        return ocr_hint.strip(), 0.86

    if not raw:
        return "", 0.10

    ai_enabled = os.getenv("AI_OCR_ENABLED", "false").lower() == "true"
    if ai_enabled:
        _inc_ocr_inflight()
        try:
            text, conf = _extract_with_configured_engine(raw)
            if text:
                return text, conf
        finally:
            _dec_ocr_inflight()

    return "", 0.10


def preload_ocr_model() -> None:
    """Warm up OCR model in memory to reduce first-request latency."""
    if os.getenv("AI_OCR_ENABLED", "false").lower() != "true":
        return
    engine = os.getenv("AI_OCR_ENGINE", "tesseract").strip().lower()
    if not _check_ocr_engine_available(engine):
        return
    if engine == "tesseract":
        _get_tesseract_ready()
        return
    if engine == "paddle":
        _get_paddle_ocr()
        return
    _get_easyocr_reader()


def _check_ocr_engine_available(engine: str) -> bool:
    """Verify the configured OCR engine's Python package is importable.

    Logs a clear warning with the install command when the package is missing,
    so the operator knows how to enable the requested engine. Returns True when
    the engine is usable, False otherwise (caller should skip preload).
    """
    if engine == "tesseract":
        try:
            import pytesseract  # noqa: F401
            return True
        except ImportError:
            _log.warning(
                "OCR: AI_OCR_ENGINE=tesseract pero el paquete 'pytesseract' no esta instalado. "
                "Instalalo con: pip install -r backend/requirements.txt"
            )
            return False
    if engine == "easyocr":
        try:
            import easyocr  # noqa: F401
            return True
        except ImportError:
            _log.warning(
                "OCR: AI_OCR_ENGINE=easyocr pero el paquete 'easyocr' no esta instalado. "
                "Instala dependencias opcionales con: pip install -r backend/requirements-optional.txt. "
                "El backend continuara, pero las peticiones OCR devolveran texto vacio hasta que se instale."
            )
            return False
    if engine == "paddle":
        try:
            from paddleocr import PaddleOCR  # noqa: F401
            return True
        except ImportError:
            _log.warning(
                "OCR: AI_OCR_ENGINE=paddle pero el paquete 'paddleocr' no esta instalado. "
                "Instala dependencias opcionales con: pip install -r backend/requirements-optional.txt. "
                "El backend continuara, pero las peticiones OCR devolveran texto vacio hasta que se instale."
            )
            return False
    _log.warning("OCR: motor desconocido '%s'. Valores validos: tesseract, easyocr, paddle.", engine)
    return False


def reset_ocr_runtime() -> None:
    """Reset OCR runtime caches/state for deterministic tests and clean shutdowns."""
    global _easyocr_reader, _paddle_ocr, _ocr_inflight
    with _easyocr_lock:
        _easyocr_reader = None
    with _paddle_lock:
        _paddle_ocr = None
    with _ocr_inflight_lock:
        _ocr_inflight = 0


def _ocr_fallback_mode() -> str:
    mode = os.getenv("AI_OCR_FALLBACK_MODE", "on_low_confidence").strip().lower()
    if mode not in _OCR_FALLBACK_MODES:
        return "on_low_confidence"
    return mode


def _ocr_min_confidence_for_accept() -> float:
    try:
        value = float(os.getenv("AI_OCR_MIN_CONFIDENCE_FOR_ACCEPT", "0.45"))
    except (ValueError, TypeError):
        value = 0.45
    return max(0.0, min(value, 0.99))


def _ocr_max_engines_per_request() -> int:
    try:
        value = int(os.getenv("AI_OCR_MAX_ENGINES_PER_REQUEST", "2"))
    except (ValueError, TypeError):
        value = 2
    return max(1, min(value, 3))


def _ocr_fallback_max_inflight() -> int:
    try:
        value = int(os.getenv("AI_OCR_FALLBACK_MAX_INFLIGHT", "4"))
    except (ValueError, TypeError):
        value = 4
    return max(1, min(value, 64))


def _inc_ocr_inflight() -> None:
    global _ocr_inflight
    with _ocr_inflight_lock:
        _ocr_inflight += 1


def _dec_ocr_inflight() -> None:
    global _ocr_inflight
    with _ocr_inflight_lock:
        _ocr_inflight = max(0, _ocr_inflight - 1)


def _get_ocr_inflight() -> int:
    with _ocr_inflight_lock:
        return _ocr_inflight


def _ocr_should_trigger_fallback(*, text: str, confidence: float, mode: str) -> bool:
    if mode == "never":
        return False
    if mode == "always":
        return not bool(text)
    if mode == "on_error":
        return not bool(text) and confidence <= 0.0
    if mode == "on_low_confidence":
        if not text:
            return True
        return confidence < _ocr_min_confidence_for_accept()
    return False


def _inc_ocr_fallback_metric(from_engine: str, to_engine: str, outcome: str) -> None:
    if _inc_ai_ocr_fallback is None:
        return
    _inc_ai_ocr_fallback(from_engine, to_engine, outcome)


def _extract_with_configured_engine(raw: bytes) -> tuple[str, float]:
    """Run the configured OCR engine and, when needed, its fallback chain."""
    engine = os.getenv("AI_OCR_ENGINE", "tesseract").strip().lower()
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

    # easyocr path: primary + fallback chain (tesseract, paddle).
    primary_text, primary_conf = _extract_with_easyocr(raw)
    mode = _ocr_fallback_mode()

    if mode == "on_low_confidence" and primary_text and primary_conf >= _ocr_min_confidence_for_accept():
        return primary_text, primary_conf
    if mode in {"always", "on_error", "never"} and primary_text:
        return primary_text, primary_conf

    if not _ocr_should_trigger_fallback(text=primary_text, confidence=primary_conf, mode=mode):
        return primary_text, primary_conf

    if _get_ocr_inflight() > _ocr_fallback_max_inflight():
        _inc_ocr_fallback_metric("easyocr", "none", "skipped_overload")
        _log.warning(
            "OCR: fallback omitido por carga inflight=%s max=%s",
            _get_ocr_inflight(),
            _ocr_fallback_max_inflight(),
        )
        return primary_text, primary_conf

    budget = _ocr_max_engines_per_request()
    fallback_engines = [("tesseract", _extract_with_tesseract), ("paddle", _extract_with_paddle)]
    attempts_allowed = max(0, budget - 1)

    _log.warning(
        "OCR: easyocr resultado insuficiente (text=%s conf=%.2f mode=%s). Iniciando fallback chain con max_engines=%s",
        bool(primary_text),
        primary_conf,
        mode,
        budget,
    )

    last_text, last_conf = primary_text, primary_conf
    for name, extractor in fallback_engines[:attempts_allowed]:
        _inc_ocr_fallback_metric("easyocr", name, "attempt")
        text, conf = extractor(raw)
        last_text, last_conf = text, conf
        if text:
            _inc_ocr_fallback_metric("easyocr", name, "success")
            _log.info("OCR: fallback exitoso con %s (conf=%.2f)", name, conf)
            return text, conf
        _inc_ocr_fallback_metric("easyocr", name, "miss")
        _log.warning("OCR: fallback %s sin texto (conf=%.2f)", name, conf)

    if attempts_allowed == 0:
        _inc_ocr_fallback_metric("easyocr", "none", "skipped")
        _log.info("OCR: fallback omitido por presupuesto de engines (max=%s)", budget)

    _log.error("OCR: sin texto tras fallback configurado. Retornando mejor resultado disponible")
    return last_text, last_conf


def _extract_with_easyocr(raw: bytes) -> tuple[str, float]:
    """Extract OCR text with EasyOCR and normalize its output to text/confidence."""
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
            # Single pass using TSV to avoid duplicate OCR compute (string + data).
            data = pytesseract.image_to_data(rgb, lang=lang, output_type=pytesseract.Output.DICT)
            words: list[str] = []
            conf_values = []
            raw_text_items = data.get("text", [])
            raw_conf_items = data.get("conf", [])
            for idx, raw_conf in enumerate(raw_conf_items):
                try:
                    conf = float(raw_conf)
                except (TypeError, ValueError):
                    continue
                if conf >= 0:
                    token = ""
                    if idx < len(raw_text_items):
                        token = str(raw_text_items[idx]).strip()
                    if token:
                        words.append(token)
                    conf_values.append(conf / 100.0)

            text = " ".join(words).strip()
            if not text:
                return "", _NO_TEXT_CONFIDENCE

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


def _get_easyocr_reader():
    global _easyocr_reader
    if _easyocr_reader is not None:
        return _easyocr_reader

    try:
        import easyocr

        languages = os.getenv("AI_OCR_EASYOCR_LANGS", "es,en")
        langs = [lang.strip() for lang in languages.split(",") if lang.strip()]
        if not langs:
            langs = ["es", "en"]

        gpu_enabled = os.getenv("AI_OCR_EASYOCR_GPU", "false").lower() == "true"
        with _easyocr_lock:
            if _easyocr_reader is None:
                _easyocr_reader = easyocr.Reader(langs, gpu=gpu_enabled, verbose=False)
        return _easyocr_reader
    except Exception as exc:
        _log.error("OCR: no se pudo cargar EasyOCR: %s", exc, exc_info=True)
        return None


def _get_tesseract_ready() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _get_paddle_ocr():
    global _paddle_ocr
    if _paddle_ocr is not None:
        return _paddle_ocr

    try:
        from paddleocr import PaddleOCR

        with _paddle_lock:
            if _paddle_ocr is None:
                _paddle_ocr = PaddleOCR(
                    use_angle_cls=True,
                    lang=os.getenv("AI_OCR_LANGUAGE", "es"),
                    show_log=False,
                )
        return _paddle_ocr
    except Exception as exc:
        _log.error("OCR: no se pudo cargar PaddleOCR: %s", exc, exc_info=True)
        return None
