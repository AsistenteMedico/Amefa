from pathlib import Path

from backend.app.services import rag_service


def test_rag_runtime_snapshot_returns_copy_of_docs() -> None:
    original = [
        {
            "id": "x1",
            "type": "general",
            "source": "source-A",
            "text": "sample",
        }
    ]

    rag_service._RAG_STATE["docs"] = original
    rag_service._RAG_STATE["index"] = object()
    rag_service._RAG_STATE["embedder"] = object()

    docs_snapshot, index_snapshot, embedder_snapshot = rag_service._get_rag_runtime_snapshot()

    assert docs_snapshot == original
    assert docs_snapshot is not original
    assert index_snapshot is rag_service._RAG_STATE["index"]
    assert embedder_snapshot is rag_service._RAG_STATE["embedder"]


def test_rag_retrieve_with_faiss_returns_empty_without_runtime(monkeypatch) -> None:
    rag_service._RAG_STATE["docs"] = []
    rag_service._RAG_STATE["index"] = None
    rag_service._RAG_STATE["embedder"] = None

    hits = rag_service._retrieve_with_faiss("fiebre", top_k=3)
    assert hits == []


def test_rag_build_lock_is_exclusive(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RAG_INDEX_PATH", str(tmp_path / "rag-index"))

    first_lock = rag_service._acquire_rag_build_lock()
    assert first_lock is not None

    try:
        assert rag_service._acquire_rag_build_lock() is None
    finally:
        rag_service._release_rag_build_lock(first_lock)

    second_lock = rag_service._acquire_rag_build_lock()
    assert second_lock is not None
    rag_service._release_rag_build_lock(second_lock)


def test_wait_for_rag_index_uses_existing_index(monkeypatch) -> None:
    attempts = {"count": 0}

    def _fake_try_load(_docs) -> bool:
        attempts["count"] += 1
        return attempts["count"] >= 3

    monkeypatch.setattr(rag_service, "_try_load_faiss_index", _fake_try_load)

    assert rag_service._wait_for_rag_index((), timeout_seconds=0.05, poll_interval_seconds=0.001) is True


def test_wait_for_rag_index_times_out(monkeypatch) -> None:
    monkeypatch.setattr(rag_service, "_try_load_faiss_index", lambda _docs: False)

    assert rag_service._wait_for_rag_index((), timeout_seconds=0.01, poll_interval_seconds=0.001) is False
