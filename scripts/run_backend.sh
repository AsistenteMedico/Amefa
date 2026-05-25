#!/usr/bin/env bash
# run_backend.sh — Start the full backend stack with Docker Compose.
# Usage: bash scripts/run_backend.sh [up|down|logs|restart]
# Requires: docker, .env file in project root

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
COMPOSE_FILE="$PROJECT_ROOT/docker-compose.prod.yml"
ENV_FILE="$PROJECT_ROOT/.env"
CMD="${1:-up}"

source "$SCRIPT_DIR/bootstrap_env.sh"

if [[ ! -f "$ENV_FILE" ]]; then
    echo "[ERROR] .env file not found at $PROJECT_ROOT/.env"
    echo "        Copy .env.example and fill in real secrets:"
    echo "        cp .env.example .env && nano .env"
    exit 1
fi

case "$CMD" in
    up)
        ensure_jwt_secrets "$ENV_FILE"

        # Read LLM config from .env
        LLM_ENABLED=$(grep -E "^AI_LLM_ENABLED=" "$ENV_FILE" | cut -d= -f2 | tr -d '[:space:]' || echo "false")
        LLM_MODEL=$(grep -E "^AI_LLM_MODEL=" "$ENV_FILE" | cut -d= -f2 | tr -d '[:space:]' || echo "llama3.1:8b-instruct")
        PROFILES=""
        if [[ "$LLM_ENABLED" == "true" ]]; then
            PROFILES="--profile llm"
        fi
            TTS_ENABLED=$(grep -E "^AI_TTS_ENABLED=" "$ENV_FILE" | cut -d= -f2 | tr -d '[:space:]' || echo "false")
            if [[ "$TTS_ENABLED" == "true" ]]; then
                PROFILES="$PROFILES --profile tts"
            fi

        echo "[run_backend] Starting stack..."
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" $PROFILES up -d --build
        echo "[run_backend] Waiting for health check..."
        for i in {1..180}; do
            STATUS=$(docker compose -f "$COMPOSE_FILE" ps --format json 2>/dev/null \
                     | python3 -c "import sys,json; d=json.load(sys.stdin); \
                         print(next((s.get('Health','') for s in (d if isinstance(d,list) else [d]) if 'backend' in s.get('Service','')), 'unknown'))" 2>/dev/null || echo "unknown")
            if [[ "$STATUS" == "healthy" ]]; then
                echo "[run_backend] Backend healthy after ${i}s"
                break
            fi
            sleep 1
        done

        # Pull Ollama model automatically on first run
        if [[ "$LLM_ENABLED" == "true" ]]; then
            echo "[run_backend] Esperando a que Ollama arranque..."
            OLLAMA_READY=false
            for i in {1..30}; do
                if docker compose -f "$COMPOSE_FILE" exec -T ollama ollama list &>/dev/null 2>&1; then
                    OLLAMA_READY=true
                    break
                fi
                sleep 2
            done

            if [[ "$OLLAMA_READY" == "true" ]]; then
                MODEL_BASE="${LLM_MODEL%%:*}"
                if docker compose -f "$COMPOSE_FILE" exec -T ollama ollama list 2>/dev/null | grep -q "$MODEL_BASE"; then
                    echo "[run_backend] Modelo $LLM_MODEL ya disponible — sin necesidad de descarga."
                else
                    echo "[run_backend] Descargando modelo $LLM_MODEL (puede tardar varios minutos)..."
                    docker compose -f "$COMPOSE_FILE" exec -T ollama ollama pull "$LLM_MODEL"
                    echo "[run_backend] Modelo $LLM_MODEL listo."
                fi
            else
                echo "[run_backend] ADVERTENCIA: Ollama no respondió a tiempo. Ejecuta manualmente:"
                echo "  docker compose -f docker-compose.prod.yml exec ollama ollama pull $LLM_MODEL"
            fi
        fi

        echo "[run_backend] Stack running. Access: https://localhost"
        ;;
    down)
        echo "[run_backend] Stopping stack..."
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" down
        ;;
    logs)
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" logs -f
        ;;
    restart)
        echo "[run_backend] Restarting stack..."
        ensure_jwt_secrets "$ENV_FILE"
        docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" restart
        ;;
    *)
        echo "Usage: $0 [up|down|logs|restart]"
        exit 1
        ;;
esac
