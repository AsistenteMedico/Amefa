# Validation Script for PR: perf/breaker-profiles-alignment
# Uso: .\scripts\validate_pr_review.ps1
# Este script ejecuta las 4 fases de validacion tecnica

$ErrorActionPreference = "Continue"
$passed = 0
$failed = 0

function Log-Header {
    param([string]$Message)
    Write-Host ""
    Write-Host ("=" * 80) -ForegroundColor Cyan
    Write-Host $Message -ForegroundColor Cyan
    Write-Host ("=" * 80)
}

function Log-Success {
    param([string]$Message)
    Write-Host "[OK] $Message" -ForegroundColor Green
    $global:passed++
}

function Log-Error {
    param([string]$Message)
    Write-Host "[FAIL] $Message" -ForegroundColor Red
    $global:failed++
}

function Log-Warning {
    param([string]$Message)
    Write-Host "[WARN] $Message" -ForegroundColor Yellow
}

function Log-Info {
    param([string]$Message)
    Write-Host "[INFO] $Message" -ForegroundColor Cyan
}

# === FASE 0: Validacion de Rama y Entorno ===
Log-Header "FASE 0: Validacion de Rama y Entorno"

$currentBranch = git rev-parse --abbrev-ref HEAD
if ($currentBranch -eq "perf/breaker-profiles-alignment") {
    Log-Success "Branch actual: perf/breaker-profiles-alignment"
} else {
    Log-Warning "Branch actual: $currentBranch (esperado: perf/breaker-profiles-alignment)"
}

$currentPath = Get-Location
if ($currentPath -Match "Ameba" -and (Test-Path ".venv\Scripts\python.exe")) {
    Log-Success "Ubicacion correcta y venv encontrado"
} else {
    Log-Error "Ubicacion o venv incorrecto"
}

# === FASE 1: Arquitectura ===
Log-Header "FASE 1: Validacion de Arquitectura (Breaker Compartido)"

$criticalFiles = @(
    "backend/app/services/circuit_breaker_shared.py",
    "backend/app/services/llm_service.py",
    "backend/app/services/tts_service.py"
)

foreach ($file in $criticalFiles) {
    if (Test-Path $file) {
        Log-Success "Archivo encontrado: $file"
    } else {
        Log-Error "Archivo NO encontrado: $file"
    }
}

$breakerFile = Get-Content "backend/app/services/circuit_breaker_shared.py" -Raw
$requiredFunctions = @("_state_file_for", "_cache_ttl_seconds", "_read_state", "_write_state")
foreach ($func in $requiredFunctions) {
    if ($breakerFile -match "def $func") {
        Log-Success "circuit_breaker_shared.py: $func() encontrada"
    } else {
        Log-Error "circuit_breaker_shared.py: $func() NO encontrada"
    }
}

if ($breakerFile -match "AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS") {
    Log-Success "circuit_breaker_shared.py: variable TTL configurada"
} else {
    Log-Error "circuit_breaker_shared.py: variable TTL NO configurada"
}

# === FASE 2: Tests Backend ===
Log-Header "FASE 2: Tests Backend (pytest)"

Log-Info "Ejecutando: pytest backend/tests -q"
& .\.venv\Scripts\python.exe -m pytest backend/tests -q 2>&1

if ($LASTEXITCODE -eq 0) {
    Log-Success "Backend tests: PASADOS"
} else {
    Log-Error "Backend tests: FALLIDOS (exit code: $LASTEXITCODE)"
}

# === FASE 3: Tests android_app ===
Log-Header "FASE 3: Tests android_app (npm)"

if (Test-Path "android_app") {
    Push-Location "android_app"
    if (Test-Path "package-lock.json") {
        Log-Info "Ejecutando: npm.cmd ci"
        & npm.cmd ci 2>&1 | Select-Object -Last 50
    } else {
        Log-Info "Ejecutando: npm.cmd install"
        & npm.cmd install 2>&1 | Select-Object -Last 50
    }

    if ($LASTEXITCODE -eq 0) {
        Log-Info "Ejecutando: npm.cmd run lint"
        & npm.cmd run lint 2>&1 | Select-Object -Last 50
    }

    if ($LASTEXITCODE -eq 0) {
        Log-Info "Ejecutando: npm.cmd run build"
        & npm.cmd run build 2>&1 | Select-Object -Last 50
    }
    
    if ($LASTEXITCODE -eq 0) {
        Log-Success "android_app lint y build: EXITOSOS"
        if (Test-Path "dist/index.html") {
            Log-Success "Bundle dist generado correctamente"
        }
    } else {
        Log-Error "android_app lint o build: FALLIDOS (exit code: $LASTEXITCODE)"
    }
    
    Pop-Location
} else {
    Log-Error "Carpeta android_app no encontrada"
}

# === FASE 4: Config y Docs ===
Log-Header "FASE 4: Validacion de Config y Documentacion"

if (Test-Path ".env.example") {
    $envContent = Get-Content ".env.example" -Raw
    if ($envContent -match "AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS=") {
        Log-Success ".env.example: variable TTL definida"
    } else {
        Log-Error ".env.example: variable TTL NO definida"
    }
    
    if ($envContent -match "STAGING.*ACTIVO") {
        Log-Success ".env.example: perfil STAGING marcado como default"
    } else {
        Log-Warning ".env.example: verificar que STAGING sea el default"
    }
}

if (Test-Path "TESTING.md") {
    $testingContent = Get-Content "TESTING.md" -Raw
    if ($testingContent -match "Perfiles fijos") {
        Log-Success "TESTING.md: seccion de perfiles fijos encontrada"
    } else {
        Log-Warning "TESTING.md: seccion de perfiles fijos no encontrada"
    }
}

if (Test-Path "SETUP.md") {
    $setupContent = Get-Content "SETUP.md" -Raw
    if ($setupContent -match "AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS") {
        Log-Success "SETUP.md: variable TTL documentada"
    } else {
        Log-Warning "SETUP.md: variable TTL no documentada"
    }
}

# === RESUMEN DE VALIDACION ===
Log-Header "RESUMEN DE VALIDACION"

$totalTests = $passed + $failed
$percentPass = if ($totalTests -gt 0) { [math]::Round(($passed / $totalTests) * 100) } else { 0 }

Write-Host ""
Write-Host "Validaciones pasadas:  $passed" -ForegroundColor Green
Write-Host "Validaciones fallidas: $failed" -ForegroundColor Red
Write-Host "Porcentaje de exito:   $percentPass%" -ForegroundColor Yellow
Write-Host ""

if ($failed -eq 0) {
    Write-Host "[SUCCESS] REVIEW LISTO PARA APROBACION" -ForegroundColor Green
    Write-Host ""
    Write-Host "Proximo paso: git merge perf/breaker-profiles-alignment" -ForegroundColor Cyan
    exit 0
} else {
    Write-Host "[FAILED] FALLOS ENCONTRADOS - REVISAR ANTES DE MERGEAR" -ForegroundColor Red
    exit 1
}
