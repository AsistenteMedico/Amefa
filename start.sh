#!/usr/bin/env bash
# AMEFA Backend Launcher - One Command to Start Everything
# Usage: bash start.sh [up|down|logs|restart]
# Or simply: bash start.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"
ENV_FILE="$PROJECT_ROOT/.env"
VENV_PATH="$PROJECT_ROOT/.venv"
CMD="${1:-up}"

echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║         Healthcare Backend - Automatic Setup                   ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# ── Step 1: Create .env if it doesn't exist ─────────────────────────────────────
if [[ ! -f "$ENV_FILE" ]]; then
    echo "Step 1/3: Creating .env from .env.example..."
    if [[ ! -f "$PROJECT_ROOT/.env.example" ]]; then
        echo "[ERROR] .env.example not found!"
        exit 1
    fi
    cp "$PROJECT_ROOT/.env.example" "$ENV_FILE"
    echo "✓ .env created"
else
    echo "Step 1/3: .env already exists"
fi

# ── Step 2: Create .venv if it doesn't exist (optional for local development) ──
if [[ ! -d "$VENV_PATH" ]]; then
    echo "Step 2/3: Creating Python virtual environment..."
    
    # Check Python is installed
    if ! command -v python3 &>/dev/null; then
        echo "[WARN] Python 3 not found - skipping venv creation"
        echo "       Install from: https://www.python.org/downloads/"
    else
        python3_version=$(python3 --version)
        echo "  Using: $python3_version"
        python3 -m venv "$VENV_PATH"
        echo "✓ Virtual environment created at .venv/"
    fi
else
    echo "Step 2/3: .venv already exists"
fi

# ── Step 3: Start backend ──────────────────────────────────────────────────────
echo "Step 3/3: Starting backend with command: $CMD"
echo ""

# Call the main backend startup script
bash "$PROJECT_ROOT/scripts/run_backend.sh" "$CMD"
