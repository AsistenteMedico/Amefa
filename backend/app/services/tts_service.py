"""
tts_service.py — Síntesis de voz (Text-to-Speech) mediante Kokoro-FastAPI.

Requiere el contenedor `tts` levantado con profile `--profile tts`.
Si AI_TTS_ENABLED != "true" o el servicio no está disponible, devuelve
bytes vacíos y el endpoint lo manejará con 503.
"""
from __future__ import annotations

import logging
import os
import threading

import httpx


_log = logging.getLogger(__name__)
_tts_client: httpx.Client | None = None
_tts_client_timeout: float | None = None
_tts_client_lock = threading.Lock()


def _get_tts_url() -> str:
    return os.getenv("AI_TTS_URL", "http://tts:8880")


def _get_tts_voice() -> str:
    return os.getenv("AI_TTS_VOICE", "af_sarah")


def _get_tts_timeout() -> float:
    return float(os.getenv("AI_TTS_TIMEOUT_SECONDS", "30"))


def _get_tts_client() -> httpx.Client:
    global _tts_client, _tts_client_timeout
    timeout = _get_tts_timeout()

    with _tts_client_lock:
        if _tts_client is not None and _tts_client_timeout != timeout:
            _tts_client.close()
            _tts_client = None
            _tts_client_timeout = None

        if _tts_client is None:
            _tts_client = httpx.Client(timeout=timeout)
            _tts_client_timeout = timeout

        return _tts_client


def close_tts_client() -> None:
    """Close shared TTS client to avoid leaked sockets in tests/shutdown."""
    global _tts_client, _tts_client_timeout
    with _tts_client_lock:
        if _tts_client is not None:
            _tts_client.close()
            _tts_client = None
            _tts_client_timeout = None


def tts_enabled() -> bool:
    return os.getenv("AI_TTS_ENABLED", "false").lower() == "true"


def preload_tts_client() -> None:
    """Comprueba que el servicio TTS es accesible al arranque."""
    if not tts_enabled():
        return

    base_url = _get_tts_url()
    try:
        client = _get_tts_client()
        resp = client.get(f"{base_url}/v1/models", timeout=5.0)
        resp.raise_for_status()
    except Exception as exc:
        # Non-fatal — TTS calls will fail gracefully at runtime
        _log.warning("TTS preload failed base_url=%s error=%s", base_url, exc)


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
    voice = _get_tts_voice()
    if language.startswith("en"):
        voice = "af_sky"

    base_url = _get_tts_url()

    payload = {
        "model": "kokoro",
        "input": text,
        "voice": voice,
        "response_format": "wav",
        "speed": 1.0,
    }

    try:
        client = _get_tts_client()
        resp = client.post(f"{base_url}/v1/audio/speech", json=payload)
        resp.raise_for_status()

        content = resp.content
        if not content:
            _log.warning("TTS synthesis returned empty payload base_url=%s voice=%s language=%s", base_url, voice, language)
            return b""
        return content
    except httpx.HTTPStatusError as exc:
        _log.warning(
            "TTS HTTP error base_url=%s status=%s voice=%s language=%s error=%s",
            base_url,
            exc.response.status_code,
            voice,
            language,
            exc,
        )
        return b""
    except httpx.RequestError as exc:
        _log.warning(
            "TTS request error base_url=%s voice=%s language=%s error=%s",
            base_url,
            voice,
            language,
            exc,
        )
        return b""
    except Exception as exc:
        _log.warning("TTS synthesis unexpected error base_url=%s voice=%s language=%s error=%s", base_url, voice, language, exc, exc_info=True)
        return b""
