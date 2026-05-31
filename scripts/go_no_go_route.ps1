param(
    [string]$BackendUrl = "https://localhost",
    [switch]$CheckObservability,
    [switch]$SkipObservability,
    [switch]$SkipStrict,
    [switch]$DisableAutoTempCleanStrict
)

$ErrorActionPreference = "Continue"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if ($PSBoundParameters.ContainsKey("CheckObservability")) {
    $observabilityEnabled = ($CheckObservability.IsPresent -and (-not $SkipObservability.IsPresent))
}
else {
    $observabilityEnabled = (-not $SkipObservability.IsPresent)
}

$autoTempCleanStrict = -not $DisableAutoTempCleanStrict.IsPresent

Write-Host "" 
Write-Host "AMEFA GO/NO-GO Route" -ForegroundColor Cyan
Write-Host "BackendUrl: $BackendUrl" -ForegroundColor Yellow
Write-Host "CheckObservability: $observabilityEnabled" -ForegroundColor Yellow
Write-Host "SkipStrict: $($SkipStrict.IsPresent)" -ForegroundColor Yellow
Write-Host "AutoTempCleanStrict: $autoTempCleanStrict" -ForegroundColor Yellow
Write-Host ""

$devArgs = @(
    "-ExecutionPolicy", "Bypass",
    "-File", "./scripts/release_readiness_dev.ps1",
    "-Mode", "quick",
    "-BackendUrl", $BackendUrl
)
if ($observabilityEnabled) {
    $devArgs += "-CheckObservability"
}

Write-Host "[1/2] Ejecutando gate tecnico local (dev)..." -ForegroundColor Cyan
& powershell @devArgs
$devExit = $LASTEXITCODE

$strictExit = 0
if (-not $SkipStrict.IsPresent) {
    $createdTempStash = $false
    $strictSkipAndroid = $false
    $movedAndroidApp = $false
    $androidAppTempPath = Join-Path (Split-Path $root -Parent) "Ameba_android_app_tmp_for_gate"

    if ($autoTempCleanStrict) {
        $dirty = git status --porcelain
        if ($dirty) {
            $stashMessage = "temp-go-no-go-route-strict-" + (Get-Date -Format "yyyyMMdd_HHmmss")
            Write-Host "[2/2] Creando snapshot temporal de cambios para gate estricto..." -ForegroundColor DarkYellow
            git stash push -u -m $stashMessage | Out-Null
            if ($LASTEXITCODE -eq 0) {
                $createdTempStash = $true
                Write-Host "[2/2] Snapshot temporal creado: $stashMessage" -ForegroundColor DarkYellow

                $postStashDirty = git status --porcelain
                if ($postStashDirty -and (Test-Path "./android_app")) {
                    Write-Host "[2/2] android_app sigue no-trackeado tras stash; moviendo temporalmente fuera del repo..." -ForegroundColor DarkYellow
                    if (Test-Path $androidAppTempPath) {
                        Remove-Item -Recurse -Force $androidAppTempPath
                    }
                    Move-Item "./android_app" $androidAppTempPath
                    $movedAndroidApp = $true
                }
            }
            else {
                Write-Host "[WARN] No se pudo crear snapshot temporal. Se ejecuta gate estricto sobre estado actual." -ForegroundColor Yellow
            }
        }
    }

    if (-not (Test-Path "./android_app")) {
        $strictSkipAndroid = $true
    }

    $strictArgs = @(
        "-ExecutionPolicy", "Bypass",
        "-File", "./scripts/release_readiness.ps1",
        "-Mode", "quick",
        "-BackendUrl", $BackendUrl
    )
    if ($observabilityEnabled) {
        $strictArgs += "-CheckObservability"
    }
    if ($strictSkipAndroid) {
        $strictArgs += "-SkipAndroid"
        Write-Host "[2/2] android_app no disponible tras limpieza temporal; se omite check Android en gate estricto." -ForegroundColor DarkYellow
    }

    Write-Host "[2/2] Ejecutando gate estricto de produccion..." -ForegroundColor Cyan
    & powershell @strictArgs
    $strictExit = $LASTEXITCODE

    if ($createdTempStash) {
        Write-Host "[2/2] Restaurando snapshot temporal..." -ForegroundColor DarkYellow
        git stash pop "stash@{0}" | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[WARN] No se pudo restaurar automaticamente el snapshot temporal. Revisa 'git stash list'." -ForegroundColor Yellow
        }
    }

    if ($movedAndroidApp -and (Test-Path $androidAppTempPath)) {
        if (-not (Test-Path "./android_app")) {
            Write-Host "[2/2] Restaurando android_app movido temporalmente..." -ForegroundColor DarkYellow
            Move-Item $androidAppTempPath "./android_app"
        }
        else {
            Write-Host "[WARN] android_app ya existe al restaurar. Conservando copia temporal en: $androidAppTempPath" -ForegroundColor Yellow
        }
    }
}

Write-Host ""
Write-Host "Resumen ruta GO/NO-GO" -ForegroundColor Cyan
Write-Host "- Gate dev: $([bool]($devExit -eq 0)) (exit=$devExit)"
if (-not $SkipStrict.IsPresent) {
    Write-Host "- Gate estricto: $([bool]($strictExit -eq 0)) (exit=$strictExit)"
}

if ($devExit -eq 0 -and ($SkipStrict.IsPresent -or $strictExit -eq 0)) {
    Write-Host "Resultado final: GO" -ForegroundColor Green
    exit 0
}

if ($devExit -eq 0 -and $strictExit -ne 0) {
    Write-Host "Resultado final: NO-GO formal (tecnico OK, politica/release pendiente)" -ForegroundColor Yellow
    exit 1
}

Write-Host "Resultado final: NO-GO" -ForegroundColor Red
exit 1
