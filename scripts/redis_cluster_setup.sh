#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="${COMPOSE_FILE:-$PROJECT_ROOT/docker-compose.prod.yml}"
MASTER_NAME="${REDIS_MASTER_NAME:-ameba-redis}"
SERVICES=(
    redis-master
    redis-replica-1
    redis-replica-2
    redis-sentinel-1
    redis-sentinel-2
    redis-sentinel-3
)

if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: docker no esta disponible en PATH" >&2
    exit 1
fi

compose() {
    docker compose -f "$COMPOSE_FILE" "$@"
}

redis_exec() {
    local service="$1"
    local port="$2"
    shift 2
    compose exec -T "$service" sh -lc '
        port="$1"
        shift
        if [ -n "$REDIS_PASSWORD" ]; then
            redis-cli -p "$port" -a "$REDIS_PASSWORD" "$@"
        else
            redis-cli -p "$port" "$@"
        fi
    ' sh "$port" "$@"
}

sentinel_exec() {
    local service="$1"
    shift
    compose exec -T "$service" sh -lc '
        if [ -n "$REDIS_SENTINEL_PASSWORD" ]; then
            redis-cli -p 26379 -a "$REDIS_SENTINEL_PASSWORD" "$@"
        else
            redis-cli -p 26379 "$@"
        fi
    ' sh "$@"
}

wait_for_redis_ping() {
    local service="$1"
    local port="$2"
    local attempt
    for attempt in {1..30}; do
        if redis_exec "$service" "$port" ping >/dev/null 2>&1; then
            echo "[redis-ha] $service responde a PING"
            return 0
        fi
        sleep 2
    done
    echo "ERROR: $service no respondio a tiempo" >&2
    return 1
}

wait_for_master_resolution() {
    local attempt
    for attempt in {1..30}; do
        if sentinel_exec redis-sentinel-1 SENTINEL get-master-addr-by-name "$MASTER_NAME" | grep -q .; then
            echo "[redis-ha] Sentinel resolvio el master '$MASTER_NAME'"
            return 0
        fi
        sleep 2
    done
    echo "ERROR: Sentinel no resolvio el master '$MASTER_NAME'" >&2
    return 1
}

echo "[redis-ha] levantando topologia Redis HA en $COMPOSE_FILE"
compose up -d "${SERVICES[@]}"

wait_for_redis_ping redis-master 6379
wait_for_redis_ping redis-replica-1 6379
wait_for_redis_ping redis-replica-2 6379
wait_for_redis_ping redis-sentinel-1 26379
wait_for_redis_ping redis-sentinel-2 26379
wait_for_redis_ping redis-sentinel-3 26379
wait_for_master_resolution

echo
echo "[redis-ha] master actual segun Sentinel:"
sentinel_exec redis-sentinel-1 SENTINEL get-master-addr-by-name "$MASTER_NAME"

echo
echo "[redis-ha] replicas vistas por Sentinel:"
sentinel_exec redis-sentinel-1 SENTINEL replicas "$MASTER_NAME"

echo
echo "[redis-ha] topologia lista. Puedes arrancar el backend con:"
echo "  docker compose -f $COMPOSE_FILE up -d backend nginx"