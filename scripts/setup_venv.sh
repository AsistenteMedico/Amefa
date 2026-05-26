#!/usr/bin/env bash
# Create and activate Python virtual environment for development
# Usage: bash scripts/setup_venv.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"
VENV_PATH="$ROOT/.venv"

echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║         Python Virtual Environment Setup                       ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""

# Check if Python is installed
echo "Checking Python installation..."
if ! command -v python3 &>/dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Install Python 3.9+ from: https://www.python.org/downloads/"
    echo "Or use your package manager:"
    echo "  Ubuntu/Debian: sudo apt-get install python3 python3-venv"
    echo "  macOS: brew install python3"
    exit 1
fi
PYTHON_VERSION=$(python3 --version)
echo "✓ Python found: $PYTHON_VERSION"

# Check if .venv already exists
if [[ -d "$VENV_PATH" ]]; then
    echo ""
    echo "✓ Virtual environment already exists at .venv/"
    echo ""
    echo "Activating virtual environment..."
    source "$VENV_PATH/bin/activate"
    echo "✓ Virtual environment activated!"
    exit 0
fi

# Create virtual environment
echo ""
echo "Creating Python virtual environment..."
python3 -m venv "$VENV_PATH"
echo "✓ Virtual environment created at .venv/"

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source "$VENV_PATH/bin/activate"
echo "✓ Virtual environment activated!"

# Upgrade pip
echo ""
echo "Upgrading pip, setuptools, wheel..."
python -m pip install --upgrade pip setuptools wheel >/dev/null
echo "✓ Dependencies upgraded!"

# Optional: Install backend dependencies
echo ""
echo "Do you want to install backend dependencies from backend/requirements.txt? (y/n)"
read -r response

if [[ "$response" == "y" || "$response" == "Y" ]]; then
    if [[ -f "$ROOT/backend/requirements.txt" ]]; then
        echo "Installing backend dependencies..."
        pip install -r "$ROOT/backend/requirements.txt"
        echo "✓ Backend dependencies installed!"
    else
        echo "ERROR: backend/requirements.txt not found"
    fi

    # Optional heavy AI engines (easyocr, paddleocr, fastembed, faiss-cpu).
    # ~500MB+ download; only needed if the user wants AI_OCR_ENGINE=easyocr/paddle
    # or RAG with embeddings. Default is "No": the backend works with tesseract
    # OCR and lexical RAG fallback out of the box.
    echo ""
    echo "¿Instalar motores OCR avanzados (easyocr/paddleocr + RAG embeddings, ~500MB)? [s/N]"
    echo "  - Recomendado solo si tienes GPU o quieres mejor precision de OCR."
    echo "  - El backend funciona sin esto usando tesseract (incluido)."
    read -r optional_response
    if [[ "$optional_response" == "s" || "$optional_response" == "S" || "$optional_response" == "y" || "$optional_response" == "Y" ]]; then
        if [[ -f "$ROOT/backend/requirements-optional.txt" ]]; then
            echo "Installing optional AI dependencies (this may take several minutes)..."
            pip install -r "$ROOT/backend/requirements-optional.txt"
            echo "✓ Optional AI dependencies installed!"
        else
            echo "ERROR: backend/requirements-optional.txt not found"
        fi
    else
        echo "Skipped optional AI dependencies. Default OCR engine: tesseract."
    fi
fi

echo ""
echo "╔════════════════════════════════════════════════════════════════╗"
echo "║  Setup complete! Virtual environment is ready.                 ║"
echo "║                                                                ║"
echo "║  Next steps:                                                   ║"
echo "║  1. The virtual environment is already activated              ║"
echo "║  2. Run: bash scripts/run_backend.sh up                        ║"
echo "║  3. Backend will be available at https://localhost             ║"
echo "║                                                                ║"
echo "║  To activate the environment in future sessions:               ║"
echo "║  source .venv/bin/activate                                     ║"
echo "║                                                                ║"
echo "╚════════════════════════════════════════════════════════════════╝"
echo ""
