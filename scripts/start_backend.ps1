# Start backend with Docker Compose
# This script handles the bash execution properly in PowerShell

param(
    [string]$Command = "up"
)

$BashPath = "C:\Program Files\Git\bin\bash.exe"
$ScriptPath = "scripts/run_backend.sh"

# Verify .env exists
if (-not (Test-Path ".env")) {
    Write-Host "ERROR: .env file not found!" -ForegroundColor Red
    Write-Host "Please create .env from .env.example:" -ForegroundColor Yellow
    Write-Host "  cp .env.example .env" -ForegroundColor Cyan
    exit 1
}

Write-Host "Starting backend with command: $Command" -ForegroundColor Green

# Execute bash script
& $BashPath $ScriptPath $Command
