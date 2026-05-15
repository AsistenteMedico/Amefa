param(
    [string]$BackendUrl = "https://localhost",
    [string]$OutputDir = "releases/validation/post_release",
    [int]$LogTail = 120,
    [switch]$SkipObservability
)

$ErrorActionPreference = "Continue"

function Ensure-Dir {
    param([string]$Path)
    if (-not (Test-Path $Path)) {
        New-Item -ItemType Directory -Path $Path -Force | Out-Null
    }
}

function Try-Run {
    param([scriptblock]$Action)
    try {
        & $Action
        return $true
    }
    catch {
        Write-Host "[WARN] $($_.Exception.Message)" -ForegroundColor Yellow
        return $false
    }
}

Ensure-Dir -Path $OutputDir
$runId = Get-Date -Format "yyyyMMdd_HHmmss"
$reportPath = Join-Path $OutputDir "probe_$runId.md"

$lines = @()
$lines += "# Post-Release Probe ($runId)"
$lines += ""
$lines += "- Fecha: $(Get-Date -Format s)"
$lines += "- BackendUrl: $BackendUrl"
$lines += ""

# Backend health
$healthOk = $false
$healthPayload = ""
$healthCode = ""

try {
    Add-Type -AssemblyName System.Web
    $uri = "$($BackendUrl.TrimEnd('/'))/health"
    $req = [System.Net.HttpWebRequest]::Create($uri)
    $req.Method = "GET"
    $req.Timeout = 10000
    if ($uri.StartsWith("https://")) {
        [System.Net.ServicePointManager]::ServerCertificateValidationCallback = { $true }
    }
    $resp = $req.GetResponse()
    $healthCode = [int]$resp.StatusCode
    $sr = New-Object System.IO.StreamReader($resp.GetResponseStream())
    $healthPayload = $sr.ReadToEnd()
    $sr.Close()
    $resp.Close()
    if ($healthCode -eq 200) {
        $healthOk = $true
    }
}
catch {
    $healthPayload = $_.Exception.Message
}

$lines += "## Backend health"
$lines += ""
$lines += "- HTTP status: $healthCode"
$lines += "- OK: $healthOk"
$lines += "- Payload/error: $healthPayload"
$lines += ""

# Docker compose status
$lines += "## Docker services"
$lines += ""
try {
    $dockerPs = docker compose -f docker-compose.prod.yml ps 2>&1 | Out-String
    $lines += '```text'
    $lines += $dockerPs.TrimEnd()
    $lines += '```'
}
catch {
    $lines += "No se pudo obtener docker compose ps: $($_.Exception.Message)"
}
$lines += ""

# Backend logs tail
$lines += "## Backend logs (tail)"
$lines += ""
try {
    $backendLogs = docker compose -f docker-compose.prod.yml logs backend --tail $LogTail 2>&1 | Out-String
    $lines += '```text'
    $lines += $backendLogs.TrimEnd()
    $lines += '```'
}
catch {
    $lines += "No se pudieron obtener logs de backend: $($_.Exception.Message)"
}
$lines += ""

# Observability probe
$lines += "## Observability"
$lines += ""
if ($SkipObservability) {
    $lines += "Observability omitida por parametro -SkipObservability."
}
else {
    try {
        $obs = powershell -ExecutionPolicy Bypass -File .\check_observability.ps1 2>&1 | Out-String
        $lines += '```text'
        $lines += $obs.TrimEnd()
        $lines += '```'
    }
    catch {
        $lines += "No se pudo ejecutar check_observability.ps1: $($_.Exception.Message)"
    }
}

Set-Content -Path $reportPath -Value ($lines -join "`r`n") -Encoding UTF8

Write-Host "Reporte post-release generado: $reportPath" -ForegroundColor Cyan
if ($healthOk) {
    Write-Host "Probe result: HEALTH_OK" -ForegroundColor Green
    exit 0
}
Write-Host "Probe result: HEALTH_FAIL" -ForegroundColor Red
exit 1
