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
