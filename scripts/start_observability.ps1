# Start observability stack with Docker Compose.
# Usage: PowerShell -ExecutionPolicy Bypass -File scripts\start_observability.ps1 [up|down|logs|restart|check|upcheck] [production|staging]

param(
    [string]$Command = "up",
    [string]$Profile = "production"
)

$ErrorActionPreference = "Stop"
$BashPath = "C:\Program Files\Git\bin\bash.exe"
$ScriptPath = "scripts/run_observability.sh"

Write-Host ""
Write-Host "AMEFA Observability Stack" -ForegroundColor Cyan
Write-Host "Command: $Command" -ForegroundColor Yellow
Write-Host "Profile: $Profile" -ForegroundColor Yellow
Write-Host ""

if (-not (Test-Path $BashPath)) {
    Write-Host "ERROR: Git Bash not found at: $BashPath" -ForegroundColor Red
    Write-Host "Install Git for Windows from https://git-scm.com/download/win" -ForegroundColor Yellow
    exit 1
}

if ($Profile -notin @("production", "staging")) {
    Write-Host "ERROR: Invalid profile '$Profile'. Allowed: production, staging" -ForegroundColor Red
    exit 1
}

if ($Command -notin @("up", "down", "logs", "restart", "check", "upcheck")) {
    Write-Host "ERROR: Invalid command '$Command'. Allowed: up, down, logs, restart, check, upcheck" -ForegroundColor Red
    exit 1
}

& $BashPath $ScriptPath $Command $Profile
