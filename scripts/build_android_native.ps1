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

function Resolve-CommandPath($candidates, $errorMessage) {
    foreach ($candidate in $candidates) {
        $command = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($command) {
            return $command.Path
        }
    }

    Fail $errorMessage
}

function Clear-GradleTransformCaches {
    $gradleCacheRoot = Join-Path $env:USERPROFILE '.gradle\caches'
    if (-not (Test-Path $gradleCacheRoot)) {
        return
    }

    Get-ChildItem -Path $gradleCacheRoot -Directory -Filter 'transforms-*' -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}

$projectRoot = Split-Path -Parent $PSScriptRoot
$androidAppDir = Join-Path $projectRoot 'android_app'
$androidProjectDir = Join-Path $androidAppDir 'android'
$releaseDir = Join-Path $projectRoot 'releases\android'
$releaseApk = Join-Path $releaseDir 'AMEFA-android_app-debug.apk'
$gradleApk = Join-Path $androidProjectDir 'app\build\outputs\apk\debug\app-debug.apk'
$npmCmd = Resolve-CommandPath @('npm.cmd', 'npm') 'npm no esta disponible. Instala Node.js 22+ y vuelve a ejecutar este script.'
$npxCmd = Resolve-CommandPath @('npx.cmd', 'npx') 'npx no esta disponible. Instala Node.js 22+ y vuelve a ejecutar este script.'
$nodeCmd = Resolve-CommandPath @('node.exe', 'node') 'node no esta disponible. Instala Node.js 22+ y vuelve a ejecutar este script.'

Write-Step 'AMEFA - Build android_app nativo (Capacitor APK)'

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

    Write-Step 'Ejecutando validacion TypeScript...'
    & $npmCmd 'run' 'lint'
    if ($LASTEXITCODE -ne 0) {
        Fail 'npm run lint fallo en android_app.'
    }

    if (-not (Test-Path 'android')) {
        Write-Step 'Proyecto Android no encontrado. Generando contenedor Capacitor...'
        & $npxCmd 'cap' 'add' 'android'
        if ($LASTEXITCODE -ne 0) {
            Fail 'npx cap add android fallo.'
        }
    }

    Write-Step 'Normalizando Gradle/Capacitor para Java 17...'
    & $nodeCmd '.\scripts\prepare-capacitor-android.mjs'
    if ($LASTEXITCODE -ne 0) {
        Fail 'La normalizacion de Capacitor/Gradle fallo.'
    }

    Write-Step 'Sincronizando assets y configuracion Android...'
    & $npmCmd 'run' 'native:sync'
    if ($LASTEXITCODE -ne 0) {
        Fail 'npm run native:sync fallo.'
    }

    if ($PrepareOnly) {
        Write-Ok 'Proyecto Android preparado y sincronizado correctamente.'
        exit 0
    }
}
finally {
    Pop-Location
}

if (-not (Test-Path $androidProjectDir)) {
    Fail 'No se encontro android_app\android tras la sincronizacion.'
}

Push-Location $androidProjectDir
try {
    Write-Step 'Compilando APK debug con Gradle...'
    & .\gradlew.bat '--no-daemon' '--refresh-dependencies' 'assembleDebug'
    if ($LASTEXITCODE -ne 0) {
        Write-Step 'Fallo Gradle inicial. Limpiando caches de transforms y reintentando una vez...'
        Clear-GradleTransformCaches
        & .\gradlew.bat '--no-daemon' '--refresh-dependencies' 'assembleDebug'
    }

    if ($LASTEXITCODE -ne 0) {
        Fail 'La compilacion del APK nativo fallo incluso despues del reintento.'
    }
}
finally {
    Pop-Location
}

if (-not (Test-Path $gradleApk)) {
    Fail 'Gradle finalizo sin generar app-debug.apk.'
}

New-Item -ItemType Directory -Path $releaseDir -Force | Out-Null
Copy-Item $gradleApk $releaseApk -Force

Write-Host ""
Write-Ok 'APK nativo compilado correctamente.'
Write-Host 'Artefactos generados:'
Write-Host "  $gradleApk"
Write-Host "  $releaseApk"