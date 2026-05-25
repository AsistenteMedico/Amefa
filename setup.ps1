# AMEFA Complete Setup - Automatic Installation of All Dependencies
# This script checks and installs everything needed to run AMEFA.
# Usage: PowerShell -ExecutionPolicy Bypass -File setup.ps1

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

. (Join-Path $PSScriptRoot "scripts\bootstrap_env.ps1")

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  AMEFA Complete Setup - Automatic Dependency Installer" -ForegroundColor Cyan
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

$installedCount = 0
$skippedCount = 0

# -- Helper Functions ---------------------------------------------------------
function Check-And-Install {
    param(
        [string]$Name,
        [string]$Command,
        [string]$TestVersion,
        [string]$DownloadUrl,
        [string]$InstallCommand
    )
    
    Write-Host "Checking $Name..." -ForegroundColor Yellow
    
    try {
        $output = Invoke-Expression $TestVersion 2>&1
        Write-Host "[OK] $Name already installed: $output" -ForegroundColor Green
        $global:skippedCount++
        return $true
    } catch {
        Write-Host "[MISS] $Name not found - installing..." -ForegroundColor Red
        
        if ($InstallCommand) {
            Write-Host "  Running: $InstallCommand" -ForegroundColor Cyan
            Invoke-Expression $InstallCommand
            Write-Host "[OK] $Name installed successfully" -ForegroundColor Green
            $global:installedCount++
            return $true
        } else {
            Write-Host "  Download from: $DownloadUrl" -ForegroundColor Yellow
            Write-Host "  Then run setup.ps1 again" -ForegroundColor Yellow
            return $false
        }
    }
}

# -- 1. Check Git -------------------------------------------------------------
Write-Host ""
Write-Host "===============================================================" -ForegroundColor Cyan
Write-Host "Step 1/7: Checking Git" -ForegroundColor Cyan
Write-Host "===============================================================" -ForegroundColor Cyan

$gitFound = Check-And-Install "Git" "git" `
    "git --version" `
    "https://git-scm.com/download/win" `
    $null

if (-not $gitFound) {
    Write-Host ""
    Write-Host "Git is required. Please install it from: https://git-scm.com/download/win" -ForegroundColor Red
    Write-Host "Make sure to install 'Git Bash' during installation." -ForegroundColor Yellow
    exit 1
}

# -- 2. Check Python ----------------------------------------------------------
Write-Host ""
Write-Host "===============================================================" -ForegroundColor Cyan
Write-Host "Step 2/7: Checking Python 3.9+" -ForegroundColor Cyan
Write-Host "===============================================================" -ForegroundColor Cyan

$pythonFound = $false
try {
    $pythonVersion = python --version 2>&1
    if ($pythonVersion -match "3\.[9-9]|[1-9][0-9]") {
        Write-Host "[OK] Python already installed: $pythonVersion" -ForegroundColor Green
        $pythonFound = $true
        $skippedCount++
    }
} catch {
    Write-Host "[MISS] Python not found - attempting to install..." -ForegroundColor Red
    
    # Download Python installer
    $pythonUrl = "https://www.python.org/ftp/python/3.12.0/python-3.12.0-amd64.exe"
    $installerPath = "$env:TEMP\python-installer.exe"
    
    Write-Host "  Downloading Python 3.12..." -ForegroundColor Cyan
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $pythonUrl -OutFile $installerPath -ErrorAction SilentlyContinue
        
        if (Test-Path $installerPath) {
            Write-Host "  Running Python installer..." -ForegroundColor Cyan
            & $installerPath /quiet InstallAllUsers=1 PrependPath=1 | Out-Null
            
            # Refresh PATH
            $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
            
            Start-Sleep -Seconds 5
            $pythonVersion = python --version 2>&1
            Write-Host "[OK] Python installed: $pythonVersion" -ForegroundColor Green
            $pythonFound = $true
            $installedCount++
        }
    } catch {
        Write-Host "  Could not auto-download. Installing from Microsoft Store..." -ForegroundColor Cyan
        & winget install Python.Python.3.12 -e -h | Out-Null
        
        # Refresh PATH again
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
        Start-Sleep -Seconds 5
        
        $pythonVersion = python --version 2>&1
        Write-Host "[OK] Python installed: $pythonVersion" -ForegroundColor Green
        $pythonFound = $true
        $installedCount++
    }
}

if (-not $pythonFound) {
    Write-Host "Python installation failed. Download from: https://www.python.org/downloads/" -ForegroundColor Red
    exit 1
}

# -- 3. Check Docker ----------------------------------------------------------
Write-Host ""
Write-Host "===============================================================" -ForegroundColor Cyan
Write-Host "Step 3/7: Checking Docker Desktop" -ForegroundColor Cyan
Write-Host "===============================================================" -ForegroundColor Cyan

$dockerFound = $false
try {
    docker --version | Out-Null
    docker compose version | Out-Null
    Write-Host "[OK] Docker Desktop already installed" -ForegroundColor Green
    $dockerFound = $true
    $skippedCount++
} catch {
    Write-Host "[MISS] Docker Desktop not found - installing..." -ForegroundColor Red
    
    try {
        Write-Host "  Installing via winget..." -ForegroundColor Cyan
        & winget install Docker.DockerDesktop -e -h | Out-Null
        Write-Host "[OK] Docker Desktop installed" -ForegroundColor Green
        Write-Host "  NOTE: Docker Desktop requires restart. Please restart your computer." -ForegroundColor Yellow
        $dockerFound = $true
        $installedCount++
    } catch {
        Write-Host "  Could not auto-install Docker. Download from:" -ForegroundColor Yellow
        Write-Host "  https://www.docker.com/products/docker-desktop/" -ForegroundColor Yellow
        Write-Host "  After installing, run setup.ps1 again" -ForegroundColor Yellow
    }
}

# -- 4. Create .env -----------------------------------------------------------
Write-Host ""
Write-Host "===============================================================" -ForegroundColor Cyan
Write-Host "Step 4/7: Creating .env configuration" -ForegroundColor Cyan
Write-Host "===============================================================" -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Write-Host "Creating .env from .env.example..." -ForegroundColor Cyan
    Copy-Item ".env.example" ".env"
    Write-Host "[OK] .env created" -ForegroundColor Green
    $installedCount++
} else {
    Write-Host "[OK] .env already exists" -ForegroundColor Green
    $skippedCount++
}

Initialize-JwtSecrets -EnvPath ".env"

# -- 5. Create .venv ----------------------------------------------------------
Write-Host ""
Write-Host "===============================================================" -ForegroundColor Cyan
Write-Host "Step 5/7: Creating Python virtual environment" -ForegroundColor Cyan
Write-Host "===============================================================" -ForegroundColor Cyan

if (-not (Test-Path ".venv")) {
    Write-Host "Creating .venv..." -ForegroundColor Cyan
    python -m venv .venv
    Write-Host "[OK] Virtual environment created" -ForegroundColor Green
    $installedCount++
    
    Write-Host "Activating and upgrading pip..." -ForegroundColor Cyan
    & .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip setuptools wheel --quiet
    Write-Host "[OK] pip upgraded" -ForegroundColor Green
} else {
    Write-Host "[OK] .venv already exists" -ForegroundColor Green
    $skippedCount++
    & .\.venv\Scripts\Activate.ps1
}

# -- 6. Check Java (for Android) ----------------------------------------------
Write-Host ""
Write-Host "===============================================================" -ForegroundColor Cyan
Write-Host "Step 6/7: Checking Java 17 (for Android development)" -ForegroundColor Cyan
Write-Host "===============================================================" -ForegroundColor Cyan

$javaFound = $false
try {
    $javaVersion = java -version 2>&1
    if ($javaVersion -match "17|18|19|20|21") {
        Write-Host "[OK] Java already installed: $($javaVersion[0])" -ForegroundColor Green
        $javaFound = $true
        $skippedCount++
    }
} catch {
    Write-Host "[MISS] Java 17 not found - installing..." -ForegroundColor Red
    
    try {
        Write-Host "  Installing via winget..." -ForegroundColor Cyan
        & winget install EclipseAdoptium.Temurin.17 -e -h | Out-Null
        Write-Host "[OK] Java 17 installed" -ForegroundColor Green
        $javaFound = $true
        $installedCount++
    } catch {
        Write-Host "  Download from: https://adoptium.net/" -ForegroundColor Yellow
        Write-Host "  (Optional - only needed for Android development)" -ForegroundColor Yellow
    }
}

# -- 7. Summary ---------------------------------------------------------------
Write-Host ""
Write-Host "===============================================================" -ForegroundColor Cyan
Write-Host "Setup Complete!" -ForegroundColor Green
Write-Host "===============================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Summary:" -ForegroundColor Cyan
Write-Host "  [OK] Dependencies checked/installed: $installedCount" -ForegroundColor Green
Write-Host "  [OK] Dependencies already present: $skippedCount" -ForegroundColor Green
Write-Host ""

if (-not $dockerFound) {
    Write-Host "[WARN] Docker Desktop still needs to be installed manually:" -ForegroundColor Yellow
    Write-Host "   https://www.docker.com/products/docker-desktop/" -ForegroundColor Yellow
    Write-Host ""
}

Write-Host "Next: Start the backend with:" -ForegroundColor Cyan
Write-Host "  PowerShell -ExecutionPolicy Bypass -File start.ps1" -ForegroundColor White
Write-Host ""
Write-Host "Or view the full setup guide:" -ForegroundColor Cyan
Write-Host "  https://github.com/joseangelalvarez/Amefa/blob/main/SETUP.md" -ForegroundColor White
Write-Host ""
