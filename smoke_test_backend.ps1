# Usage: PowerShell -ExecutionPolicy Bypass -File smoke_test_backend.ps1 [extra args]

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

if (Test-Path ".venv\Scripts\python.exe") {
    & .\.venv\Scripts\python.exe scripts\smoke_test_backend.py @Args
} else {
    python scripts\smoke_test_backend.py @Args
}

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}