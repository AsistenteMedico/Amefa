import pytest

from backend.app.config import AppConfig, get_config, reset_config_cache, set_config_for_tests


def _base_env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("LOG_LEVEL", "INFO")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://localhost")
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "60")

    monkeypatch.setenv("JWT_SECRET", "secret-real-123")
    monkeypatch.setenv("JWT_PREVIOUS_SECRET", "secret-prev-123")
    monkeypatch.setenv("JWT_EXPIRES_SECONDS", "900")

    monkeypatch.setenv("AI_PRELOAD_MODELS", "false")
    monkeypatch.setenv("AI_PRELOAD_HTTP_CLIENTS", "false")
    monkeypatch.setenv("AI_PRELOAD_STT", "false")
    monkeypatch.setenv("AI_PRELOAD_OCR", "false")
    monkeypatch.setenv("AI_PRELOAD_RAG", "false")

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
    monkeypatch.setenv("AI_LLM_PROVIDER", "ollama")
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


def test_get_config_uses_cached_instance(monkeypatch):
    reset_config_cache()
    _base_env(monkeypatch)

    cfg_1 = get_config()
    cfg_2 = get_config()

    assert cfg_1 is cfg_2


def test_reset_config_cache_reloads_environment(monkeypatch):
    reset_config_cache()
    _base_env(monkeypatch)

    cfg_1 = get_config()
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "120")
    reset_config_cache()
    cfg_2 = get_config()

    assert cfg_1.rate_limit_per_minute == 60
    assert cfg_2.rate_limit_per_minute == 120


def test_app_config_accepts_legacy_rate_limit_suffix(monkeypatch):
    reset_config_cache()
    _base_env(monkeypatch)
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "60/minute")

    cfg = AppConfig.from_env()

    assert cfg.rate_limit_per_minute == 60


def test_set_config_for_tests_overrides_cached_config(monkeypatch):
    reset_config_cache()
    _base_env(monkeypatch)

    expected = AppConfig.from_env()
    set_config_for_tests(expected)

    observed = get_config()
    assert observed is expected

    reset_config_cache()


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254:80",
        "http://postgres:5432",
        "file:///etc/passwd",
        "http://ollama:11434/api/generate",
        "http://user:pass@ollama:11434",
    ],
)
def test_app_config_rejects_disallowed_ollama_url(monkeypatch, url):
    reset_config_cache()
    _base_env(monkeypatch)
    monkeypatch.setenv("AI_LLM_OLLAMA_URL", url)

    with pytest.raises(ValueError, match="AI_LLM_OLLAMA_URL"):
        AppConfig.from_env()


def test_app_config_accepts_local_ollama_url(monkeypatch):
    reset_config_cache()
    _base_env(monkeypatch)
    monkeypatch.setenv("AI_LLM_OLLAMA_URL", "http://localhost:11434/")

    cfg = AppConfig.from_env()

    assert cfg.llm.provider == "ollama"
    assert cfg.llm.base_url == "http://localhost:11434"


def test_app_config_accepts_openai_compatible_base_url(monkeypatch):
    reset_config_cache()
    _base_env(monkeypatch)
    monkeypatch.setenv("AI_LLM_PROVIDER", "openai_compatible")
    monkeypatch.delenv("AI_LLM_OLLAMA_URL", raising=False)
    monkeypatch.setenv("AI_LLM_BASE_URL", "https://api.openai.example/v1/")
    monkeypatch.setenv("AI_LLM_API_KEY", "test-key")

    cfg = AppConfig.from_env()

    assert cfg.llm.provider == "openai_compatible"
    assert cfg.llm.base_url == "https://api.openai.example/v1"
    assert cfg.llm.api_key == "test-key"


@pytest.mark.parametrize(
    "url",
    [
        "http://generativelanguage.googleapis.com/v1beta",
        "https://api.openai.example/v1",
        "https://generativelanguage.googleapis.com",
    ],
)
def test_app_config_rejects_disallowed_gemini_base_url(monkeypatch, url):
    reset_config_cache()
    _base_env(monkeypatch)
    monkeypatch.setenv("AI_LLM_PROVIDER", "gemini")
    monkeypatch.delenv("AI_LLM_OLLAMA_URL", raising=False)
    monkeypatch.setenv("AI_LLM_BASE_URL", url)

    with pytest.raises(ValueError, match="AI_LLM_BASE_URL"):
        AppConfig.from_env()


def test_app_config_accepts_gemini_base_url(monkeypatch):
    reset_config_cache()
    _base_env(monkeypatch)
    monkeypatch.setenv("AI_LLM_PROVIDER", "gemini")
    monkeypatch.delenv("AI_LLM_OLLAMA_URL", raising=False)
    monkeypatch.delenv("AI_LLM_MODEL", raising=False)
    monkeypatch.setenv("AI_LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/")
    monkeypatch.setenv("AI_LLM_API_KEY", "gemini-test-key")

    cfg = AppConfig.from_env()

    assert cfg.llm.provider == "gemini"
    assert cfg.llm.base_url == "https://generativelanguage.googleapis.com/v1beta"
    assert cfg.llm.model == "gemini-2.0-flash"
    assert cfg.llm.api_key == "gemini-test-key"


def test_app_config_defaults_include_native_webview_origins(monkeypatch):
    reset_config_cache()
    _base_env(monkeypatch)
    monkeypatch.delenv("CORS_ALLOWED_ORIGINS", raising=False)

    cfg = AppConfig.from_env()

    assert cfg.cors_allowed_origins == [
        "https://localhost",
        "http://localhost",
        "capacitor://localhost",
    ]
