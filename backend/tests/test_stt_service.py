"""Tests for stt_service — model cache and retry/backoff on load failure."""
import os
import sys
import types
import importlib
from unittest.mock import patch

import pytest


# ---------------------------------------------------------------------------
# Helpers to reset module-level state between tests
# ---------------------------------------------------------------------------

def _reload_stt():
    """Reload stt_service so module-level globals are reset."""
    mod_name = "backend.app.services.stt_service"
    if mod_name in sys.modules:
        del sys.modules[mod_name]
    return importlib.import_module(mod_name)


# ---------------------------------------------------------------------------
# Cache behaviour
# ---------------------------------------------------------------------------

class TestWhisperModelCache:
    def test_success_is_cached(self, monkeypatch):
        """After a successful load _get_whisper_model returns the same object."""
        stt = _reload_stt()

        fake_model = object()
        call_count = 0

        def _fake_load(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            return fake_model

        fake_whisper = types.ModuleType("faster_whisper")
        fake_whisper.WhisperModel = _fake_load  # type: ignore[attr-defined]
        monkeypatch.setattr("builtins.__import__", _make_import_hook(fake_whisper))
        monkeypatch.setenv("AI_STT_MODEL_SIZE", "tiny")
        monkeypatch.setenv("AI_STT_RETRY_ATTEMPTS", "1")

        first = stt._get_whisper_model()
        second = stt._get_whisper_model()

        assert first is fake_model
        assert second is fake_model
        assert call_count == 1, "Model should be loaded only once"

    def test_failure_is_not_cached(self, monkeypatch):
        """A failed load (returns None) should NOT be cached — next call retries."""
        stt = _reload_stt()

        call_count = 0

        def _failing_load(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            raise RuntimeError("download error")

        fake_whisper = types.ModuleType("faster_whisper")
        fake_whisper.WhisperModel = _failing_load  # type: ignore[attr-defined]
        monkeypatch.setattr("builtins.__import__", _make_import_hook(fake_whisper))
        monkeypatch.setenv("AI_STT_MODEL_SIZE", "tiny")
        monkeypatch.setenv("AI_STT_RETRY_ATTEMPTS", "1")
        monkeypatch.setattr(stt, "_stt_sleep", lambda _s: None)

        result1 = stt._get_whisper_model()
        result2 = stt._get_whisper_model()

        assert result1 is None
        assert result2 is None
        # Each call attempted loading (not cached None)
        assert call_count == 2, "Failure must not be cached; each call must retry"

    def test_close_stt_model_resets_cache(self, monkeypatch):
        """close_stt_model() clears the cache so next call loads fresh."""
        stt = _reload_stt()

        load_count = 0

        def _counting_load(*args, **kwargs):
            nonlocal load_count
            load_count += 1
            return object()

        fake_whisper = types.ModuleType("faster_whisper")
        fake_whisper.WhisperModel = _counting_load  # type: ignore[attr-defined]
        monkeypatch.setattr("builtins.__import__", _make_import_hook(fake_whisper))
        monkeypatch.setenv("AI_STT_RETRY_ATTEMPTS", "1")

        stt._get_whisper_model()
        assert load_count == 1

        stt.close_stt_model()
        stt._get_whisper_model()
        assert load_count == 2, "After close the model should be reloaded"


# ---------------------------------------------------------------------------
# Retry behaviour on model load
# ---------------------------------------------------------------------------

class TestWhisperModelRetry:
    def test_retries_then_succeeds(self, monkeypatch):
        """Two failures followed by a success — final result is the model."""
        stt = _reload_stt()

        attempts_made = []
        fake_model = object()

        def _flaky_load(*args, **kwargs):
            attempts_made.append(1)
            if len(attempts_made) < 3:
                raise RuntimeError("transient load error")
            return fake_model

        fake_whisper = types.ModuleType("faster_whisper")
        fake_whisper.WhisperModel = _flaky_load  # type: ignore[attr-defined]
        monkeypatch.setattr("builtins.__import__", _make_import_hook(fake_whisper))
        monkeypatch.setenv("AI_STT_RETRY_ATTEMPTS", "3")
        monkeypatch.setattr(stt, "_stt_sleep", lambda _s: None)

        result = stt._get_whisper_model()

        assert result is fake_model
        assert len(attempts_made) == 3

    def test_exhausted_attempts_returns_none(self, monkeypatch):
        """All attempts fail → returns None without raising."""
        stt = _reload_stt()

        def _always_fail(*args, **kwargs):
            raise RuntimeError("always fails")

        fake_whisper = types.ModuleType("faster_whisper")
        fake_whisper.WhisperModel = _always_fail  # type: ignore[attr-defined]
        monkeypatch.setattr("builtins.__import__", _make_import_hook(fake_whisper))
        monkeypatch.setenv("AI_STT_RETRY_ATTEMPTS", "2")
        monkeypatch.setattr(stt, "_stt_sleep", lambda _s: None)

        result = stt._get_whisper_model()
        assert result is None

    def test_retry_backoff_total_is_capped(self, monkeypatch):
        """Configured total retry backoff should never exceed the global cap."""
        stt = _reload_stt()

        attempts_made = []
        sleeps: list[float] = []

        def _always_fail(*args, **kwargs):
            attempts_made.append(1)
            raise RuntimeError("always fails")

        fake_whisper = types.ModuleType("faster_whisper")
        fake_whisper.WhisperModel = _always_fail  # type: ignore[attr-defined]
        monkeypatch.setattr("builtins.__import__", _make_import_hook(fake_whisper))
        monkeypatch.setenv("AI_STT_RETRY_ATTEMPTS", "5")
        monkeypatch.setenv("AI_STT_RETRY_BACKOFF_SECONDS", "0.2")
        monkeypatch.setenv("AI_STT_RETRY_MAX_TOTAL_BACKOFF_SECONDS", "0.25")
        monkeypatch.setattr(stt, "_stt_sleep", lambda seconds: sleeps.append(seconds))

        result = stt._get_whisper_model()

        assert result is None
        assert len(attempts_made) == 5
        assert sum(sleeps) <= 0.250001


class TestEnergyFallback:
    def test_energy_fallback_high_energy_classifies_speech(self):
        stt = _reload_stt()
        raw = (b"\x10\x27" * 8000)  # ~10000 amplitude PCM16

        text, conf = stt._energy_fallback(raw)

        assert "Paciente refiere sintomas" in text
        assert conf == 0.55

    def test_energy_fallback_respects_sampling_limit_env(self, monkeypatch):
        stt = _reload_stt()
        monkeypatch.setenv("AI_STT_ENERGY_MAX_SAMPLES", "1000")

        # Long low-energy clip; should remain in low/noise classes without errors.
        raw = (b"\x20\x00" * 200000)
        text, conf = stt._energy_fallback(raw)

        assert isinstance(text, str)
        assert conf in {0.25, 0.35, 0.55}


# ---------------------------------------------------------------------------
# Utility — custom __import__ hook to inject fake faster_whisper
# ---------------------------------------------------------------------------


def _make_import_hook(fake_whisper_mod):
    """Return an __import__ replacement that substitutes faster_whisper."""
    import builtins
    original = builtins.__import__

    def _hook(name, *args, **kwargs):
        if name == "faster_whisper":
            return fake_whisper_mod
        return original(name, *args, **kwargs)

    return _hook
