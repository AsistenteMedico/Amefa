# Usage: PowerShell -ExecutionPolicy Bypass -File check_observability.ps1 [extra args]

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Args
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

& .\.venv\Scripts\python.exe scripts\check_observability.py @Args
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
