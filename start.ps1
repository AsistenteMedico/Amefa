# AMEFA Backend Launcher - One Command to Start Everything
# Usage: PowerShell -ExecutionPolicy Bypass -File start.ps1 [up|down|logs|restart]
# Or simply: .\start.ps1

param(
    [string]$Command = "up"
)

$ErrorActionPreference = "Stop"

# Navigate to script directory
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

# Call the main backend startup script
& PowerShell -ExecutionPolicy Bypass -File scripts\start_backend.ps1 -Command $Command
