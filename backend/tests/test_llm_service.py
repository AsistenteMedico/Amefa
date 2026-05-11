import httpx

from backend.app.services import llm_service


def test_llm_client_reused_when_timeout_unchanged(monkeypatch) -> None:
    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "20")
    llm_service.close_llm_client()

    first = llm_service._get_llm_client()
    second = llm_service._get_llm_client()

    assert isinstance(first, httpx.Client)
    assert first is second

    llm_service.close_llm_client()


def test_llm_client_recreated_when_timeout_changes(monkeypatch) -> None:
    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "20")
    llm_service.close_llm_client()

    first = llm_service._get_llm_client()
    assert not first.is_closed

    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "35")
    second = llm_service._get_llm_client()

    assert second is not first
    assert first.is_closed
    assert not second.is_closed

    llm_service.close_llm_client()


def test_close_llm_client_is_idempotent(monkeypatch) -> None:
    monkeypatch.setenv("AI_LLM_TIMEOUT_SECONDS", "20")
    llm_service.close_llm_client()
    llm_service._get_llm_client()

    llm_service.close_llm_client()
    llm_service.close_llm_client()

    assert llm_service._llm_client is None
    assert llm_service._llm_client_timeout is None
