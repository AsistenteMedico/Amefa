import threading
from dataclasses import dataclass

from backend.app.config import AppConfig, get_config_provider
from backend.app.services.llm_service import LlmRuntimeProtocol, get_llm_runtime
from backend.app.utils.storage import StorageBackend, get_storage_backend


@dataclass(frozen=True)
class AppContainer:
    """Application composition root for gradual DI migration."""

    config: AppConfig
    storage: StorageBackend
    llm_runtime: LlmRuntimeProtocol


def _build_container() -> AppContainer:
    return AppContainer(
        config=get_config_provider().get(),
        storage=get_storage_backend(),
        llm_runtime=get_llm_runtime(),
    )


_container: AppContainer | None = None
_container_lock = threading.Lock()


def get_app_container() -> AppContainer:
    global _container
    if _container is None:
        with _container_lock:
            if _container is None:
                _container = _build_container()
    return _container


def reset_app_container() -> None:
    global _container
    with _container_lock:
        _container = None


def set_app_container_for_tests(container: AppContainer) -> None:
    """Override singleton container in tests or controlled local runs."""
    global _container
    with _container_lock:
        _container = container
