#!/usr/bin/env bash
# startup_check.sh — Preflight checks for first backend startup.
# Usage: bash scripts/startup_check.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="$PROJECT_ROOT/.env"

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

has_command() {
    command -v "$1" >/dev/null 2>&1
}

get_env_value() {
    local key="$1"
    if [[ ! -f "$ENV_FILE" ]]; then
        echo ""
        return
    fi
    # Read KEY=value from first non-comment match.
    awk -F'=' -v k="$key" '
        $0 !~ /^[[:space:]]*#/ && $1 == k {
            v = substr($0, index($0, "=") + 1)
            gsub(/^[[:space:]]+|[[:space:]]+$/, "", v)
            print v
            exit
        }
    ' "$ENV_FILE"
}

check_command() {
    local cmd="$1"
    local version_cmd="$2"
    if has_command "$cmd"; then
        if eval "$version_cmd" >/dev/null 2>&1; then
            pass "$cmd instalado y funcional"
        else
            fail "$cmd instalado pero no funcional con: $version_cmd"
        fi
    else
        fail "$cmd no esta instalado"
    fi
}

echo "[startup_check] Verificando prerrequisitos en: $PROJECT_ROOT"

echo ""
echo "== 1) Prerrequisitos =="
check_command "docker" "docker --version"
if has_command "docker"; then
    if docker compose version >/dev/null 2>&1; then
        pass "docker compose funcional"
    else
        fail "docker compose no funciona"
    fi
fi
check_command "git" "git --version"

if has_command "curl"; then
    if curl -sS --head --max-time 5 https://github.com >/dev/null 2>&1; then
        pass "conexion a internet detectada (github.com)"
    else
        warn "sin conexion a internet o conexion bloqueada; puede fallar primer arranque"
    fi
else
    warn "curl no disponible; no se pudo comprobar internet"
fi

if has_command "df"; then
    avail_kb=$(df -Pk "$PROJECT_ROOT" | awk 'NR==2 {print $4}')
    required_kb=$((10 * 1024 * 1024))
    if [[ -n "$avail_kb" ]] && [[ "$avail_kb" -ge "$required_kb" ]]; then
        pass "espacio libre suficiente (>= 10 GB)"
    else
        warn "espacio libre menor a 10 GB; el build inicial puede fallar"
    fi
else
    warn "comando df no disponible; no se pudo validar espacio libre"
fi

echo ""
echo "== 2) Archivo .env =="
if [[ -f "$ENV_FILE" ]]; then
    pass ".env existe en la raiz"
else
    echo ""
    echo "===================================================="
    echo "[FAIL FATAL] .env no existe en: $ENV_FILE"
    echo ""
    echo "  El stack NO puede arrancar sin este fichero."
    echo "  Solucion: cp .env.example .env"
    echo "  Luego edita .env y rellena JWT_SECRET, JWT_PREVIOUS_SECRET"
    echo "  y CORS_ALLOWED_ORIGINS con valores reales."
    echo "===================================================="
    exit 1
fi

echo ""
echo "== 3) Variables minimas obligatorias =="
if [[ -f "$ENV_FILE" ]]; then
    jwt_secret="$(get_env_value JWT_SECRET)"
    jwt_prev_secret="$(get_env_value JWT_PREVIOUS_SECRET)"
    cors_origins="$(get_env_value CORS_ALLOWED_ORIGINS)"
    app_env="$(get_env_value APP_ENV)"

    if [[ -n "$jwt_secret" && "$jwt_secret" != "CHANGE_ME_SECRET" ]]; then
        pass "JWT_SECRET definido"
    else
        fail "JWT_SECRET vacio o en valor por defecto inseguro"
    fi

    if [[ -n "$jwt_prev_secret" && "$jwt_prev_secret" != "CHANGE_ME_PREVIOUS_SECRET" ]]; then
        pass "JWT_PREVIOUS_SECRET definido"
    else
        fail "JWT_PREVIOUS_SECRET vacio o en valor por defecto inseguro"
    fi

    if [[ -n "$cors_origins" ]]; then
        pass "CORS_ALLOWED_ORIGINS definido"
    else
        fail "CORS_ALLOWED_ORIGINS vacio"
    fi

    if [[ "$app_env" == "production" ]]; then
        pass "APP_ENV=production"
    elif [[ -n "$app_env" ]]; then
        warn "APP_ENV=$app_env (no es production)"
    else
        fail "APP_ENV no definido"
    fi
fi

echo ""
echo "== 4) Modo simplificado para primer arranque =="
otel_enabled="$(get_env_value OTEL_ENABLED)"
ai_llm_enabled="$(get_env_value AI_LLM_ENABLED)"
ai_tts_enabled="$(get_env_value AI_TTS_ENABLED)"
ai_preload_models="$(get_env_value AI_PRELOAD_MODELS)"

[[ "$otel_enabled" == "false" ]] && pass "OTEL_ENABLED=false" || warn "OTEL_ENABLED recomendado: false para primer arranque"
[[ "$ai_llm_enabled" == "false" ]] && pass "AI_LLM_ENABLED=false" || warn "AI_LLM_ENABLED recomendado: false para primer arranque"
[[ "$ai_tts_enabled" == "false" ]] && pass "AI_TTS_ENABLED=false" || warn "AI_TTS_ENABLED recomendado: false para primer arranque"
[[ "$ai_preload_models" == "false" ]] && pass "AI_PRELOAD_MODELS=false" || warn "AI_PRELOAD_MODELS recomendado: false para primer arranque"

echo ""
echo "== Resumen preflight =="
echo "PASS: $PASS_COUNT  WARN: $WARN_COUNT  FAIL: $FAIL_COUNT"

if [[ "$FAIL_COUNT" -gt 0 ]]; then
    echo ""
    echo "===================================================="
    echo "[startup_check] FALLA: corrige todos los FAIL antes de continuar."
    echo "  Vuelve a ejecutar: bash scripts/startup_check.sh"
    echo "===================================================="
    exit 1
fi

echo ""
echo "== 5) Healthcheck post-arranque (opcional) =="
BACKEND_URL="${BACKEND_URL:-http://localhost:8000}"
if [[ "${CHECK_HEALTH:-false}" == "true" ]] || [[ "${1:-}" == "--health" ]]; then
    if has_command "curl"; then
        echo "[startup_check] Esperando a que el backend quede healthy en $BACKEND_URL/health ..."
        MAX_WAIT=60
        elapsed=0
        http_status=""
        while [[ "$elapsed" -lt "$MAX_WAIT" ]]; do
            http_status=$(curl -s -o /dev/null -w "%{http_code}" --max-time 3 "$BACKEND_URL/health" 2>/dev/null || true)
            if [[ "$http_status" == "200" ]]; then
                break
            fi
            sleep 3
            elapsed=$((elapsed + 3))
        done
        if [[ "$http_status" == "200" ]]; then
            pass "backend healthy en $BACKEND_URL/health"
        else
            echo ""
            echo "===================================================="
            echo "[FAIL FATAL] El backend NO quedo healthy despues de ${MAX_WAIT}s."
            echo "  Ultimo estado HTTP: ${http_status:-sin respuesta}"
            echo "  Revisa los logs: docker compose logs backend --tail=50"
            echo "===================================================="
            exit 1
        fi
    else
        warn "curl no disponible; no se pudo verificar /health"
    fi
else
    echo "  (omitido; pasa --health o define CHECK_HEALTH=true para activar)"
fi

echo ""
echo "===================================================="
echo "[startup_check] LISTO. Ejecuta:"
echo "  bash scripts/run_backend.sh up"
echo "  o doble clic en scripts/run_backend.bat (Windows)"
echo "===================================================="
