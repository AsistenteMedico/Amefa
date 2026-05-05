#!/usr/bin/env bash
# ╔══════════════════════════════════════════════════════════════════╗
# ║  setup.sh — Configuración inicial del backend (Linux / macOS)   ║
# ║  Ejecuta este script UNA SOLA VEZ antes de iniciar el sistema.  ║
# ╚══════════════════════════════════════════════════════════════════╝
# Uso: bash scripts/setup.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="$ROOT/.env"
EXAMPLE="$ROOT/.env.example"

echo ""
echo "══════════════════════════════════════════════════════"
echo "   Healthcare Device Platform — Configuración inicial"
echo "══════════════════════════════════════════════════════"
echo ""

# ── 1. Comprobar Docker ───────────────────────────────────────────────────────
if ! command -v docker &>/dev/null; then
    echo "ERROR: Docker no está instalado."
    echo "  Instálalo desde: https://docs.docker.com/get-docker/"
    exit 1
fi
if ! docker compose version &>/dev/null; then
    echo "ERROR: 'docker compose' (v2) no está disponible."
    echo "  Actualiza Docker Desktop o instala el plugin:"
    echo "  https://docs.docker.com/compose/install/"
    exit 1
fi
echo "[OK] Docker encontrado: $(docker --version)"

# ── 2. Crear .env si no existe ────────────────────────────────────────────────
if [[ -f "$ENV_FILE" ]]; then
    echo "[OK] .env ya existe — se conserva el existente."
else
    cp "$EXAMPLE" "$ENV_FILE"
    echo "[OK] .env creado a partir de .env.example"
fi

# ── 3. Generar JWT_SECRET aleatorio ──────────────────────────────────────────
if grep -q "CHANGE_ME_SECRET" "$ENV_FILE"; then
    # Generate 48 random bytes as hex (96 characters)
    NEW_SECRET=$(dd if=/dev/urandom bs=48 count=1 2>/dev/null | xxd -p | tr -d '\n')
    NEW_PREV=$(dd if=/dev/urandom bs=48 count=1 2>/dev/null | xxd -p | tr -d '\n')
    sed -i "s|JWT_SECRET=CHANGE_ME_SECRET|JWT_SECRET=${NEW_SECRET}|" "$ENV_FILE"
    sed -i "s|JWT_PREVIOUS_SECRET=CHANGE_ME_PREVIOUS_SECRET|JWT_PREVIOUS_SECRET=${NEW_PREV}|" "$ENV_FILE"
    echo "[OK] JWT_SECRET generado automáticamente (96 caracteres aleatorios)"
else
    echo "[OK] JWT_SECRET ya configurado — se conserva."
fi

# ── 4. Preguntar dirección del servidor para CORS ─────────────────────────────
echo ""
echo "¿Desde qué dirección accederás al sistema?"
echo "  Ejemplo con IP local: https://192.168.1.50"
echo "  Ejemplo con dominio:  https://mi-servidor.com"
echo "  (Presiona ENTER para dejar https://localhost)"
echo ""
read -rp "Dirección del servidor [https://localhost]: " SERVER_ADDR
SERVER_ADDR="${SERVER_ADDR:-https://localhost}"

sed -i "s|CORS_ALLOWED_ORIGINS=.*|CORS_ALLOWED_ORIGINS=${SERVER_ADDR}|" "$ENV_FILE"
echo "[OK] CORS configurado para: $SERVER_ADDR"

# ── 5. Perfil IA para hardware del usuario ───────────────────────────────────
echo ""
echo "Perfil de rendimiento para IA medica:"
echo "  1) Estandar (recomendado) - mejor precision, mas recursos"
echo "  2) Ligero - menor consumo de CPU/RAM"
read -rp "Selecciona perfil [1]: " AI_PROFILE
AI_PROFILE="${AI_PROFILE:-1}"

if [[ "$AI_PROFILE" == "2" ]]; then
    sed -i "s|AI_STT_MODEL_SIZE=.*|AI_STT_MODEL_SIZE=tiny|" "$ENV_FILE"
    sed -i "s|AI_PRELOAD_MODELS=.*|AI_PRELOAD_MODELS=false|" "$ENV_FILE"
    echo "[OK] Perfil IA: Ligero (tiny, sin precarga)"
else
    sed -i "s|AI_STT_MODEL_SIZE=.*|AI_STT_MODEL_SIZE=small|" "$ENV_FILE"
    sed -i "s|AI_PRELOAD_MODELS=.*|AI_PRELOAD_MODELS=true|" "$ENV_FILE"
    echo "[OK] Perfil IA: Estandar (small, con precarga)"
fi

# ── 6. Habilitar LLM local (Ollama) ──────────────────────────────────────────
echo ""
echo "¿Habilitar el asistente clínico LLM local (Ollama)?"
echo "  Requiere ~5 GB de espacio en disco y Docker activo al iniciar."
echo "  El modelo se descargará automáticamente la primera vez."
read -rp "Habilitar LLM [S/n]: " LLM_CHOICE
LLM_CHOICE="${LLM_CHOICE:-S}"

if [[ "${LLM_CHOICE^^}" == "S" || "${LLM_CHOICE^^}" == "Y" ]]; then
    sed -i "s|AI_LLM_ENABLED=.*|AI_LLM_ENABLED=true|" "$ENV_FILE"
    LLM_MODEL=$(grep -E "^AI_LLM_MODEL=" "$ENV_FILE" | cut -d= -f2 | tr -d '[:space:]')
    echo "[OK] LLM habilitado — modelo: ${LLM_MODEL:-llama3.1:8b-instruct}"
    echo "     El modelo se descargará automáticamente al ejecutar run_backend.sh"
else
    sed -i "s|AI_LLM_ENABLED=.*|AI_LLM_ENABLED=false|" "$ENV_FILE"
    echo "[OK] LLM deshabilitado — se usarán respuestas predefinidas."
fi

# ── 7. Habilitar TTS local (síntesis de voz / Kokoro) ───────────────────────
echo ""
echo "¿Habilitar síntesis de voz (TTS) para que el dispositivo escuche las respuestas?"
echo "  Requiere ~500 MB de espacio en disco adicional."
read -rp "Habilitar TTS [S/n]: " TTS_CHOICE
TTS_CHOICE="${TTS_CHOICE:-S}"

if [[ "${TTS_CHOICE^^}" == "S" || "${TTS_CHOICE^^}" == "Y" ]]; then
    sed -i "s|AI_TTS_ENABLED=.*|AI_TTS_ENABLED=true|" "$ENV_FILE"
    echo "[OK] TTS habilitado — las respuestas clínicas se sintetizarán en audio"
else
    sed -i "s|AI_TTS_ENABLED=.*|AI_TTS_ENABLED=false|" "$ENV_FILE"
    echo "[OK] TTS deshabilitado — respuestas solo en texto"
fi

# ── 8. Resumen ────────────────────────────────────────────────────────────────
echo ""
echo "══════════════════════════════════════════════════════"
echo "   Configuración completada."
echo ""
echo "   Para iniciar el sistema:"
echo "     bash scripts/run_backend.sh up"
echo ""
echo "   Para verificar que funciona:"
echo "     curl -k $SERVER_ADDR/health"
echo "══════════════════════════════════════════════════════"
echo ""
