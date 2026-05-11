# AMEFA Observability Launcher
# Usage: PowerShell -ExecutionPolicy Bypass -File start_observability.ps1 [up|down|logs|restart|check|upcheck] [production|staging]

param(
    [string]$Command = "upcheck",
    [string]$Profile = "production"
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

& PowerShell -ExecutionPolicy Bypass -File scripts\start_observability.ps1 -Command $Command -Profile $Profile
