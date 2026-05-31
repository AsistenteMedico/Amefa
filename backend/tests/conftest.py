import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Must be set before app import so JWT handler finds the secret.
os.environ.setdefault("JWT_SECRET", "TEST_SECRET")
os.environ.setdefault("JWT_PREVIOUS_SECRET", "TEST_PREVIOUS_SECRET")
os.environ.setdefault("OTEL_ENABLED", "false")

from backend.app.main import app  # noqa: E402
from backend.app.runtime.container import AppContainer, get_app_container  # noqa: E402
from backend.app.services.llm_service import LlmRuntimeProtocol  # noqa: E402
from backend.app.utils.storage import InMemoryJsonStorage, StorageBackend  # noqa: E402
from backend.security.jwt_handler import create_access_token  # noqa: E402


class FakeLlmRuntime(LlmRuntimeProtocol):
    def __init__(self, response: dict[str, Any] | None = None, should_raise: bool = False) -> None:
        self.response = response or {
            "patient_friendly_answer": "fake-llm-ok",
            "clinical_summary": "fake-summary",
            "red_flags": [],
            "next_steps": [],
            "confidence": "0.90",
        }
        self.should_raise = should_raise
        self.calls: list[dict[str, Any]] = []

    def generate_structured_clinical_response(
        self,
        *,
        query_type: str,
        transcript: str,
        ocr_text: str,
        urgency_level: str,
        recommended_action: str,
        context_summary: str,
        citations: list[str],
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "query_type": query_type,
                "transcript": transcript,
                "ocr_text": ocr_text,
                "urgency_level": urgency_level,
                "recommended_action": recommended_action,
                "context_summary": context_summary,
                "citations": citations,
            }
        )
        if self.should_raise:
            raise AssertionError("LLM should be skipped")
        return dict(self.response)


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="session")
def auth_headers() -> dict[str, str]:
    token = create_access_token("test-suite-admin", role="admin")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def make_auth_headers() -> Callable[[str], dict[str, str]]:
    def _build(subject: str, *, role: str | None = None, tenant_id: str | None = None) -> dict[str, str]:
        token = create_access_token(subject, role=role, tenant_id=tenant_id)
        return {"Authorization": f"Bearer {token}"}

    return _build


@pytest.fixture
def override_app_container() -> callable:
    """Override AppContainer dependency for API tests and auto-restore afterwards."""

    def _apply(container: AppContainer) -> None:
        app.dependency_overrides[get_app_container] = lambda: container

    yield _apply
    app.dependency_overrides.pop(get_app_container, None)


@pytest.fixture
def override_llm_runtime(override_app_container) -> callable:
    """Override only llm_runtime while preserving current config/storage wiring."""

    def _apply(llm_runtime: LlmRuntimeProtocol) -> None:
        current = get_app_container()
        override_app_container(
            AppContainer(
                config=current.config,
                storage=current.storage,
                llm_runtime=llm_runtime,
            )
        )

    return _apply


@pytest.fixture
def make_test_container() -> Callable[..., AppContainer]:
    """Build an AppContainer reusing current defaults with selective overrides."""

    def _build(
        *,
        storage: StorageBackend | None = None,
        llm_runtime: LlmRuntimeProtocol | None = None,
    ) -> AppContainer:
        current = get_app_container()
        return AppContainer(
            config=current.config,
            storage=storage or current.storage,
            llm_runtime=llm_runtime or current.llm_runtime,
        )

    return _build


@pytest.fixture
def fake_llm_runtime() -> Callable[..., FakeLlmRuntime]:
    def _build(response: dict[str, Any] | None = None, *, should_raise: bool = False) -> FakeLlmRuntime:
        return FakeLlmRuntime(response=response, should_raise=should_raise)

    return _build


@pytest.fixture
def override_fresh_storage_container(override_app_container, make_test_container) -> Callable[..., AppContainer]:
    """Override AppContainer with isolated in-memory storage for deterministic API tests."""

    def _apply(*, llm_runtime: LlmRuntimeProtocol | None = None) -> AppContainer:
        container = make_test_container(storage=InMemoryJsonStorage(), llm_runtime=llm_runtime)
        override_app_container(container)
        return container

    return _apply
