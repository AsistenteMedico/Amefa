from pathlib import Path

from backend.app.utils import storage


def test_storage_persist_write_error_does_not_raise(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("STORAGE_PERSIST", "true")
    monkeypatch.setattr(storage, "_storage_dir", lambda: tmp_path)

    def _raise_write_error(self: Path, *_args, **_kwargs):
        raise OSError("read-only filesystem")

    monkeypatch.setattr(Path, "write_text", _raise_write_error)

    storage.store_record("audio", "rec-1", {"k": "v"})
    # Debe quedar en memoria aunque falle la persistencia a disco.
    assert storage.get_record("audio", "rec-1") == {"k": "v"}