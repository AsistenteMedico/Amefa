param(
    [switch]$PrepareOnly
)

$ErrorActionPreference = "Stop"
$ProgressPreference = 'SilentlyContinue'

$newScript = Join-Path $PSScriptRoot 'build_android_app.ps1'
if (-not (Test-Path $newScript)) {
    Write-Host '[ERROR] No se encontro scripts\build_android_app.ps1.' -ForegroundColor Red
    exit 1
}

Write-Host '[WARN] build_android_apk.ps1 esta deprecado. Usa scripts\build_android_app.ps1.' -ForegroundColor DarkYellow
& $newScript -PrepareOnly:$PrepareOnly
exit $LASTEXITCODE
