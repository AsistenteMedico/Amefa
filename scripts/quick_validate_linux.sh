#!/usr/bin/env bash
# quick_validate_linux.sh - Quick validation for Linux deployments.
# Usage:
#   bash scripts/quick_validate_linux.sh
#   bash scripts/quick_validate_linux.sh --with-start

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="$PROJECT_ROOT/docker-compose.prod.yml"
ENV_FILE="$PROJECT_ROOT/.env"
WITH_START="${1:-}"

PASS_COUNT=0
WARN_COUNT=0
FAIL_COUNT=0

pass() {
    echo "[PASS] $1"
    PASS_COUNT=$((PASS_COUNT + 1))
}

warn() {
    echo "[WARN] $1"
    WARN_COUNT=$((WARN_COUNT + 1))
}

fail() {
    echo "[FAIL] $1"
    FAIL_COUNT=$((FAIL_COUNT + 1))
}

next_step() {
    local key="$1"
    case "$key" in
        docker_missing)
            echo "  - Accion: instala Docker Engine/Desktop y vuelve a ejecutar este script."
            ;;
        docker_compose_missing)
            echo "  - Accion: instala o habilita Docker Compose v2 (docker compose version)."
            ;;
        env_missing)
            echo "  - Accion: cp .env.example .env y completa JWT_SECRET/JWT_PREVIOUS_SECRET."
            ;;
        start_failed)
            echo "  - Accion: revisa logs con: bash scripts/run_backend.sh logs"
            ;;
        health_failed)
            echo "  - Accion: confirma backend healthy con: docker compose -f docker-compose.prod.yml ps"
            ;;
        auth_failed)
            echo "  - Accion: valida JWT_SECRET y JWT_PREVIOUS_SECRET en .env; luego reinicia stack."
            ;;
        root_failed)
            echo "  - Accion: revisa nginx y backend en docker compose ps y logs."
            ;;
        metrics_failed)
            echo "  - Accion: revisa logs de backend; /metrics debe exponer texto Prometheus."
            ;;
    esac
}

require_cmd() {
    local cmd="$1"
    command -v "$cmd" >/dev/null 2>&1
}

echo "[quick-validate] Proyecto: $PROJECT_ROOT"

if require_cmd docker; then
    pass "comando docker disponible"
else
    fail "Comando requerido no encontrado: docker"
    next_step docker_missing
fi

if require_cmd curl; then
    pass "comando curl disponible"
else
    fail "Comando requerido no encontrado: curl"
fi

if command -v docker >/dev/null 2>&1 && docker --version >/dev/null 2>&1; then
    pass "docker funcional"
else
    fail "docker no funcional"
    next_step docker_missing
fi

if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    pass "docker compose funcional"
else
    fail "docker compose no funcional"
    next_step docker_compose_missing
fi

if [[ -f "$ENV_FILE" ]]; then
    pass ".env presente"
else
    fail ".env no existe en la raiz"
    next_step env_missing
fi

if [[ "$WITH_START" == "--with-start" ]]; then
    echo "[quick-validate] Iniciando stack..."
    if bash "$SCRIPT_DIR/run_backend.sh" up; then
        pass "arranque de stack completado"
    else
        fail "no se pudo iniciar el stack"
        next_step start_failed
    fi
fi

echo "[quick-validate] Estado de contenedores"
if command -v docker >/dev/null 2>&1; then
    docker compose -f "$COMPOSE_FILE" ps || warn "no se pudo obtener estado de contenedores"
fi

HEALTH_BODY="$(curl -sk https://localhost/health || true)"
if [[ "$HEALTH_BODY" == '{"status":"ok"}' ]]; then
    pass "/health OK"
else
    fail "/health no devolvio {\"status\":\"ok\"}"
    next_step health_failed
fi

AUTH_BODY="$(curl -sk -X POST https://localhost/auth/token -H 'Content-Type: application/json' -d '{"subject":"device-test"}' || true)"
if echo "$AUTH_BODY" | grep -q 'access_token'; then
    pass "/auth/token OK"
else
    fail "/auth/token no devolvio access_token"
    next_step auth_failed
fi

ROOT_BODY="$(curl -sk https://localhost/ || true)"
if [[ -n "$ROOT_BODY" ]]; then
    pass "/ responde"
else
    fail "/ sin respuesta"
    next_step root_failed
fi

METRICS_STATUS="$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/metrics || true)"
if [[ "$METRICS_STATUS" == "401" ]]; then
    pass "/metrics protegido externamente"
else
    fail "/metrics deberia requerir autenticacion (status=$METRICS_STATUS)"
    next_step metrics_failed
fi

INTERNAL_METRICS_STATUS="$(curl -sk -o /dev/null -w '%{http_code}' https://localhost/metrics/internal || true)"
if [[ "$INTERNAL_METRICS_STATUS" == "404" ]]; then
    pass "/metrics/internal bloqueado externamente"
else
    fail "/metrics/internal no deberia exponerse externamente (status=$INTERNAL_METRICS_STATUS)"
    next_step metrics_internal_failed
fi

echo ""
echo "[quick-validate] Resumen"
echo "  PASS: $PASS_COUNT"
echo "  WARN: $WARN_COUNT"
echo "  FAIL: $FAIL_COUNT"

if [[ "$FAIL_COUNT" -gt 0 ]]; then
    echo "[quick-validate] Estado final: ROJO"
    exit 1
fi

if [[ "$WARN_COUNT" -gt 0 ]]; then
    echo "[quick-validate] Estado final: AMARILLO"
    exit 0
fi

echo "[quick-validate] Estado final: VERDE"
