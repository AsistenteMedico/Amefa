import sys
import types

import pytest

from backend.app.utils.backends.redis_backend import RedisStorageBackend


class _FakeRedisClient:
    def __init__(self) -> None:
        self.ping_calls = 0
        self.setex_calls: list[tuple[str, int, str]] = []
        self.get_calls: list[str] = []

    def ping(self) -> None:
        self.ping_calls += 1

    def setex(self, key: str, ttl: int, payload: str) -> None:
        self.setex_calls.append((key, ttl, payload))

    def get(self, key: str) -> str | None:
        self.get_calls.append(key)
        return None

    def close(self) -> None:
        return None


def _clear_redis_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "REDIS_URL",
        "REDIS_SENTINEL_MASTER_NAME",
        "REDIS_SENTINEL_NODES",
        "REDIS_SENTINEL_DB",
        "REDIS_USERNAME",
        "REDIS_PASSWORD",
        "REDIS_SENTINEL_USERNAME",
        "REDIS_SENTINEL_PASSWORD",
        "REDIS_SOCKET_CONNECT_TIMEOUT_SECONDS",
        "REDIS_SOCKET_TIMEOUT_SECONDS",
        "STORAGE_REDIS_TTL_SECONDS",
    ):
        monkeypatch.delenv(name, raising=False)


def test_redis_storage_backend_from_env_uses_direct_url(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_redis_env(monkeypatch)
    fake_client = _FakeRedisClient()
    calls: list[tuple[str, dict[str, object]]] = []

    fake_redis = types.ModuleType("redis")

    def _from_url(url: str, **kwargs: object) -> _FakeRedisClient:
        calls.append((url, kwargs))
        return fake_client

    fake_redis.from_url = _from_url  # type: ignore[attr-defined]
    fake_redis.sentinel = types.SimpleNamespace(Sentinel=None)
    monkeypatch.setitem(sys.modules, "redis", fake_redis)
    monkeypatch.setenv("REDIS_URL", "redis://cache.internal:6380/2")

    backend = RedisStorageBackend.from_env()

    assert isinstance(backend, RedisStorageBackend)
    assert fake_client.ping_calls == 1
    assert calls == [
        (
            "redis://cache.internal:6380/2",
            {
                "decode_responses": True,
                "socket_connect_timeout": 5.0,
                "socket_timeout": 5.0,
            },
        )
    ]


def test_redis_storage_backend_from_env_uses_sentinel(monkeypatch: pytest.MonkeyPatch) -> None:
    _clear_redis_env(monkeypatch)
    fake_client = _FakeRedisClient()
    sentinel_init_calls: list[tuple[list[tuple[str, int]], dict[str, object]]] = []
    master_for_calls: list[tuple[str, dict[str, object]]] = []

    class _FakeSentinel:
        def __init__(self, nodes: list[tuple[str, int]], sentinel_kwargs: dict[str, object]) -> None:
            sentinel_init_calls.append((nodes, sentinel_kwargs))

        def master_for(self, master_name: str, **kwargs: object) -> _FakeRedisClient:
            master_for_calls.append((master_name, kwargs))
            return fake_client

    fake_redis = types.ModuleType("redis")
    fake_redis.from_url = lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("direct mode no esperado"))  # type: ignore[attr-defined]
    fake_redis.sentinel = types.SimpleNamespace(Sentinel=_FakeSentinel)
    monkeypatch.setitem(sys.modules, "redis", fake_redis)
    monkeypatch.setenv("REDIS_URL", "redis://redis-master:6379/4")
    monkeypatch.setenv("REDIS_SENTINEL_MASTER_NAME", "ameba-redis")
    monkeypatch.setenv(
        "REDIS_SENTINEL_NODES",
        "redis-sentinel-1:26379, redis-sentinel-2:26379,redis-sentinel-3:26379",
    )
    monkeypatch.setenv("REDIS_PASSWORD", "storage-secret")
    monkeypatch.setenv("REDIS_SENTINEL_PASSWORD", "sentinel-secret")

    backend = RedisStorageBackend.from_env()

    assert isinstance(backend, RedisStorageBackend)
    assert fake_client.ping_calls == 1
    assert sentinel_init_calls == [
        (
            [
                ("redis-sentinel-1", 26379),
                ("redis-sentinel-2", 26379),
                ("redis-sentinel-3", 26379),
            ],
            {
                "socket_connect_timeout": 5.0,
                "socket_timeout": 5.0,
                "password": "sentinel-secret",
            },
        )
    ]
    assert master_for_calls == [
        (
            "ameba-redis",
            {
                "db": 4,
                "decode_responses": True,
                "socket_connect_timeout": 5.0,
                "socket_timeout": 5.0,
                "password": "storage-secret",
            },
        )
    ]


def test_redis_storage_backend_from_env_rejects_partial_sentinel_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_redis_env(monkeypatch)
    fake_redis = types.ModuleType("redis")
    fake_redis.from_url = lambda *args, **kwargs: None  # type: ignore[attr-defined]
    fake_redis.sentinel = types.SimpleNamespace(Sentinel=None)
    monkeypatch.setitem(sys.modules, "redis", fake_redis)
    monkeypatch.setenv("REDIS_SENTINEL_MASTER_NAME", "ameba-redis")

    with pytest.raises(ValueError, match="deben definirse juntos"):
        RedisStorageBackend.from_env()


def test_store_record_reconnects_after_readonly_failover() -> None:
    class _ReadOnlyClient(_FakeRedisClient):
        def setex(self, key: str, ttl: int, payload: str) -> None:
            raise Exception("You can't write against a read only replica.")

    first = _ReadOnlyClient()
    second = _FakeRedisClient()
    calls = {"count": 0}

    def _factory() -> tuple[_FakeRedisClient, str]:
        calls["count"] += 1
        return second, "sentinel:ameba-redis via redis-sentinel-1:26379"

    backend = RedisStorageBackend(
        client=first,
        ttl_seconds=123,
        client_factory=_factory,
        target_description="sentinel:ameba-redis via redis-sentinel-1:26379",
    )

    backend.store_record("consult", "abc123", {"status": "ok"})

    assert calls["count"] == 1
    assert second.ping_calls == 1
    assert second.setex_calls == [
        (
            "ameba:storage:consult:abc123",
            123,
            '{"status": "ok"}',
        )
    ]