"""
tts_service.py — Síntesis de voz (Text-to-Speech) mediante Kokoro-FastAPI.

Requiere el contenedor `tts` levantado con profile `--profile tts`.
Si AI_TTS_ENABLED != "true" o el servicio no está disponible, devuelve
bytes vacíos y el endpoint lo manejará con 503.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request


_TTS_URL     = os.getenv("AI_TTS_URL", "http://tts:8880")
_TTS_VOICE   = os.getenv("AI_TTS_VOICE", "af_sarah")   # voz por defecto (español neutro)
_TTS_TIMEOUT = int(os.getenv("AI_TTS_TIMEOUT_SECONDS", "30"))


def tts_enabled() -> bool:
    return os.getenv("AI_TTS_ENABLED", "false").lower() == "true"


def preload_tts_client() -> None:
    """Comprueba que el servicio TTS es accesible al arranque."""
    if not tts_enabled():
        return
    try:
        req = urllib.request.Request(f"{_TTS_URL}/v1/models")
        with urllib.request.urlopen(req, timeout=5):
            pass
    except Exception as exc:  # noqa: BLE001
        # Non-fatal — TTS calls will fail gracefully at runtime
        import logging
        logging.getLogger(__name__).warning("TTS service not reachable: %s", exc)


def synthesize_speech(text: str, language: str = "es") -> bytes:
    """
    Llama a Kokoro-FastAPI (OpenAI-compatible) y devuelve audio WAV.

    Devuelve b"" si el servicio TTS no está habilitado o falla.
    """
    if not tts_enabled():
        return b""

    if not text or not text.strip():
        return b""

    # Limit to first 1000 chars to avoid very long synthesis times
    text = text[:1000]

    # Map language code to Kokoro voice when language != "es"
    voice = _TTS_VOICE
    if language.startswith("en"):
        voice = "af_sky"

    payload = json.dumps(
        {
            "model": "kokoro",
            "input": text,
            "voice": voice,
            "response_format": "wav",
            "speed": 1.0,
        }
    ).encode()

    try:
        req = urllib.request.Request(
            f"{_TTS_URL}/v1/audio/speech",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=_TTS_TIMEOUT) as resp:
            return resp.read()
    except Exception as exc:  # noqa: BLE001
        import logging
        logging.getLogger(__name__).warning("TTS synthesis failed: %s", exc)
        return b""
