# Create and activate Python virtual environment for development
# Usage: PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1

Write-Host "╔════════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║         Python Virtual Environment Setup                       ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# Check if Python is installed
Write-Host "Checking Python installation..." -ForegroundColor Yellow
$pythonExists = python --version 2>$null
if (-not $pythonExists) {
    Write-Host "ERROR: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Install Python 3.9+ from: https://www.python.org/downloads/" -ForegroundColor Yellow
    exit 1
}
Write-Host "✓ Python found: $pythonExists" -ForegroundColor Green

# Check if .venv already exists
if (Test-Path ".venv") {
    Write-Host "✓ Virtual environment already exists at .venv/" -ForegroundColor Green
    Write-Host ""
    Write-Host "Activating virtual environment..." -ForegroundColor Yellow
    & .\.venv\Scripts\Activate.ps1
    Write-Host "✓ Virtual environment activated!" -ForegroundColor Green
    exit 0
}

# Create virtual environment
Write-Host ""
Write-Host "Creating Python virtual environment..." -ForegroundColor Yellow
python -m venv .venv
Write-Host "✓ Virtual environment created at .venv/" -ForegroundColor Green

# Activate virtual environment
Write-Host ""
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& .\.venv\Scripts\Activate.ps1
Write-Host "✓ Virtual environment activated!" -ForegroundColor Green

# Upgrade pip
Write-Host ""
Write-Host "Upgrading pip, setuptools, wheel..." -ForegroundColor Yellow
python -m pip install --upgrade pip setuptools wheel | Out-Null
Write-Host "✓ Dependencies upgraded!" -ForegroundColor Green

# Optional: Install backend dependencies
Write-Host ""
Write-Host "Do you want to install backend dependencies from backend/requirements.txt? (y/n)" -ForegroundColor Yellow
$response = Read-Host

if ($response -eq 'y' -or $response -eq 'Y') {
    if (Test-Path "backend/requirements.txt") {
        Write-Host "Installing backend dependencies..." -ForegroundColor Yellow
        pip install -r backend/requirements.txt
        Write-Host "✓ Backend dependencies installed!" -ForegroundColor Green
    } else {
        Write-Host "ERROR: backend/requirements.txt not found" -ForegroundColor Red
    }

    # Optional heavy AI engines (easyocr, paddleocr, fastembed, faiss-cpu).
    # ~500MB+ download; only needed if the user wants AI_OCR_ENGINE=easyocr/paddle
    # or RAG with embeddings. Default is "No": the backend works with tesseract
    # OCR and lexical RAG fallback out of the box.
    Write-Host ""
    Write-Host "¿Instalar motores OCR avanzados (easyocr/paddleocr + RAG embeddings, ~500MB)? [s/N]" -ForegroundColor Yellow
    Write-Host "  - Recomendado solo si tienes GPU o quieres mejor precision de OCR." -ForegroundColor Gray
    Write-Host "  - El backend funciona sin esto usando tesseract (incluido)." -ForegroundColor Gray
    $optionalResponse = Read-Host
    if ($optionalResponse -eq 's' -or $optionalResponse -eq 'S' -or $optionalResponse -eq 'y' -or $optionalResponse -eq 'Y') {
        if (Test-Path "backend/requirements-optional.txt") {
            Write-Host "Installing optional AI dependencies (this may take several minutes)..." -ForegroundColor Yellow
            pip install -r backend/requirements-optional.txt
            Write-Host "✓ Optional AI dependencies installed!" -ForegroundColor Green
        } else {
            Write-Host "ERROR: backend/requirements-optional.txt not found" -ForegroundColor Red
        }
    } else {
        Write-Host "Skipped optional AI dependencies. Default OCR engine: tesseract." -ForegroundColor Cyan
    }
}

Write-Host ""
Write-Host "╔════════════════════════════════════════════════════════════════╗" -ForegroundColor Green
Write-Host "║  Setup complete! Virtual environment is ready.                 ║" -ForegroundColor Green
Write-Host "║                                                                ║" -ForegroundColor Green
Write-Host "║  Next steps:                                                   ║" -ForegroundColor Green
Write-Host "║  1. The virtual environment is already activated              ║" -ForegroundColor Green
Write-Host "║  2. Run: PowerShell -ExecutionPolicy Bypass -File             ║" -ForegroundColor Green
Write-Host "║          scripts\start_backend.ps1                             ║" -ForegroundColor Green
Write-Host "║  3. Or: docker compose -f docker-compose.prod.yml up -d       ║" -ForegroundColor Green
Write-Host "║                                                                ║" -ForegroundColor Green
Write-Host "╚════════════════════════════════════════════════════════════════╝" -ForegroundColor Green
