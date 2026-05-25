# Start backend with Docker Compose.
# This script automatically creates .venv and .env if they don't exist.
# Usage: PowerShell -ExecutionPolicy Bypass -File scripts\start_backend.ps1 [up|down|logs|restart]

param(
    [string]$Command = "up"
)

$ErrorActionPreference = "Stop"
$BashPath = "C:\Program Files\Git\bin\bash.exe"
$ScriptPath = "scripts/run_backend.sh"

. (Join-Path $PSScriptRoot "bootstrap_env.ps1")

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  Healthcare Backend - Automatic Setup" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

# -- Step 1: Create .env if it doesn't exist ----------------------------------
if (-not (Test-Path ".env")) {
    Write-Host "Step 1/3: Creating .env from .env.example..." -ForegroundColor Yellow
    if (-not (Test-Path ".env.example")) {
        Write-Host "ERROR: .env.example not found!" -ForegroundColor Red
        exit 1
    }
    Copy-Item ".env.example" ".env"
    Write-Host "[OK] .env created" -ForegroundColor Green
} else {
    Write-Host "Step 1/3: .env already exists" -ForegroundColor Green
}

Initialize-JwtSecrets -EnvPath ".env"

# -- Step 2: Create .venv if it doesn't exist ---------------------------------
if (-not (Test-Path ".venv")) {
    Write-Host "Step 2/3: Creating Python virtual environment..." -ForegroundColor Yellow
    
    # Check Python is installed
    try {
        $pythonVersion = python --version 2>&1
        Write-Host "  Using: $pythonVersion" -ForegroundColor Cyan
    } catch {
        Write-Host "ERROR: Python not found in PATH" -ForegroundColor Red
        Write-Host "Install Python 3.9+ from: https://www.python.org/downloads/" -ForegroundColor Yellow
        Write-Host "Make sure to check 'Add Python to PATH' during installation" -ForegroundColor Yellow
        exit 1
    }
    
    # Create venv
    python -m venv .venv
    Write-Host "[OK] Virtual environment created at .venv/" -ForegroundColor Green
    
    # Activate and upgrade pip
    Write-Host "  Upgrading pip..." -ForegroundColor Cyan
    & .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip setuptools wheel --quiet
    Write-Host "[OK] Pip upgraded" -ForegroundColor Green
} else {
    Write-Host "Step 2/3: .venv already exists" -ForegroundColor Green
    Write-Host "  Activating virtual environment..." -ForegroundColor Cyan
    & .\.venv\Scripts\Activate.ps1
}

# -- Step 3: Start backend ----------------------------------------------------
Write-Host "Step 3/3: Starting backend with command: $Command" -ForegroundColor Yellow

# Verify bash exists
if (-not (Test-Path $BashPath)) {
    Write-Host "ERROR: Git Bash not found at: $BashPath" -ForegroundColor Red
    Write-Host "Install Git for Windows from: https://git-scm.com/download/win" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
& $BashPath $ScriptPath $Command

