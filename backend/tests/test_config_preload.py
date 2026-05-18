from backend.app.config import AppConfig


def _base_env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://localhost")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "60")

    monkeypatch.setenv("JWT_SECRET", "secret-real-123")
    monkeypatch.setenv("JWT_PREVIOUS_SECRET", "secret-prev-123")
    monkeypatch.setenv("JWT_EXPIRES_SECONDS", "900")

    monkeypatch.setenv("AI_STT_ENABLED", "false")
    monkeypatch.setenv("AI_STT_MODEL_SIZE", "small")
    monkeypatch.setenv("AI_STT_DEVICE", "cpu")
    monkeypatch.setenv("AI_STT_COMPUTE_TYPE", "int8")
    monkeypatch.setenv("AI_STT_LANGUAGE", "es")
    monkeypatch.setenv("AI_STT_BEAM_SIZE", "3")

    monkeypatch.setenv("AI_OCR_ENABLED", "false")
    monkeypatch.setenv("AI_OCR_ENGINE", "easyocr")
    monkeypatch.setenv("AI_OCR_LANGUAGE", "es")
    monkeypatch.setenv("AI_OCR_EASYOCR_LANGS", "es,en")
    monkeypatch.setenv("AI_OCR_TESSERACT_LANG", "spa+eng")
    monkeypatch.setenv("AI_OCR_EASYOCR_GPU", "false")

    monkeypatch.setenv("AI_RAG_ENABLED", "true")
    monkeypatch.setenv("AI_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    monkeypatch.setenv("AI_RAG_TOP_K", "3")

    monkeypatch.setenv("AI_LLM_ENABLED", "false")
    monkeypatch.setenv("AI_LLM_OLLAMA_URL", "http://ollama:11434")
    monkeypatch.setenv("AI_LLM_MODEL", "llama3.1:8b-instruct")
    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "20")
    monkeypatch.setenv("AI_LLM_RETRY_ATTEMPTS", "3")
    monkeypatch.setenv("AI_LLM_RETRY_BACKOFF_SECONDS", "0.15")
    monkeypatch.setenv("AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS", "0.60")
    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_ENABLED", "true")
    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD", "5")
    monkeypatch.setenv("AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "20")
    monkeypatch.setenv("AI_LLM_RETRY_SLEEP_ENABLED", "false")

    monkeypatch.setenv("AI_TTS_ENABLED", "false")
    monkeypatch.setenv("AI_TTS_URL", "http://tts:8880")
    monkeypatch.setenv("AI_TTS_VOICE", "af_sarah")
    monkeypatch.setenv("AI_TTS_TIMEOUT_SECONDS", "30")

    monkeypatch.setenv("STORAGE_PERSIST", "false")
    monkeypatch.setenv("STORAGE_DIR", "/tmp/healthcare_storage")


def test_preload_flags_default_to_legacy_switch(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("AI_PRELOAD_MODELS", "true")
    monkeypatch.delenv("AI_PRELOAD_HTTP_CLIENTS", raising=False)
    monkeypatch.delenv("AI_PRELOAD_STT", raising=False)
    monkeypatch.delenv("AI_PRELOAD_OCR", raising=False)
    monkeypatch.delenv("AI_PRELOAD_RAG", raising=False)

    cfg = AppConfig.from_env()

    assert cfg.ai_preload_models is True
    assert cfg.ai_preload_http_clients is True
    assert cfg.ai_preload_stt is True
    assert cfg.ai_preload_ocr is True
    assert cfg.ai_preload_rag is True


def test_preload_flags_can_override_legacy_switch(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("AI_PRELOAD_MODELS", "false")
    monkeypatch.setenv("AI_PRELOAD_HTTP_CLIENTS", "true")
    monkeypatch.setenv("AI_PRELOAD_STT", "false")
    monkeypatch.setenv("AI_PRELOAD_OCR", "true")
    monkeypatch.setenv("AI_PRELOAD_RAG", "false")

    cfg = AppConfig.from_env()

    assert cfg.ai_preload_models is False
    assert cfg.ai_preload_http_clients is True
    assert cfg.ai_preload_stt is False
    assert cfg.ai_preload_ocr is True
    assert cfg.ai_preload_rag is False


def test_preload_flags_follow_legacy_false_when_unset(monkeypatch):
    _base_env(monkeypatch)
    monkeypatch.setenv("AI_PRELOAD_MODELS", "false")
    monkeypatch.delenv("AI_PRELOAD_HTTP_CLIENTS", raising=False)
    monkeypatch.delenv("AI_PRELOAD_STT", raising=False)
    monkeypatch.delenv("AI_PRELOAD_OCR", raising=False)
    monkeypatch.delenv("AI_PRELOAD_RAG", raising=False)

    cfg = AppConfig.from_env()

    assert cfg.ai_preload_models is False
    assert cfg.ai_preload_http_clients is False
    assert cfg.ai_preload_stt is False
    assert cfg.ai_preload_ocr is False
    assert cfg.ai_preload_rag is False
