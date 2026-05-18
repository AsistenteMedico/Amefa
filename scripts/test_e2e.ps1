param(
    [string]$ComposeFile = "docker-compose.e2e.yml",
    [string]$BackendUrl = "http://127.0.0.1:18000",
    [string]$PublicUrl = "https://127.0.0.1:18443",
    [string]$ReportsDir = "releases/validation/e2e",
    [string]$Duration = "20s",
    [int]$Users = 6,
    [int]$SpawnRate = 2,
    [string]$LoadSubject = "loadtest-admin",
    [switch]$SkipStart,
    [switch]$SkipStop,
    [switch]$SkipLoad,
    [switch]$VerifySsl
)

$projectRoot = Split-Path $PSScriptRoot -Parent

if (Test-Path "$projectRoot/.venv/Scripts/python.exe") {
    $pythonCmd = "$projectRoot/.venv/Scripts/python.exe"
}
elseif (Test-Path "$projectRoot/.venv/bin/python") {
    $pythonCmd = "$projectRoot/.venv/bin/python"
}
elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $pythonCmd = "py"
}
else {
    $pythonCmd = "python"
}

$arguments = @(
    "$PSScriptRoot/e2e_runner.py",
    "--compose-file", $ComposeFile,
    "--backend-url", $BackendUrl,
    "--public-url", $PublicUrl,
    "--reports-dir", $ReportsDir,
    "--duration", $Duration,
    "--users", $Users,
    "--spawn-rate", $SpawnRate,
    "--load-subject", $LoadSubject
)

if ($SkipStart) { $arguments += "--skip-start" }
if ($SkipStop) { $arguments += "--skip-stop" }
if ($SkipLoad) { $arguments += "--skip-load" }
if ($VerifySsl) { $arguments += "--verify-ssl" }

& $pythonCmd @arguments
exit $LASTEXITCODE