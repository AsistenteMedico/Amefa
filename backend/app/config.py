"""
config.py — Centralizado, tipado y validado al startup.

Todas las variables de entorno se cargan, validan y tipifican aquí.
Fallback sensatos para desarrollo local.
"""

import os
import threading
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit, urlunsplit


_ALLOWED_OLLAMA_HOSTS = frozenset({"ollama", "localhost", "127.0.0.1", "::1"})
_ALLOWED_OLLAMA_PORT = 11434
_ALLOWED_GEMINI_HOSTS = frozenset({"generativelanguage.googleapis.com"})


@dataclass(frozen=True)
class STTConfig:
    """Speech-to-Text (Whisper) configuration."""
    enabled: bool
    model_size: Literal["tiny", "base", "small", "medium", "large"]
    device: Literal["cpu", "cuda", "mps"]
    compute_type: Literal["int8", "int8_float32", "int8_bfloat16", "float32"]
    language: str
    beam_size: int

    @classmethod
    def from_env(cls) -> "STTConfig":
        return cls(
            enabled=_parse_bool(os.getenv("AI_STT_ENABLED", "false")),
            model_size=_parse_enum(os.getenv("AI_STT_MODEL_SIZE", "small"), ["tiny", "base", "small", "medium", "large"]),
            device=_parse_enum(os.getenv("AI_STT_DEVICE", "cpu"), ["cpu", "cuda", "mps"]),
            compute_type=_parse_enum(os.getenv("AI_STT_COMPUTE_TYPE", "int8"), ["int8", "int8_float32", "int8_bfloat16", "float32"]),
            language=os.getenv("AI_STT_LANGUAGE", "es").strip() or "es",
            beam_size=_parse_int(os.getenv("AI_STT_BEAM_SIZE", "3"), 1, 20),
        )


@dataclass(frozen=True)
class OCRConfig:
    """Optical Character Recognition configuration."""
    enabled: bool
    engine: Literal["easyocr", "tesseract", "paddle"]
    language: str
    easyocr_langs: list[str]
    tesseract_lang: str
    easyocr_gpu: bool

    @classmethod
    def from_env(cls) -> "OCRConfig":
        easyocr_langs_str = os.getenv("AI_OCR_EASYOCR_LANGS", "es,en").strip()
        easyocr_langs = [l.strip() for l in easyocr_langs_str.split(",") if l.strip()]

        # Default engine is 'tesseract': it is the only engine guaranteed to be
        # available in every install path (apt-get tesseract-ocr in Dockerfile,
        # included in setup scripts). Heavier engines (easyocr, paddle) require
        # installing backend/requirements-optional.txt.
        return cls(
            enabled=_parse_bool(os.getenv("AI_OCR_ENABLED", "false")),
            engine=_parse_enum(os.getenv("AI_OCR_ENGINE", "tesseract"), ["easyocr", "tesseract", "paddle"]),
            language=os.getenv("AI_OCR_LANGUAGE", "es").strip() or "es",
            easyocr_langs=easyocr_langs or ["es", "en"],
            tesseract_lang=os.getenv("AI_OCR_TESSERACT_LANG", "spa+eng").strip() or "spa+eng",
            easyocr_gpu=_parse_bool(os.getenv("AI_OCR_EASYOCR_GPU", "false")),
        )


@dataclass(frozen=True)
class RAGConfig:
    """Retrieval-Augmented Generation configuration."""
    enabled: bool
    embedding_model: str
    top_k: int

    @classmethod
    def from_env(cls) -> "RAGConfig":
        return cls(
            enabled=_parse_bool(os.getenv("AI_RAG_ENABLED", "true")),
            embedding_model=os.getenv("AI_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5").strip(),
            top_k=_parse_int(os.getenv("AI_RAG_TOP_K", "3"), 1, 10),
        )


@dataclass(frozen=True)
class LLMConfig:
    """Large Language Model provider configuration."""
    enabled: bool
    provider: Literal["ollama", "openai_compatible", "gemini"]
    base_url: str
    model: str
    api_key: str | None
    timeout_seconds: float
    retry_attempts: int
    retry_backoff_seconds: float
    retry_max_total_backoff_seconds: float
    circuit_breaker_enabled: bool
    circuit_breaker_failure_threshold: int
    circuit_breaker_cooldown_seconds: float
    retry_sleep_enabled: bool

    @property
    def ollama_url(self) -> str:
        """Legacy alias kept for compatibility while callers migrate to base_url."""
        return self.base_url

    @classmethod
    def from_env(cls) -> "LLMConfig":
        provider = _parse_enum(os.getenv("AI_LLM_PROVIDER", "ollama"), ["ollama", "openai_compatible", "gemini"])
        raw_base_url = (os.getenv("AI_LLM_BASE_URL", "") or "").strip()
        if not raw_base_url:
            if provider == "ollama":
                raw_base_url = os.getenv("AI_LLM_OLLAMA_URL", "http://ollama:11434")
            elif provider == "gemini":
                raw_base_url = "https://generativelanguage.googleapis.com/v1beta"
            else:
                raw_base_url = "http://localhost:8000/v1"

        default_model = "llama3.1:8b-instruct"
        if provider == "openai_compatible":
            default_model = "gpt-4o-mini"
        elif provider == "gemini":
            default_model = "gemini-2.0-flash"

        return cls(
            enabled=_parse_bool(os.getenv("AI_LLM_ENABLED", "false")),
            provider=provider,
            base_url=_parse_llm_base_url(provider, raw_base_url),
            model=os.getenv("AI_LLM_MODEL", default_model).strip(),
            api_key=_parse_optional_str(os.getenv("AI_LLM_API_KEY")),
            timeout_seconds=_parse_float(os.getenv("AI_LLM_TIMEOUT_SECONDS", "20"), 5.0, 120.0),
            retry_attempts=_parse_int(os.getenv("AI_LLM_RETRY_ATTEMPTS", "3"), 1, 5),
            retry_backoff_seconds=_parse_float(os.getenv("AI_LLM_RETRY_BACKOFF_SECONDS", "0.15"), 0.0, 2.0),
            retry_max_total_backoff_seconds=_parse_float(
                os.getenv("AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS", "0.60"),
                0.0,
                10.0,
            ),
            circuit_breaker_enabled=_parse_bool(os.getenv("AI_LLM_CIRCUIT_BREAKER_ENABLED", "true")),
            circuit_breaker_failure_threshold=_parse_int(
                os.getenv("AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD", "5"),
                1,
                20,
            ),
            circuit_breaker_cooldown_seconds=_parse_float(
                os.getenv("AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS", "20"),
                1.0,
                300.0,
            ),
            retry_sleep_enabled=_parse_bool(os.getenv("AI_LLM_RETRY_SLEEP_ENABLED", "false")),
        )


@dataclass(frozen=True)
class TTSConfig:
    """Text-to-Speech (Kokoro) configuration."""
    enabled: bool
    url: str
    voice: str
    timeout_seconds: float

    @classmethod
    def from_env(cls) -> "TTSConfig":
        return cls(
            enabled=_parse_bool(os.getenv("AI_TTS_ENABLED", "false")),
            url=os.getenv("AI_TTS_URL", "http://tts:8880").strip(),
            voice=os.getenv("AI_TTS_VOICE", "af_sarah").strip(),
            timeout_seconds=_parse_float(os.getenv("AI_TTS_TIMEOUT_SECONDS", "30"), 5.0, 120.0),
        )


@dataclass(frozen=True)
class StorageConfig:
    """Data persistence configuration."""
    persist: bool
    dir: str

    @classmethod
    def from_env(cls) -> "StorageConfig":
        return cls(
            persist=_parse_bool(os.getenv("STORAGE_PERSIST", "false")),
            dir=os.getenv("STORAGE_DIR", "/tmp/healthcare_storage").strip(),
        )


@dataclass(frozen=True)
class JWTConfig:
    """JWT authentication configuration."""
    secret: str
    previous_secret: str
    expires_seconds: int

    @classmethod
    def from_env(cls) -> "JWTConfig":
        secret = os.getenv("JWT_SECRET", "").strip()
        if not secret or secret == "CHANGE_ME_SECRET":
            raise ValueError(
                "JWT_SECRET is not set or uses default placeholder. "
                "Set a long random secret (>32 chars) in .env before running."
            )
        
        prev_secret = os.getenv("JWT_PREVIOUS_SECRET", "").strip()
        if not prev_secret or prev_secret == "CHANGE_ME_PREVIOUS_SECRET":
            raise ValueError(
                "JWT_PREVIOUS_SECRET is not set or uses default placeholder. "
                "Set a different secret from JWT_SECRET in .env."
            )
        
        return cls(
            secret=secret,
            previous_secret=prev_secret,
            expires_seconds=_parse_int(os.getenv("JWT_EXPIRES_SECONDS", "900"), 60, 86400),
        )


@dataclass(frozen=True)
class AppConfig:
    """Root application configuration."""
    app_env: Literal["development", "staging", "production"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    cors_allowed_origins: list[str]
    rate_limit_per_minute: int
    ai_preload_models: bool
    ai_preload_http_clients: bool
    ai_preload_stt: bool
    ai_preload_ocr: bool
    ai_preload_rag: bool
    
    stt: STTConfig
    ocr: OCRConfig
    rag: RAGConfig
    llm: LLMConfig
    tts: TTSConfig
    storage: StorageConfig
    jwt: JWTConfig

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Load and validate all configuration from environment."""
        cors_str = os.getenv(
            "CORS_ALLOWED_ORIGINS",
            "https://localhost,http://localhost,capacitor://localhost",
        ).strip()
        cors_list = [o.strip() for o in cors_str.split(",") if o.strip()]
        legacy_preload = _parse_bool(os.getenv("AI_PRELOAD_MODELS", "false"))

        # Legacy switch remains supported. Granular flags default to legacy value
        # when explicitly unset so existing deployments preserve behavior.
        preload_http = _parse_bool(os.getenv("AI_PRELOAD_HTTP_CLIENTS", str(legacy_preload).lower()))
        preload_stt = _parse_bool(os.getenv("AI_PRELOAD_STT", str(legacy_preload).lower()))
        preload_ocr = _parse_bool(os.getenv("AI_PRELOAD_OCR", str(legacy_preload).lower()))
        preload_rag = _parse_bool(os.getenv("AI_PRELOAD_RAG", str(legacy_preload).lower()))
        
        return cls(
            app_env=_parse_enum(os.getenv("APP_ENV", "production"), ["development", "staging", "production"]),
            log_level=_parse_enum(os.getenv("LOG_LEVEL", "INFO"), ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]),
            cors_allowed_origins=cors_list or ["https://localhost", "http://localhost", "capacitor://localhost"],
            rate_limit_per_minute=_parse_rate_limit_per_minute(os.getenv("RATE_LIMIT_PER_MINUTE", "60")),
            ai_preload_models=legacy_preload,
            ai_preload_http_clients=preload_http,
            ai_preload_stt=preload_stt,
            ai_preload_ocr=preload_ocr,
            ai_preload_rag=preload_rag,
            
            stt=STTConfig.from_env(),
            ocr=OCRConfig.from_env(),
            rag=RAGConfig.from_env(),
            llm=LLMConfig.from_env(),
            tts=TTSConfig.from_env(),
            storage=StorageConfig.from_env(),
            jwt=JWTConfig.from_env(),
        )


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _parse_bool(value: str | None) -> bool:
    """Parse environment variable as boolean."""
    if not value:
        return False
    return value.strip().lower() in ("true", "1", "yes", "on")


def _parse_optional_str(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def _parse_enum(value: str | None, allowed: list[str]) -> str:
    """Parse and validate enum value."""
    if not value:
        return allowed[0]
    v = value.strip().lower()
    allowed_lower = [a.lower() for a in allowed]
    if v not in allowed_lower:
        raise ValueError(f"Invalid value '{v}'. Allowed: {allowed}")
    # Return the original-case value from allowed list
    return allowed[allowed_lower.index(v)]


def _parse_int(value: str | None, min_val: int = -2147483648, max_val: int = 2147483647) -> int:
    """Parse and validate integer with bounds."""
    if not value:
        return 0
    try:
        v = int(value.strip())
        if not (min_val <= v <= max_val):
            raise ValueError(f"Value {v} out of range [{min_val}, {max_val}]")
        return v
    except ValueError as e:
        raise ValueError(f"Invalid integer: {value}") from e


def _parse_rate_limit_per_minute(value: str | None) -> int:
    """Parse a rate limit configured either as `60` or legacy `60/minute`."""
    if not value:
        return 60

    normalized = value.strip().lower()
    if normalized.endswith("/minute"):
        normalized = normalized[: -len("/minute")].strip()

    return _parse_int(normalized, 10, 1000)


def _parse_float(value: str | None, min_val: float = 0.0, max_val: float = float("inf")) -> float:
    """Parse and validate float with bounds."""
    if not value:
        return 0.0
    try:
        v = float(value.strip())
        if not (min_val <= v <= max_val):
            raise ValueError(f"Value {v} out of range [{min_val}, {max_val}]")
        return v
    except ValueError as e:
        raise ValueError(f"Invalid float: {value}") from e


def _parse_ollama_url(value: str | None) -> str:
    """Allow only local Ollama endpoints to avoid SSRF via env misconfiguration."""
    raw = (value or "http://ollama:11434").strip()
    parsed = urlsplit(raw)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("AI_LLM_OLLAMA_URL must use http or https")
    if not parsed.hostname or parsed.port is None:
        raise ValueError("AI_LLM_OLLAMA_URL must include an explicit host and port")
    if parsed.username or parsed.password:
        raise ValueError("AI_LLM_OLLAMA_URL must not include credentials")
    if parsed.hostname.lower() not in _ALLOWED_OLLAMA_HOSTS or parsed.port != _ALLOWED_OLLAMA_PORT:
        raise ValueError(
            "AI_LLM_OLLAMA_URL host/port not allowed; use ollama, localhost, 127.0.0.1 or ::1 on port 11434"
        )
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("AI_LLM_OLLAMA_URL must not include path, query string or fragment")

    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), "", "", "")).rstrip("/")


def _parse_http_base_url(value: str | None, *, env_name: str) -> str:
    raw = (value or "").strip()
    parsed = urlsplit(raw)

    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"{env_name} must use http or https")
    if not parsed.hostname:
        raise ValueError(f"{env_name} must include a host")
    if parsed.username or parsed.password:
        raise ValueError(f"{env_name} must not include credentials")
    if parsed.query or parsed.fragment:
        raise ValueError(f"{env_name} must not include query string or fragment")

    path = parsed.path.rstrip("/")
    return urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), path, "", ""))


def _parse_gemini_base_url(value: str | None) -> str:
    normalized = _parse_http_base_url(
        (value or "https://generativelanguage.googleapis.com/v1beta").strip(),
        env_name="AI_LLM_BASE_URL",
    )
    parsed = urlsplit(normalized)

    if parsed.scheme != "https":
        raise ValueError("AI_LLM_BASE_URL must use https when AI_LLM_PROVIDER=gemini")
    if (parsed.hostname or "").lower() not in _ALLOWED_GEMINI_HOSTS:
        raise ValueError(
            "AI_LLM_BASE_URL host not allowed for gemini; use generativelanguage.googleapis.com"
        )

    path = parsed.path.rstrip("/")
    if not path.startswith("/v1"):
        raise ValueError("AI_LLM_BASE_URL for gemini must include an API version path such as /v1beta")

    return normalized


def _parse_llm_base_url(provider: str, value: str | None) -> str:
    if provider == "ollama":
        return _parse_ollama_url(value)
    if provider == "openai_compatible":
        return _parse_http_base_url(value, env_name="AI_LLM_BASE_URL")
    if provider == "gemini":
        return _parse_gemini_base_url(value)
    raise ValueError(f"Unsupported AI_LLM_PROVIDER: {provider}")


# ─── Config Provider (singleton facade) ───────────────────────────────────────


class ConfigProvider:
    """Thread-safe provider for app configuration.

    This keeps backwards compatibility with module-level access while allowing
    controlled override/reset in tests and future DI wiring.
    """

    def __init__(self) -> None:
        self._config: AppConfig | None = None
        self._lock = threading.Lock()

    def get(self) -> AppConfig:
        if self._config is None:
            with self._lock:
                if self._config is None:
                    self._config = AppConfig.from_env()
        return self._config

    def set(self, config: AppConfig) -> None:
        with self._lock:
            self._config = config

    def reset(self) -> None:
        with self._lock:
            self._config = None


_config_provider = ConfigProvider()


def get_config_provider() -> ConfigProvider:
    """Expose provider for gradual dependency-injection migration."""
    return _config_provider


def get_config() -> AppConfig:
    """Backward-compatible facade used by existing code."""
    return _config_provider.get()


def set_config_for_tests(config: AppConfig) -> None:
    """Override cached config instance for deterministic tests."""
    _config_provider.set(config)


def reset_config_cache() -> None:
    """Clear cached config so subsequent reads reload from environment."""
    _config_provider.reset()
