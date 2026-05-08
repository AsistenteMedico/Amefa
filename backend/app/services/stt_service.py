import logging
import os
import struct
from functools import lru_cache

_log = logging.getLogger(__name__)


def transcribe_audio(raw: bytes, transcript_hint: str | None = None) -> tuple[str, float]:
    """Transcribe raw PCM audio with faster-whisper when enabled.

    Input audio is expected as 16-bit PCM little-endian from edge devices.
    Falls back to deterministic heuristic when AI is disabled/unavailable.
    """
    if transcript_hint:
        return transcript_hint.strip(), 0.88

    if not raw:
        return "No se detecta audio utilizable.", 0.20

    ai_enabled = os.getenv("AI_STT_ENABLED", "false").lower() == "true"
    if ai_enabled:
        transcript, confidence = _transcribe_with_whisper(raw)
        if transcript:
            return transcript, confidence

    return _energy_fallback(raw)


def preload_stt_model() -> None:
    """Warm up model in memory to reduce first-request latency."""
    if os.getenv("AI_STT_ENABLED", "false").lower() != "true":
        return
    _get_whisper_model()


def _transcribe_with_whisper(raw: bytes) -> tuple[str, float]:
    try:
        from faster_whisper import WhisperModel
        import numpy as np
    except ImportError as exc:
        _log.error("STT: AI_STT_ENABLED=true pero faltan dependencias (faster-whisper/numpy): %s", exc)
        return "", 0.0

    model = _get_whisper_model()
    if model is None:
        _log.error("STT: AI_STT_ENABLED=true pero el modelo Whisper no se pudo inicializar")
        return "", 0.0

    audio = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if audio.size == 0:
        return "", 0.0

    try:
        segments, info = model.transcribe(
            audio,
            language=os.getenv("AI_STT_LANGUAGE", "es"),
            task="transcribe",
            beam_size=int(os.getenv("AI_STT_BEAM_SIZE", "3")),
            vad_filter=True,
        )
        text_parts: list[str] = []
        for seg in segments:
            cleaned = (seg.text or "").strip()
            if cleaned:
                text_parts.append(cleaned)
        transcript = " ".join(text_parts).strip()

        # faster-whisper exposes language probability in info.
        confidence = float(getattr(info, "language_probability", 0.75) or 0.75)
        return transcript, max(0.2, min(confidence, 0.99))
    except Exception as exc:
        _log.warning("STT: error durante transcripcion con Whisper: %s", exc, exc_info=True)
        return "", 0.0


@lru_cache(maxsize=1)
def _get_whisper_model():
    try:
        from faster_whisper import WhisperModel

        model_size = os.getenv("AI_STT_MODEL_SIZE", "small")
        device = os.getenv("AI_STT_DEVICE", "cpu")
        compute_type = os.getenv("AI_STT_COMPUTE_TYPE", "int8")
        model_dir = os.getenv("AI_MODEL_CACHE_DIR", "/srv/model_cache")

        return WhisperModel(
            model_size,
            device=device,
            compute_type=compute_type,
            download_root=model_dir,
        )
    except Exception as exc:
        _log.error("STT: no se pudo cargar el modelo Whisper '%s': %s", os.getenv("AI_STT_MODEL_SIZE", "small"), exc, exc_info=True)
        return None


def _energy_fallback(raw: bytes) -> tuple[str, float]:
    n_samples = len(raw) // 2
    if n_samples <= 0:
        return "No se detecta audio utilizable.", 0.20

    samples = struct.unpack_from(f"<{n_samples}h", raw, 0)
    mean_energy = sum(abs(s) for s in samples) / max(n_samples, 1)

    if mean_energy > 3000:
        return "Paciente refiere sintomas en audio. Requiere evaluacion orientativa.", 0.55
    if mean_energy > 300:
        return "Se detecta ruido de fondo. No hay transcripcion clinica confiable.", 0.35
    return "Audio con silencio predominante.", 0.25
