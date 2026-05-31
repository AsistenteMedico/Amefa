# Usage: PowerShell -ExecutionPolicy Bypass -File test_alert_routing.ps1 [extra args]

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

if (Test-Path .\.venv\Scripts\python.exe) {
    & .\.venv\Scripts\python.exe scripts\test_alert_routing.py @Args
} else {
    python scripts\test_alert_routing.py @Args
}

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
