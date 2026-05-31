param(
    [string]$PythonExecutable = ""
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot

if (-not $PythonExecutable) {
    $venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
    if (Test-Path $venvPython) {
        $PythonExecutable = $venvPython
    } else {
        $PythonExecutable = "python"
    }
}

Write-Host "Iniciando worker async de consultas con: $PythonExecutable"
& $PythonExecutable -m backend.app.workers.consult_async_worker
