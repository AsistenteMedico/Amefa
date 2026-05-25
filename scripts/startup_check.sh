#!/usr/bin/env bash
# startup_check.sh — Preflight checks for first backend startup.
# Usage:
#   bash scripts/startup_check.sh
#   bash scripts/startup_check.sh --health-backend
#   bash scripts/startup_check.sh --health-public
#   bash scripts/startup_check.sh --health-all
# Legacy:
#   bash scripts/startup_check.sh --health    # equivale a --health-backend

set -euo pipefail

script_source="${BASH_SOURCE[0]}"
script_parent="${script_source%/*}"
if [[ "$script_parent" == "$script_source" ]]; then
    script_parent="."
fi
SCRIPT_DIR="$(cd "$script_parent" && pwd)"
PROJECT_ROOT="${SCRIPT_DIR%/*}"
ENV_FILE="$PROJECT_ROOT/.env"

PASS_COUNT=0
WARN_COUNT=0
FAIL_COUNT=0
CURL_CMD="${STARTUP_CHECK_CURL_CMD:-}"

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
    if [[ "$1" == "curl" && -n "$CURL_CMD" ]]; then
        [[ -x "$CURL_CMD" ]]
        return
    fi
    command -v "$1" >/dev/null 2>&1
}

run_curl() {
    if [[ -n "$CURL_CMD" ]]; then
        "$CURL_CMD" "$@"
    else
        curl "$@"
    fi
}

trim_whitespace() {
    local value="$1"
    value="${value#"${value%%[![:space:]]*}"}"
    value="${value%"${value##*[![:space:]]}"}"
    printf '%s' "$value"
}

pause_seconds() {
    local seconds="$1"
    if [[ "$seconds" -le 0 ]]; then
        return
    fi

    if command -v sleep >/dev/null 2>&1; then
        sleep "$seconds"
        return
    fi

    read -r -t "$seconds" _unused || true
}

get_env_value() {
    local key="$1"
    if [[ ! -f "$ENV_FILE" ]]; then
        echo ""
        return
    fi

    local line=""
    local current_key=""
    local value=""
    while IFS= read -r line || [[ -n "$line" ]]; do
        current_key="$(trim_whitespace "${line%%=*}")"
        if [[ -z "$current_key" || "$current_key" == \#* || "$line" != *"="* ]]; then
            continue
        fi
        if [[ "$current_key" == "$key" ]]; then
            value="${line#*=}"
            trim_whitespace "$value"
            return
        fi
    done < "$ENV_FILE"

    echo ""
}

disk_available_kb() {
    local df_output=""
    local line=""
    local filesystem=""
    local blocks=""
    local used=""
    local available=""
    local capacity=""
    local mountpoint=""

    df_output="$(df -Pk "$PROJECT_ROOT" 2>/dev/null || true)"
    while IFS= read -r line || [[ -n "$line" ]]; do
        [[ -z "$line" || "$line" == Filesystem* ]] && continue
        read -r filesystem blocks used available capacity mountpoint <<< "$line"
        if [[ -n "$available" ]]; then
            printf '%s' "$available"
            return
        fi
    done <<< "$df_output"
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
    avail_kb="$(disk_available_kb)"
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
ai_preload_http_clients="$(get_env_value AI_PRELOAD_HTTP_CLIENTS)"
ai_preload_stt="$(get_env_value AI_PRELOAD_STT)"
ai_preload_ocr="$(get_env_value AI_PRELOAD_OCR)"
ai_preload_rag="$(get_env_value AI_PRELOAD_RAG)"

[[ "$otel_enabled" == "false" ]] && pass "OTEL_ENABLED=false" || warn "OTEL_ENABLED recomendado: false para primer arranque"
[[ "$ai_llm_enabled" == "false" ]] && pass "AI_LLM_ENABLED=false" || warn "AI_LLM_ENABLED recomendado: false para primer arranque"
[[ "$ai_tts_enabled" == "false" ]] && pass "AI_TTS_ENABLED=false" || warn "AI_TTS_ENABLED recomendado: false para primer arranque"
[[ "$ai_preload_models" == "false" ]] && pass "AI_PRELOAD_MODELS=false" || warn "AI_PRELOAD_MODELS recomendado: false para primer arranque"
[[ -z "$ai_preload_http_clients" || "$ai_preload_http_clients" == "false" ]] && pass "AI_PRELOAD_HTTP_CLIENTS=false (o no definido)" || warn "AI_PRELOAD_HTTP_CLIENTS recomendado: false para primer arranque"
[[ -z "$ai_preload_stt" || "$ai_preload_stt" == "false" ]] && pass "AI_PRELOAD_STT=false (o no definido)" || warn "AI_PRELOAD_STT recomendado: false para primer arranque"
[[ -z "$ai_preload_ocr" || "$ai_preload_ocr" == "false" ]] && pass "AI_PRELOAD_OCR=false (o no definido)" || warn "AI_PRELOAD_OCR recomendado: false para primer arranque"
[[ -z "$ai_preload_rag" || "$ai_preload_rag" == "false" ]] && pass "AI_PRELOAD_RAG=false (o no definido)" || warn "AI_PRELOAD_RAG recomendado: false para primer arranque"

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
PUBLIC_HEALTH_URL="${PUBLIC_HEALTH_URL:-https://localhost}"
HEALTH_MODE="none"

if [[ "${CHECK_HEALTH:-false}" == "true" ]]; then
    HEALTH_MODE="backend"
fi

for arg in "$@"; do
    case "$arg" in
        --health|--health-backend)
            HEALTH_MODE="backend"
            ;;
        --health-public)
            HEALTH_MODE="public"
            ;;
        --health-all)
            HEALTH_MODE="all"
            ;;
        *)
            echo "[startup_check] Argumento no reconocido: $arg"
            echo "Uso: bash scripts/startup_check.sh [--health-backend|--health-public|--health-all]"
            exit 1
            ;;
    esac
done

check_health_endpoint() {
    local label="$1"
    local url="$2"
    local curl_insecure="$3"
    local max_wait="${HEALTH_MAX_WAIT_SECONDS:-60}"
    local retry_wait="${HEALTH_RETRY_SECONDS:-3}"
    local elapsed=0
    local http_status=""

    echo "[startup_check] Esperando healthcheck de ${label}: ${url}/health"
    while [[ "$elapsed" -lt "$max_wait" ]]; do
        if [[ "$curl_insecure" == "true" ]]; then
            http_status=$(run_curl -k -s -o /dev/null -w "%{http_code}" --max-time 3 "${url}/health" 2>/dev/null || true)
        else
            http_status=$(run_curl -s -o /dev/null -w "%{http_code}" --max-time 3 "${url}/health" 2>/dev/null || true)
        fi
        if [[ "$http_status" == "200" ]]; then
            pass "${label} healthy en ${url}/health"
            return 0
        fi
        pause_seconds "$retry_wait"
        elapsed=$((elapsed + retry_wait))
    done

    echo ""
    echo "===================================================="
    echo "[FAIL FATAL] ${label} no quedo healthy despues de ${max_wait}s."
    echo "  URL: ${url}/health"
    echo "  Ultimo estado HTTP: ${http_status:-sin respuesta}"
    if [[ "$label" == "backend interno" ]]; then
        echo "  Revisa: docker compose logs backend --tail=50"
    else
        echo "  Revisa: docker compose logs nginx --tail=50"
    fi
    echo "===================================================="
    exit 1
}

if [[ "$HEALTH_MODE" != "none" ]]; then
    if has_command "curl"; then
        echo "[startup_check] Modo healthcheck: $HEALTH_MODE"
        if [[ "$HEALTH_MODE" == "backend" || "$HEALTH_MODE" == "all" ]]; then
            echo "[startup_check] backend interno (sin nginx): $BACKEND_URL"
            check_health_endpoint "backend interno" "$BACKEND_URL" "false"
        fi
        if [[ "$HEALTH_MODE" == "public" || "$HEALTH_MODE" == "all" ]]; then
            echo "[startup_check] superficie publica (nginx/TLS): $PUBLIC_HEALTH_URL"
            check_health_endpoint "proxy publico nginx/TLS" "$PUBLIC_HEALTH_URL" "true"
        fi
    else
        warn "curl no disponible; no se pudo verificar healthcheck"
    fi
else
    echo "  (omitido; usa --health-backend, --health-public, --health-all o CHECK_HEALTH=true)"
fi

echo ""
echo "===================================================="
echo "[startup_check] LISTO. Ejecuta:"
echo "  bash scripts/run_backend.sh up"
echo "  o doble clic en scripts/run_backend.bat (Windows)"
echo "===================================================="
