param(
    [string]$Repo = "AsistenteMedico/Amefa",
    [string]$Environment = "staging",
    [string]$StagingHost,
    [string]$User,
    [string]$AppDir,
    [string]$SshKeyPath,
    [string]$EnvFilePath,
    [string]$PublicUrl
)

$ErrorActionPreference = "Stop"

function Require-Value {
    param(
        [string]$Name,
        [string]$Value
    )
    if ([string]::IsNullOrWhiteSpace($Value)) {
        throw "Missing required value: $Name"
    }
}

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    throw "GitHub CLI (gh) is not installed or not available in PATH."
}

if (-not $StagingHost) { $StagingHost = Read-Host "STAGING_HOST (hostname or IP)" }
if (-not $User) { $User = Read-Host "STAGING_USER (ssh user)" }
if (-not $AppDir) { $AppDir = Read-Host "STAGING_APP_DIR (remote app directory)" }
if (-not $SshKeyPath) { $SshKeyPath = Read-Host "Path to private SSH key file (e.g. C:\Users\you\.ssh\id_ed25519)" }
if (-not $EnvFilePath) { $EnvFilePath = Read-Host "Path to env file for staging (e.g. D:\Ameba\.env.staging)" }

Require-Value -Name "STAGING_HOST" -Value $StagingHost
Require-Value -Name "STAGING_USER" -Value $User
Require-Value -Name "STAGING_APP_DIR" -Value $AppDir
Require-Value -Name "SshKeyPath" -Value $SshKeyPath
Require-Value -Name "EnvFilePath" -Value $EnvFilePath

if (-not (Test-Path $SshKeyPath)) {
    throw "SSH key file not found: $SshKeyPath"
}
if (-not (Test-Path $EnvFilePath)) {
    throw "Environment file not found: $EnvFilePath"
}

$sshKey = Get-Content -Path $SshKeyPath -Raw
$envFile = Get-Content -Path $EnvFilePath -Raw

if ([string]::IsNullOrWhiteSpace($sshKey)) {
    throw "SSH key file is empty: $SshKeyPath"
}
if ([string]::IsNullOrWhiteSpace($envFile)) {
    throw "Environment file is empty: $EnvFilePath"
}

$StagingHost | gh secret set STAGING_HOST -R $Repo -e $Environment
$User | gh secret set STAGING_USER -R $Repo -e $Environment
$AppDir | gh secret set STAGING_APP_DIR -R $Repo -e $Environment
$sshKey | gh secret set STAGING_SSH_KEY -R $Repo -e $Environment
$envFile | gh secret set STAGING_ENV_FILE -R $Repo -e $Environment

if ($PublicUrl) {
    $PublicUrl | gh variable set STAGING_PUBLIC_URL -R $Repo -e $Environment
}

Write-Host "Staging secrets configured in $Repo ($Environment)."
Write-Host "Secrets: STAGING_HOST, STAGING_USER, STAGING_APP_DIR, STAGING_SSH_KEY, STAGING_ENV_FILE"
if ($PublicUrl) {
    Write-Host "Variable: STAGING_PUBLIC_URL=$PublicUrl"
} else {
    Write-Host "Variable STAGING_PUBLIC_URL not changed."
}
