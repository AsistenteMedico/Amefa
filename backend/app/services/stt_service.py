import logging
import os
import struct
import time

_log = logging.getLogger(__name__)

# Cached model instance.  Using a plain module-level variable instead of
# @lru_cache so a load failure (None) is *not* permanently cached — the next
# call is free to retry.
_whisper_model_instance = None
_whisper_model_loaded: bool = False
_whisper_model_lock = __import__("threading").Lock()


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


def close_stt_model() -> None:
    """Release the cached Whisper model (for test isolation and graceful shutdown)."""
    global _whisper_model_instance, _whisper_model_loaded
    with _whisper_model_lock:
        _whisper_model_instance = None
        _whisper_model_loaded = False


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


def _stt_retry_attempts() -> int:
    try:
        return max(1, int(os.getenv("AI_STT_RETRY_ATTEMPTS", "2")))
    except (ValueError, TypeError):
        return 2


def _stt_backoff_seconds(attempt: int) -> float:
    try:
        base = float(os.getenv("AI_STT_RETRY_BACKOFF_SECONDS", "1.0"))
    except (ValueError, TypeError):
        base = 1.0
    return base * (2 ** max(0, attempt - 1))


def _stt_max_total_backoff_seconds() -> float:
    try:
        value = float(os.getenv("AI_STT_RETRY_MAX_TOTAL_BACKOFF_SECONDS", "5.0"))
    except (ValueError, TypeError):
        value = 5.0
    return max(0.0, min(value, 30.0))


def _stt_capped_backoff_seconds(attempt: int, slept_so_far: float) -> float:
    planned = _stt_backoff_seconds(attempt)
    remaining = _stt_max_total_backoff_seconds() - slept_so_far
    if remaining <= 0.0:
        return 0.0
    return min(planned, remaining)


def _stt_energy_max_samples() -> int:
    try:
        value = int(os.getenv("AI_STT_ENERGY_MAX_SAMPLES", "48000"))
    except (ValueError, TypeError):
        value = 48000
    return max(1000, min(value, 2_000_000))


def _mean_abs_pcm16(raw: bytes) -> float:
    """Compute mean absolute PCM16 energy using bounded sampling.

    Uses NumPy vectorization when available; otherwise falls back to an
    iterator-based scan without materializing all samples in memory.
    """
    n_samples = len(raw) // 2
    if n_samples <= 0:
        return 0.0

    max_samples = _stt_energy_max_samples()
    step = 1 if n_samples <= max_samples else (n_samples + max_samples - 1) // max_samples

    try:
        import numpy as np

        samples = np.frombuffer(raw, dtype=np.int16).astype(np.int32)
        if step > 1:
            samples = samples[::step]
        if samples.size == 0:
            return 0.0
        return float(np.mean(np.abs(samples)))
    except ImportError:
        pass

    total = 0
    count = 0
    for idx, (sample,) in enumerate(struct.iter_unpack("<h", raw)):
        if step > 1 and (idx % step) != 0:
            continue
        total += abs(sample)
        count += 1

    return total / max(count, 1)


# Separate function so tests can monkeypatch without sleeping.
def _stt_sleep(seconds: float) -> None:  # pragma: no cover
    time.sleep(seconds)


def _get_whisper_model():
    """Return the cached Whisper model, loading it on first call.

    Unlike @lru_cache, a load failure (returns None) is NOT cached so
    the next invocation can retry — preventing a permanent dead cache.
    """
    global _whisper_model_instance, _whisper_model_loaded
    with _whisper_model_lock:
        if _whisper_model_loaded:
            return _whisper_model_instance

    model_size = os.getenv("AI_STT_MODEL_SIZE", "small")
    attempts = _stt_retry_attempts()
    slept_so_far = 0.0

    for attempt in range(1, attempts + 1):
        try:
            from faster_whisper import WhisperModel

            device = os.getenv("AI_STT_DEVICE", "cpu")
            compute_type = os.getenv("AI_STT_COMPUTE_TYPE", "int8")
            model_dir = os.getenv("AI_MODEL_CACHE_DIR", "/srv/model_cache")

            instance = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
                download_root=model_dir,
            )
            with _whisper_model_lock:
                _whisper_model_instance = instance
                _whisper_model_loaded = True
            return instance
        except Exception as exc:
            if attempt >= attempts:
                _log.error(
                    "STT: no se pudo cargar el modelo Whisper '%s' tras %s intentos: %s",
                    model_size,
                    attempts,
                    exc,
                    exc_info=True,
                )
                return None

            delay = _stt_capped_backoff_seconds(attempt, slept_so_far)
            _log.warning(
                "STT: fallo al cargar modelo '%s' (intento %s/%s), reintento en %.1fs: %s",
                model_size,
                attempt,
                attempts,
                delay,
                exc,
            )
            if delay > 0:
                _stt_sleep(delay)
                slept_so_far += delay


def _energy_fallback(raw: bytes) -> tuple[str, float]:
    n_samples = len(raw) // 2
    if n_samples <= 0:
        return "No se detecta audio utilizable.", 0.20

    mean_energy = _mean_abs_pcm16(raw)

    if mean_energy > 3000:
        return "Paciente refiere sintomas en audio. Requiere evaluacion orientativa.", 0.55
    if mean_energy > 300:
        return "Se detecta ruido de fondo. No hay transcripcion clinica confiable.", 0.35
    return "Audio con silencio predominante.", 0.25
