param(
    [switch]$PrepareOnly
)

$ErrorActionPreference = "Stop"

function Write-Step($message) {
    Write-Host ""
    Write-Host $message -ForegroundColor Yellow
}

function Write-Ok($message) {
    Write-Host "[OK] $message" -ForegroundColor Green
}

function Fail($message) {
    Write-Host "[ERROR] $message" -ForegroundColor Red
    exit 1
}

function Resolve-NpmCommand {
    foreach ($candidate in @('npm.cmd', 'npm')) {
        $command = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($command) {
            return $command.Path
        }
    }

    Fail 'npm no esta disponible. Instala Node.js 22+ y vuelve a ejecutar este script.'
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$androidAppDir = Join-Path $projectRoot 'android_app'
$releaseDir = Join-Path $projectRoot 'releases\android'
$releaseBundleDir = Join-Path $releaseDir 'android_app-dist'
$releaseZip = Join-Path $releaseDir 'AMEFA-android_app-dist.zip'
$npmCmd = Resolve-NpmCommand

Write-Step 'AMEFA - Build android_app (web/PWA)'

if (-not (Test-Path $androidAppDir)) {
    Fail 'No se encontro la carpeta android_app. Ejecuta este script desde la raiz del proyecto AMEFA.'
}

Push-Location $androidAppDir
try {
    if (Test-Path 'package-lock.json') {
        Write-Step 'Instalando dependencias con npm ci...'
        & $npmCmd 'ci'
    }
    else {
        Write-Step 'package-lock.json no encontrado. Instalando dependencias con npm install...'
        & $npmCmd 'install'
    }
    if ($LASTEXITCODE -ne 0) {
        Fail 'La instalacion de dependencias en android_app fallo.'
    }

    if ($PrepareOnly) {
        Write-Ok 'Dependencias de android_app preparadas correctamente.'
        exit 0
    }

    Write-Step 'Ejecutando validacion TypeScript...'
    & $npmCmd 'run' 'lint'
    if ($LASTEXITCODE -ne 0) {
        Fail 'npm run lint fallo en android_app.'
    }

    Write-Step 'Generando build de produccion...'
    & $npmCmd 'run' 'build'
    if ($LASTEXITCODE -ne 0) {
        Fail 'npm run build fallo en android_app.'
    }

    if (-not (Test-Path 'dist\index.html')) {
        Fail 'No se encontro android_app\dist\index.html tras el build.'
    }

    New-Item -ItemType Directory -Path $releaseDir -Force | Out-Null
    if (Test-Path $releaseBundleDir) {
        Remove-Item $releaseBundleDir -Recurse -Force
    }
    New-Item -ItemType Directory -Path $releaseBundleDir -Force | Out-Null
    Copy-Item 'dist\*' $releaseBundleDir -Recurse -Force

    if (Test-Path $releaseZip) {
        Remove-Item $releaseZip -Force
    }
    Compress-Archive -Path (Join-Path $releaseBundleDir '*') -DestinationPath $releaseZip -Force
}
finally {
    Pop-Location
}

Write-Host ""
Write-Ok 'Cliente android_app compilado correctamente.'
Write-Host 'Artefactos generados:'
Write-Host "  $releaseBundleDir"
Write-Host "  $releaseZip"