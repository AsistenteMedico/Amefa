import os
import threading
import logging
import hashlib
import json
import time
from pathlib import Path

_log = logging.getLogger(__name__)

_RAG_LOCK = threading.Lock()
_RAG_DOCS: tuple[dict[str, str], ...] = (
    {
        "id": "symptoms_1",
        "type": "symptoms",
        "source": "CDC - When to Seek Medical Care",
        "text": "Dolor de pecho, disnea intensa, confusion o perdida de conciencia requieren urgencias inmediatas.",
    },
    {
        "id": "symptoms_2",
        "type": "symptoms",
        "source": "WHO - Primary care symptom guidance",
        "text": "Fiebre persistente mayor de 38.5 con deterioro general amerita valoracion medica presencial temprana.",
    },
    {
        "id": "medication_1",
        "type": "medication",
        "source": "NIH DailyMed - Drug Label Information",
        "text": "Verificar nombre comercial y principio activo antes de administrar un medicamento. Revisar contraindicaciones y dosis por edad.",
    },
    {
        "id": "medication_2",
        "type": "medication",
        "source": "FDA - Safe Use of Medicines",
        "text": "No combinar medicamentos sin revisar interacciones. Ante alergia medicamentosa previa se requiere supervision profesional.",
    },
    {
        "id": "skin_1",
        "type": "skin",
        "source": "AAD - Skin conditions basic triage guidance",
        "text": "Lesiones con enrojecimiento progresivo, calor local y dolor importante pueden sugerir infeccion y requieren revision medica.",
    },
    {
        "id": "general_1",
        "type": "general",
        "source": "WHO - General health guidance",
        "text": "Las recomendaciones remotas son orientativas y no reemplazan evaluacion clinica presencial cuando existen signos de alarma.",
    },
    {
        "id": "symptoms_3",
        "type": "symptoms",
        "source": "Mayo Clinic - Respiratory infection guidance",
        "text": "Dificultad respiratoria progresiva, saturacion baja o dolor toracico asociado a fiebre requieren evaluacion inmediata.",
    },
    {
        "id": "symptoms_4",
        "type": "symptoms",
        "source": "NHS - Red flag symptoms",
        "text": "Debilidad focal subita, alteracion del lenguaje o asimetria facial son signos de alarma neurologica y requieren atencion urgente.",
    },
    {
        "id": "medication_3",
        "type": "medication",
        "source": "WHO - Medication safety",
        "text": "Confirmar dosis, via y frecuencia antes de cada toma reduce errores de medicacion, especialmente en personas mayores.",
    },
    {
        "id": "medication_4",
        "type": "medication",
        "source": "CDC - Antibiotic use",
        "text": "No iniciar ni suspender antibioticos sin evaluacion medica, ya que el uso inadecuado aumenta resistencia bacteriana.",
    },
    {
        "id": "skin_2",
        "type": "skin",
        "source": "AAD - Wound and rash red flags",
        "text": "Erupcion con fiebre, ampollas extensas o compromiso de mucosas requiere valoracion presencial prioritaria.",
    },
    {
        "id": "skin_3",
        "type": "skin",
        "source": "NICE - Skin infection triage",
        "text": "Aumento rapido del area enrojecida o dolor desproporcionado son criterios de posible infeccion complicada.",
    },
    {
        "id": "document_1",
        "type": "general",
        "source": "ISMP - Prescription safety",
        "text": "Cuando una receta es ilegible o incompleta se debe confirmar con profesional sanitario antes de administrar el medicamento.",
    },
    {
        "id": "general_2",
        "type": "general",
        "source": "PAHO - Telehealth best practices",
        "text": "Registrar inicio y evolucion de sintomas con fecha y hora mejora la continuidad asistencial durante consultas remotas.",
    },
    {
        "id": "general_3",
        "type": "general",
        "source": "WHO - Patient safety",
        "text": "Ante empeoramiento clinico rapido o dudas diagnosticas persistentes se recomienda derivacion a evaluacion presencial.",
    },
)
_RAG_STATE: dict[str, object] = {
    "ready": False,
    "docs": (),
    "index": None,
    "embedder": None,
    "dim": 0,
}


def preload_rag_index() -> None:
    if os.getenv("AI_RAG_ENABLED", "true").lower() != "true":
        return
    if not _check_rag_dependencies_available():
        return
    _ensure_rag_ready()


def _check_rag_dependencies_available() -> bool:
    """Verify RAG runtime dependencies (faiss, fastembed) are importable.

    These packages live in backend/requirements-optional.txt because they pull
    large transitive dependencies. When missing, the backend still serves RAG
    queries via a lexical fallback in retrieve_context(); this check only
    short-circuits the FAISS preload to avoid noisy stack traces in logs.
    """
    try:
        import faiss  # noqa: F401
        from fastembed import TextEmbedding  # noqa: F401
        return True
    except ImportError:
        _log.warning(
            "RAG: AI_RAG_ENABLED=true pero faltan 'faiss-cpu' o 'fastembed'. "
            "Instala dependencias opcionales con: pip install -r backend/requirements-optional.txt. "
            "El backend continuara y respondera con busqueda lexical (sin embeddings)."
        )
        return False


def retrieve_context(query_type: str, query_text: str, top_k: int = 3) -> dict[str, object]:
    """Retrieve the most relevant context chunks for a consult query.

    FAISS is preferred when the embedding runtime is ready; otherwise the
    function falls back to a lexical ranking over the bundled corpus.
    """
    docs = _get_rag_docs()
    if not docs:
        return {"chunks": [], "citations": []}

    if os.getenv("AI_RAG_ENABLED", "true").lower() == "true" and _ensure_rag_ready():
        rag_hits = _retrieve_with_faiss(query_text, top_k)
        if rag_hits:
            citations = [hit["source"] for hit in rag_hits]
            return {"chunks": rag_hits, "citations": citations}

    lowered_tokens = set(query_text.lower().split())
    scored: list[tuple[int, dict[str, str]]] = []
    for doc in docs:
        if query_type != "general" and doc["type"] not in {query_type, "general"}:
            continue
        doc_lower = doc["text"].lower()
        score = sum(1 for token in lowered_tokens if token in doc_lower)
        scored.append((score, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    selected = [item[1] for item in scored[:top_k]]
    if not selected:
        selected = docs[:top_k]
    chunks = [
        {
            "source": doc["source"],
            "type": doc["type"],
            "text": doc["text"],
            "score": 0.3,
        }
        for doc in selected
    ]
    return {"chunks": chunks, "citations": [doc["source"] for doc in selected]}


def summarize_context(query_type: str, transcript: str, ocr_text: str, rag_chunks: list[dict[str, object]]) -> str:
    """Build a short context summary that will be sent to the LLM layer."""
    pieces: list[str] = []
    if transcript:
        pieces.append(f"Transcripcion: {transcript}")
    if ocr_text:
        pieces.append(f"Texto identificado: {ocr_text}")
    if rag_chunks:
        pieces.append("Evidencia: " + " | ".join(str(chunk["text"]) for chunk in rag_chunks[:2]))

    if not pieces:
        pieces.append("No hay suficiente contenido para un analisis clinico detallado.")

    prefix = {
        "symptoms": "Analisis orientativo de sintomas",
        "medication": "Analisis orientativo sobre medicamento",
        "skin": "Analisis orientativo de lesion o piel",
        "document": "Analisis orientativo de documento medico",
        "general": "Analisis orientativo general",
    }.get(query_type, "Analisis orientativo general")
    return f"{prefix}. " + " ".join(pieces)


def _ensure_rag_ready() -> bool:
    """Lazily initialize the embedding runtime and FAISS index exactly once."""
    with _RAG_LOCK:
        if _RAG_STATE["ready"]:
            return True

        try:
            docs = _get_rag_docs()
            if _try_load_faiss_index(docs):
                return True

            build_lock_fd = _acquire_rag_build_lock()
            if build_lock_fd is None:
                if _wait_for_rag_index(docs):
                    return True
                _log.warning("RAG: timeout esperando a que otra replica publique el indice")
                return False

            try:
                if _try_load_faiss_index(docs):
                    return True

                import faiss
                import numpy as np
                from fastembed import TextEmbedding

                model_name = os.getenv("AI_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
                embedder = TextEmbedding(model_name=model_name)
                corpus = [doc["text"] for doc in docs]
                vectors = list(embedder.embed(corpus))
                if not vectors:
                    return False

                matrix = np.vstack(vectors).astype("float32")
                dim = matrix.shape[1]
                index = faiss.IndexFlatIP(dim)
                faiss.normalize_L2(matrix)
                index.add(matrix)

                _RAG_STATE["docs"] = docs
                _save_faiss_index(index, dim, docs)
                _RAG_STATE["index"] = index
                _RAG_STATE["embedder"] = embedder
                _RAG_STATE["dim"] = dim
                _RAG_STATE["ready"] = True
                return True
            finally:
                _release_rag_build_lock(build_lock_fd)
        except Exception as exc:
            _log.warning("RAG initialization failed: %s", exc, exc_info=True)
            return False


def _wait_for_rag_index(
    docs: tuple,
    *,
    timeout_seconds: float = 10.0,
    poll_interval_seconds: float = 0.2,
) -> bool:
    deadline = time.monotonic() + max(0.0, timeout_seconds)
    while time.monotonic() <= deadline:
        if _try_load_faiss_index(docs):
            return True
        time.sleep(max(0.0, poll_interval_seconds))
    return False


def _rag_build_lock_path() -> Path:
    idx_path, _ = _rag_index_paths()
    return idx_path.with_suffix(".build.lock")


def _acquire_rag_build_lock() -> int | None:
    lock_path = _rag_build_lock_path()
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        lock_fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return None

    with os.fdopen(lock_fd, "w", encoding="utf-8", closefd=False) as lock_file:
        lock_file.write(str(os.getpid()))
    return lock_fd


def _release_rag_build_lock(lock_fd: int | None) -> None:
    if lock_fd is None:
        return

    try:
        os.close(lock_fd)
    finally:
        _rag_build_lock_path().unlink(missing_ok=True)


def _get_rag_runtime_snapshot() -> tuple[list[dict[str, str]], object | None, object | None]:
    """Return an immutable view of runtime objects to avoid partial reads across threads."""
    with _RAG_LOCK:
        raw_docs = _RAG_STATE["docs"]
        if isinstance(raw_docs, (list, tuple)):
            docs = list(raw_docs)
        else:
            docs = []
        index = _RAG_STATE["index"]
        embedder = _RAG_STATE["embedder"]
    return docs, index, embedder


def _retrieve_with_faiss(query_text: str, top_k: int) -> list[dict[str, object]]:
    try:
        import faiss
        import numpy as np

        docs, index, embedder = _get_rag_runtime_snapshot()
        if not docs or index is None or embedder is None:
            return []

        query_vector = next(iter(embedder.embed([query_text])), None)
        if query_vector is None:
            return []

        q = np.array(query_vector, dtype="float32").reshape(1, -1)
        faiss.normalize_L2(q)
        scores, indices = index.search(q, top_k)

        hits: list[dict[str, object]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(docs):
                continue
            doc = docs[idx]
            hits.append(
                {
                    "source": doc["source"],
                    "type": doc["type"],
                    "text": doc["text"],
                    "score": round(float(score), 4),
                }
            )
        return hits
    except Exception as exc:
        _log.warning("RAG retrieval failed: %s", exc, exc_info=True)
        return []


def _get_rag_docs() -> tuple[dict[str, str], ...]:
    return _load_docs_from_disk()


def _load_docs_from_disk() -> tuple[dict[str, str], ...]:
    """Carga corpus RAG desde JSONL en disco. Fallback al corpus embebido."""
    path_str = os.getenv("RAG_DOCS_PATH", "")
    if not path_str:
        default = Path(__file__).parent.parent.parent / "data" / "rag" / "clinical_corpus.jsonl"
        if default.exists():
            path_str = str(default)
    if path_str:
        path = Path(path_str)
        if path.exists():
            try:
                docs = tuple(
                    json.loads(line)
                    for line in path.read_text(encoding="utf-8").splitlines()
                    if line.strip()
                )
                if docs:
                    _log.info("RAG: %d docs cargados desde %s", len(docs), path)
                    return docs
            except Exception as exc:
                _log.warning("RAG: error cargando docs desde disco, usando corpus embebido: %s", exc)
    return _RAG_DOCS


# ── FAISS index persistence ────────────────────────────────────────────────────

def _rag_index_paths() -> tuple[Path, Path]:
    base = os.getenv("RAG_INDEX_PATH", "/tmp/ameba_rag_faiss")
    p = Path(base)
    return p.with_suffix(".faiss"), p.with_suffix(".meta.json")


def _corpus_hash(docs: tuple) -> str:
    content = "|".join(doc.get("text", "") for doc in docs)
    return hashlib.md5(content.encode()).hexdigest()[:16]


def _try_load_faiss_index(docs: tuple) -> bool:
    """Intenta restaurar el índice FAISS desde disco. True si fue exitoso."""
    idx_path, meta_path = _rag_index_paths()
    if not idx_path.exists() or not meta_path.exists():
        return False
    try:
        import faiss  # type: ignore[import-untyped]
        from fastembed import TextEmbedding  # type: ignore[import-untyped]

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if meta.get("hash") != _corpus_hash(docs):
            _log.info("RAG: corpus modificado, reconstruyendo índice")
            return False
        index = faiss.read_index(str(idx_path))
        model_name = os.getenv("AI_EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
        embedder = TextEmbedding(model_name=model_name)
        _RAG_STATE["docs"] = docs
        _RAG_STATE["index"] = index
        _RAG_STATE["embedder"] = embedder
        _RAG_STATE["dim"] = meta["dim"]
        _RAG_STATE["ready"] = True
        _log.info("RAG: índice restaurado desde disco (%d docs)", len(docs))
        return True
    except Exception as exc:
        _log.warning("RAG: no se pudo restaurar índice desde disco: %s", exc)
        return False


def _save_faiss_index(index: object, dim: int, docs: tuple) -> None:
    idx_path, meta_path = _rag_index_paths()
    try:
        import faiss  # type: ignore[import-untyped]

        idx_path.parent.mkdir(parents=True, exist_ok=True)
        faiss.write_index(index, str(idx_path))  # type: ignore[arg-type]
        meta_path.write_text(
            json.dumps({"dim": dim, "hash": _corpus_hash(docs)}),
            encoding="utf-8",
        )
        _log.info("RAG: índice guardado en disco en %s", idx_path)
    except Exception as exc:
        _log.warning("RAG: no se pudo guardar índice en disco: %s", exc)
