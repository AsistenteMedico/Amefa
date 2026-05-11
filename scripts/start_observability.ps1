# Start observability stack with Docker Compose
# Usage: PowerShell -ExecutionPolicy Bypass -File scripts\start_observability.ps1 [up|down|logs|restart] [production|staging]

param(
    [string]$Command = "up",
    [string]$Profile = "production"
)

$ErrorActionPreference = "Stop"
$BashPath = "C:\Program Files\Git\bin\bash.exe"
$ScriptPath = "scripts/run_observability.sh"

Write-Host ""
Write-Host "╔════════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║         AMEFA Observability Stack                              ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""
Write-Host "Command: $Command" -ForegroundColor Yellow
Write-Host "Profile: $Profile" -ForegroundColor Yellow
Write-Host ""

if (-not (Test-Path $BashPath)) {
    Write-Host "ERROR: Git Bash not found at: $BashPath" -ForegroundColor Red
    Write-Host "Install Git for Windows from: https://git-scm.com/download/win" -ForegroundColor Yellow
    exit 1
}

& $BashPath $ScriptPath $Command $Profile
