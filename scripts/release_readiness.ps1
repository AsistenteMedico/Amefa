param(
    [ValidateSet("quick", "full")]
    [string]$Mode = "full",
    [string]$BackendUrl = "https://localhost",
    [string]$OutputDir = "releases/validation",
    [switch]$SkipGitReadiness,
    [switch]$RequireRedisAuth,
    [switch]$SkipBackend,
    [switch]$SkipAndroid,
    [switch]$SkipSmoke,
    [switch]$CheckObservability
)

$ErrorActionPreference = "Continue"

$global:Passed = 0
$global:Failed = 0
$global:Warnings = 0
$script:results = @()

function Add-Result {
    param(
        [string]$Name,
        [string]$Status,
        [string]$Details,
        [bool]$Mandatory = $true
    )

    $script:results += [PSCustomObject]@{
        Name = $Name
        Status = $Status
        Details = $Details
        Mandatory = $Mandatory
    }

    switch ($Status) {
        "PASS" {
            $global:Passed++
            Write-Host "[PASS] $Name - $Details" -ForegroundColor Green
        }
        "FAIL" {
            $global:Failed++
            Write-Host "[FAIL] $Name - $Details" -ForegroundColor Red
        }
        "WARN" {
            $global:Warnings++
            Write-Host "[WARN] $Name - $Details" -ForegroundColor Yellow
        }
    }
}

function Invoke-Step {
    param(
        [string]$Name,
        [scriptblock]$Action,
        [bool]$Mandatory = $true
    )

    try {
        & $Action
        if ($LASTEXITCODE -eq 0 -or $null -eq $LASTEXITCODE) {
            Add-Result -Name $Name -Status "PASS" -Details "Completado" -Mandatory:$Mandatory
        }
        else {
            Add-Result -Name $Name -Status "FAIL" -Details "ExitCode=$LASTEXITCODE" -Mandatory:$Mandatory
        }
    }
    catch {
        Add-Result -Name $Name -Status "FAIL" -Details $_.Exception.Message -Mandatory:$Mandatory
    }
}

function Assert-LastExitCode {
    param([string]$Context)

    if ($LASTEXITCODE -ne 0) {
        throw "$Context (ExitCode=$LASTEXITCODE)"
    }
}

function Get-PythonCmd {
    if (Test-Path ".venv\Scripts\python.exe") {
        return ".venv\Scripts\python.exe"
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        return "python"
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        return "py"
    }
    return $null
}

function Ensure-Dir {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

function Test-IsLocalBackendUrl {
    param([string]$Url)

    try {
        $uri = [Uri]$Url
    }
    catch {
        return $false
    }

    return $uri.Host -in @("localhost", "127.0.0.1", "::1")
}

function Get-ConfiguredValue {
    param(
        [string]$Name,
        [string]$EnvFilePath = ".env"
    )

    $fromProcess = [Environment]::GetEnvironmentVariable($Name)
    if (-not [string]::IsNullOrWhiteSpace($fromProcess)) {
        return $fromProcess.Trim()
    }

    if (-not (Test-Path $EnvFilePath)) {
        return ""
    }

    foreach ($line in Get-Content $EnvFilePath) {
        $trimmed = $line.Trim()
        if (-not $trimmed -or $trimmed.StartsWith("#")) {
            continue
        }

        $parts = $trimmed -split "=", 2
        if ($parts.Count -ne 2) {
            continue
        }

        if ($parts[0].Trim() -ne $Name) {
            continue
        }

        $value = $parts[1].Trim()
        if (
            ($value.StartsWith('"') -and $value.EndsWith('"')) -or
            ($value.StartsWith("'") -and $value.EndsWith("'"))
        ) {
            $value = $value.Substring(1, $value.Length - 2)
        }
        return $value.Trim()
    }

    return ""
}

function Test-ConfiguredSecret {
    param([string]$Value)

    if ([string]::IsNullOrWhiteSpace($Value)) {
        return $false
    }

    $normalized = $Value.Trim()
    if ($normalized -match '^(CHANGE_ME|example|admin@example\.com|localhost|none|null)$') {
        return $false
    }

    return $true
}

function Write-ManualGateTemplate {
    param([string]$Path, [string]$RunId)

    $content = @"
# Manual Gate de Release ($RunId)

Completar antes de desplegar a produccion.

## Datos
- Fecha:
- Responsable:
- Commit/tag objetivo:
- Ventana de despliegue:

## Checklist GO/NO-GO (manual)
- [ ] Rollback plan validado (comando exacto y version anterior disponible).
- [ ] Secretos de produccion revisados (sin valores por defecto).
- [ ] Smoke funcional real aprobado en dispositivo Android fisico.
- [ ] Smoke funcional real aprobado en dispositivo ESP32 fisico.
- [ ] Alertas y dashboards de observabilidad visibles para el equipo.
- [ ] Canal de comunicacion de incidentes confirmado.
- [ ] Responsables on-call confirmados para 24h post-release.

## Decision
- [ ] GO
- [ ] NO-GO

## Justificacion breve

## Firma responsable
- Nombre:
- Hora:
"@

    Set-Content -Path $Path -Value $content -Encoding UTF8
}

function Write-PostReleaseTemplate {
    param([string]$Path, [string]$RunId)

    $content = @"
# Post-Release 24h ($RunId)

Registrar evidencias cada checkpoint. En cada punto ejecutar:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts/post_release_probe.ps1 -BackendUrl https://localhost
```

## Criterios de estabilidad
- Error rate sin tendencia alcista sostenida.
- Sin caidas de servicio ni reinicios en bucle.
- Latencia dentro del umbral esperado del entorno.
- Sin eventos graves de degradacion/breaker.

## Checkpoints
- [ ] T+0 min
- [ ] T+15 min
- [ ] T+30 min
- [ ] T+1 h
- [ ] T+2 h
- [ ] T+4 h
- [ ] T+8 h
- [ ] T+12 h
- [ ] T+24 h

## Incidentes detectados

## Acciones aplicadas

## Cierre 24h
- [ ] Sin incidentes criticos: release estable.
- [ ] Hubo incidente: documentado y mitigado.
- Responsable cierre:
- Fecha/hora cierre:
"@

    Set-Content -Path $Path -Value $content -Encoding UTF8
}

$runId = Get-Date -Format "yyyyMMdd_HHmmss"
Ensure-Dir -Path $OutputDir

$summaryPath = Join-Path $OutputDir "release_readiness_$runId.md"
$manualGatePath = Join-Path $OutputDir "manual_gate_$runId.md"
$postReleasePath = Join-Path $OutputDir "post_release_24h_$runId.md"

Write-Host ""
Write-Host "AMEFA Release Readiness" -ForegroundColor Cyan
Write-Host "Mode: $Mode" -ForegroundColor Yellow
Write-Host "BackendUrl: $BackendUrl" -ForegroundColor Yellow
Write-Host "OutputDir: $OutputDir" -ForegroundColor Yellow
Write-Host ""

$pythonCmd = Get-PythonCmd
if (-not $pythonCmd) {
    Add-Result -Name "Python disponible" -Status "FAIL" -Details "No se encontro python/py ni .venv\\Scripts\\python.exe"
}
else {
    Add-Result -Name "Python disponible" -Status "PASS" -Details "Usando: $pythonCmd"
}

if ($SkipGitReadiness) {
    Add-Result -Name "Git status limpio" -Status "WARN" -Details "Omitido por parametro -SkipGitReadiness" -Mandatory:$false
    Add-Result -Name "Rama en main" -Status "WARN" -Details "Omitido por parametro -SkipGitReadiness" -Mandatory:$false
    Add-Result -Name "Sync con origin/main" -Status "WARN" -Details "Omitido por parametro -SkipGitReadiness" -Mandatory:$false
}
else {
    # Git readiness
    Invoke-Step -Name "Git status limpio" -Action {
        $status = git status --porcelain
        if ($status) {
            $lines = @($status | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })
            $count = $lines.Count
            $sample = ($lines | Select-Object -First 10) -join "; "
            throw "Working tree no limpio (items=$count). Ejemplo: $sample"
        }
    }

    Invoke-Step -Name "Rama en main" -Action {
        $branch = (git rev-parse --abbrev-ref HEAD).Trim()
        if ($branch -ne "main") {
            throw "Rama actual: $branch"
        }
    }

    Invoke-Step -Name "Sync con origin/main" -Action {
        git fetch origin | Out-Null
        $aheadBehindRaw = (git rev-list --left-right --count origin/main...HEAD).Trim()
        $aheadBehind = $aheadBehindRaw -split "\s+"
        if ($aheadBehind.Count -lt 2) {
            throw "No se pudo interpretar rev-list: '$aheadBehindRaw'"
        }
        $behind = [int]$aheadBehind[0]
        $ahead = [int]$aheadBehind[1]
        if ($behind -ne 0 -or $ahead -ne 0) {
            throw "Diferencia detectada (behind=$behind, ahead=$ahead)"
        }
    }
}

$redisAuthRequiredForTarget = $RequireRedisAuth.IsPresent -or -not (Test-IsLocalBackendUrl -Url $BackendUrl)
if ($redisAuthRequiredForTarget) {
    Invoke-Step -Name "Redis auth configurado" -Action {
        $redisPassword = Get-ConfiguredValue -Name "REDIS_PASSWORD"
        $redisSentinelPassword = Get-ConfiguredValue -Name "REDIS_SENTINEL_PASSWORD"

        if (-not (Test-ConfiguredSecret -Value $redisPassword)) {
            throw "REDIS_PASSWORD no configurado para target no local"
        }
        if (-not (Test-ConfiguredSecret -Value $redisSentinelPassword)) {
            throw "REDIS_SENTINEL_PASSWORD no configurado para target no local"
        }
    }
}
else {
    Add-Result -Name "Redis auth configurado" -Status "WARN" -Details "Omitido: BackendUrl local y no se forzo -RequireRedisAuth" -Mandatory:$false
}

if (-not $SkipBackend) {
    if ($Mode -eq "full") {
        Invoke-Step -Name "Backend tests completos" -Action {
            & $pythonCmd -m pytest backend/tests -q
            Assert-LastExitCode -Context "Backend tests completos"
        }
    }
    else {
        Invoke-Step -Name "Backend tests rapidos" -Action {
            & $pythonCmd -m pytest backend/tests/test_api_contract.py -q
            Assert-LastExitCode -Context "Backend tests rapidos: test_api_contract"
            & $pythonCmd -m pytest backend/tests/test_health.py -q
            Assert-LastExitCode -Context "Backend tests rapidos: test_health"
        }
    }
}
else {
    Add-Result -Name "Backend tests" -Status "WARN" -Details "Omitido por parametro -SkipBackend"
}

if (-not $SkipAndroid) {
    Invoke-Step -Name "android_app lint + build" -Action {
        Push-Location android_app
        try {
            if (Test-Path 'package-lock.json') {
                npm.cmd ci
            }
            else {
                npm.cmd install
            }
            Assert-LastExitCode -Context "android_app dependencies"
            npm.cmd run lint
            Assert-LastExitCode -Context "android_app lint"
            npm.cmd run build
            Assert-LastExitCode -Context "android_app build"
        }
        finally {
            Pop-Location
        }
    }
}
else {
    Add-Result -Name "Android tests/build" -Status "WARN" -Details "Omitido por parametro -SkipAndroid"
}

if (-not $SkipSmoke) {
    Invoke-Step -Name "Smoke funcional reusable" -Action {
        & powershell -ExecutionPolicy Bypass -File .\smoke_test_backend.ps1 --base-url $BackendUrl --output-json
        Assert-LastExitCode -Context "Smoke funcional reusable"
    }

    Invoke-Step -Name "Smoke device ingest audio/image" -Action {
        $env:BACKEND_URL = $BackendUrl
        $env:VERIFY_SSL = "false"
        & $pythonCmd scripts/simulate_device.py
        Assert-LastExitCode -Context "Smoke device ingest audio/image"
    }
}
else {
    Add-Result -Name "Smoke tests" -Status "WARN" -Details "Omitido por parametro -SkipSmoke"
}

if ($CheckObservability) {
    Invoke-Step -Name "Observability health-check" -Action {
        & powershell -ExecutionPolicy Bypass -File .\check_observability.ps1
        Assert-LastExitCode -Context "Observability health-check"
    }
}
else {
    Add-Result -Name "Observability health-check" -Status "WARN" -Details "No ejecutado (usa -CheckObservability para habilitarlo)" -Mandatory:$false
}

# Manual artifacts
try {
    Write-ManualGateTemplate -Path $manualGatePath -RunId $runId
    Add-Result -Name "Plantilla manual gate" -Status "PASS" -Details "Generada: $manualGatePath" -Mandatory:$false
}
catch {
    Add-Result -Name "Plantilla manual gate" -Status "FAIL" -Details $_.Exception.Message -Mandatory:$false
}

try {
    Write-PostReleaseTemplate -Path $postReleasePath -RunId $runId
    Add-Result -Name "Plantilla post-release 24h" -Status "PASS" -Details "Generada: $postReleasePath" -Mandatory:$false
}
catch {
    Add-Result -Name "Plantilla post-release 24h" -Status "FAIL" -Details $_.Exception.Message -Mandatory:$false
}

$mandatoryFailures = @($script:results | Where-Object { $_.Mandatory -and $_.Status -eq "FAIL" }).Count
if ($mandatoryFailures -eq 0) {
    if ($SkipGitReadiness) {
        $autoDecision = "AUTO_GO_DEV_ONLY"
    }
    else {
        $autoDecision = "AUTO_GO"
    }
}
else {
    $autoDecision = "AUTO_NO_GO"
}

$summary = @()
$summary += "# Release Readiness Report ($runId)"
$summary += ""
$summary += "- Fecha: $(Get-Date -Format s)"
$summary += "- Modo: $Mode"
$summary += "- BackendUrl: $BackendUrl"
$summary += "- SkipGitReadiness: $($SkipGitReadiness.IsPresent)"
$summary += "- Resultado automatico: **$autoDecision**"
$summary += "- Nota: la decision final de release requiere completar gate manual y seguimiento 24h."
if ($SkipGitReadiness) {
    $summary += "- Advertencia: resultado de validacion tecnica local; no habilita despliegue de produccion."
}
$summary += ""
$summary += "## Resultados"
$summary += ""
$summary += "| Check | Status | Mandatory | Details |"
$summary += "|---|---|---|---|"
foreach ($r in $script:results) {
    $summary += "| $($r.Name) | $($r.Status) | $($r.Mandatory) | $($r.Details) |"
}
$summary += ""
$summary += "## Totales"
$summary += ""
$summary += "- PASS: $Passed"
$summary += "- FAIL: $Failed"
$summary += "- WARN: $Warnings"
$summary += ""
$summary += "## Archivos manuales generados"
$summary += ""
$summary += "- $manualGatePath"
$summary += "- $postReleasePath"

Set-Content -Path $summaryPath -Value ($summary -join "`r`n") -Encoding UTF8

Write-Host ""
Write-Host "Resumen: PASS=$Passed FAIL=$Failed WARN=$Warnings" -ForegroundColor Cyan
Write-Host "Decision automatica: $autoDecision" -ForegroundColor Cyan
Write-Host "Reporte: $summaryPath" -ForegroundColor Cyan
Write-Host "Gate manual: $manualGatePath" -ForegroundColor Cyan
Write-Host "Post-release 24h: $postReleasePath" -ForegroundColor Cyan

if ($SkipGitReadiness) {
    Write-Host "Aviso: modo local/dev activo; no usar este resultado como gate de produccion." -ForegroundColor Yellow
}

if ($autoDecision -eq "AUTO_GO" -or $autoDecision -eq "AUTO_GO_DEV_ONLY") {
    exit 0
}
exit 1
