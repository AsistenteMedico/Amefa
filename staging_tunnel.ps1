# Usage: PowerShell -ExecutionPolicy Bypass -File staging_tunnel.ps1 [start|status|stop] [extra args]

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

if (Test-Path ".venv\Scripts\python.exe") {
    & .\.venv\Scripts\python.exe scripts\staging_tunnel.py @Args
} else {
    python scripts\staging_tunnel.py @Args
}

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}