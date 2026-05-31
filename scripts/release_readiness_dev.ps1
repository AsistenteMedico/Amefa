param(
    [ValidateSet("quick", "full")]
    [string]$Mode = "quick",
    [string]$BackendUrl = "https://localhost",
    [switch]$CheckObservability,
    [switch]$SkipBackend,
    [switch]$SkipAndroid,
    [switch]$SkipSmoke
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "[release_readiness_dev] Modo local para validacion tecnica. No sustituye gate estricto de produccion." -ForegroundColor Yellow

$args = @(
    "-ExecutionPolicy", "Bypass",
    "-File", "./scripts/release_readiness.ps1",
    "-Mode", $Mode,
    "-BackendUrl", $BackendUrl,
    "-SkipGitReadiness"
)

if ($CheckObservability) { $args += "-CheckObservability" }
if ($SkipBackend) { $args += "-SkipBackend" }
if ($SkipAndroid) { $args += "-SkipAndroid" }
if ($SkipSmoke) { $args += "-SkipSmoke" }

& powershell @args
exit $LASTEXITCODE
