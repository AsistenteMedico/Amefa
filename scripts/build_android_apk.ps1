param(
    [switch]$PrepareOnly
)

$ErrorActionPreference = "Stop"
$ProgressPreference = 'SilentlyContinue'

function Write-Step($message) {
    Write-Host ""
    Write-Host $message -ForegroundColor Yellow
}

function Write-Ok($message) {
    Write-Host "[OK] $message" -ForegroundColor Green
}

function Write-Warn($message) {
    Write-Host "[WARN] $message" -ForegroundColor DarkYellow
}

function Fail($message) {
    Write-Host "[ERROR] $message" -ForegroundColor Red
    exit 1
}

function Add-ToPath($directory) {
    if ([string]::IsNullOrWhiteSpace($directory) -or -not (Test-Path $directory)) {
        return
    }

    $pathEntries = $env:Path -split ';'
    if ($pathEntries -notcontains $directory) {
        $env:Path = "$directory;$env:Path"
    }
}

function Resolve-JavaHome {
    if ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME 'bin\java.exe'))) {
        Add-ToPath (Join-Path $env:JAVA_HOME 'bin')
        return $env:JAVA_HOME
    }

    $candidatePatterns = @(
        'C:\Program Files\Eclipse Adoptium\jdk-17*',
        'C:\Program Files\Microsoft\jdk-17*',
        'C:\Program Files\Java\jdk-17*'
    )

    foreach ($pattern in $candidatePatterns) {
        $candidate = Get-ChildItem -Path $pattern -Directory -ErrorAction SilentlyContinue |
            Sort-Object Name -Descending |
            Select-Object -First 1

        if ($candidate -and (Test-Path (Join-Path $candidate.FullName 'bin\java.exe'))) {
            $env:JAVA_HOME = $candidate.FullName
            Add-ToPath (Join-Path $candidate.FullName 'bin')
            return $candidate.FullName
        }
    }

    return $null
}

function Resolve-AndroidSdkRoot {
    $candidates = @(
        $env:ANDROID_SDK_ROOT,
        $env:ANDROID_HOME,
        (Join-Path $env:LOCALAPPDATA 'Android\Sdk'),
        (Join-Path $env:USERPROFILE 'Android\Sdk')
    ) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) }

    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) {
            $resolved = (Resolve-Path $candidate).Path
            $env:ANDROID_SDK_ROOT = $resolved
            $env:ANDROID_HOME = $resolved
            return $resolved
        }
    }

    return $null
}

function Find-SdkManager($sdkRoot) {
    if (-not $sdkRoot) {
        return $null
    }

    $preferred = Join-Path $sdkRoot 'cmdline-tools\latest\bin\sdkmanager.bat'
    if (Test-Path $preferred) {
        return $preferred
    }

    $candidate = Get-ChildItem -Path (Join-Path $sdkRoot 'cmdline-tools') -Filter sdkmanager.bat -Recurse -ErrorAction SilentlyContinue |
        Sort-Object FullName |
        Select-Object -First 1

    if ($candidate) {
        return $candidate.FullName
    }

    return $null
}

function Ensure-SdkManager($sdkRoot) {
    $existing = Find-SdkManager $sdkRoot
    if ($existing) {
        return $existing
    }

    if (-not $sdkRoot) {
        return $null
    }

    Write-Step 'Android Command-line Tools no encontradas. Descargando instalacion automatica...'

    $cmdlineToolsRoot = Join-Path $sdkRoot 'cmdline-tools'
    $latestDir = Join-Path $cmdlineToolsRoot 'latest'
    $tempZip = Join-Path $env:TEMP 'amefa-commandlinetools-win-latest.zip'
    $tempExtractDir = Join-Path $env:TEMP 'amefa-commandlinetools-extract'
    $downloadUrl = 'https://dl.google.com/android/repository/commandlinetools-win-14742923_latest.zip'

    if (Test-Path $tempZip) {
        Remove-Item -Path $tempZip -Force
    }

    if (Test-Path $tempExtractDir) {
        Remove-Item -Path $tempExtractDir -Recurse -Force
    }

    New-Item -ItemType Directory -Path $cmdlineToolsRoot -Force | Out-Null
    Invoke-WebRequest -UseBasicParsing -Uri $downloadUrl -OutFile $tempZip

    if (-not (Test-Path $tempZip) -or (Get-Item $tempZip).Length -le 1024) {
        Fail 'No se pudo descargar Android Command-line Tools desde Google.'
    }

    Expand-Archive -Path $tempZip -DestinationPath $tempExtractDir -Force

    $extractedCmdlineTools = Join-Path $tempExtractDir 'cmdline-tools'
    if (-not (Test-Path (Join-Path $extractedCmdlineTools 'bin\sdkmanager.bat'))) {
        Fail 'La descarga de Android Command-line Tools no contiene sdkmanager.'
    }

    if (Test-Path $latestDir) {
        Remove-Item -Path $latestDir -Recurse -Force
    }

    Move-Item -Path $extractedCmdlineTools -Destination $latestDir
    Remove-Item -Path $tempZip -Force -ErrorAction SilentlyContinue
    Remove-Item -Path $tempExtractDir -Recurse -Force -ErrorAction SilentlyContinue

    Add-ToPath (Join-Path $latestDir 'bin')
    Write-Ok 'Android Command-line Tools instaladas'

    return (Join-Path $latestDir 'bin\sdkmanager.bat')
}

function Write-LocalProperties($androidClientDir, $sdkRoot) {
    if (-not $sdkRoot) {
        return
    }

    $localPropertiesPath = Join-Path $androidClientDir 'local.properties'
    $escapedSdkRoot = $sdkRoot.Replace('\', '\\')
    $content = "sdk.dir=$escapedSdkRoot`r`n"
    [System.IO.File]::WriteAllText($localPropertiesPath, $content)
}

function Get-RequiredAndroidPackages($androidClientDir) {
    $appBuildFile = Join-Path $androidClientDir 'app\build.gradle.kts'
    $content = Get-Content $appBuildFile -Raw

    $compileSdkMatch = [regex]::Match($content, 'compileSdk\s*=\s*(\d+)')
    $buildToolsMatch = [regex]::Match($content, 'buildToolsVersion\s*=\s*"([^"]+)"')

    $compileSdk = if ($compileSdkMatch.Success) { $compileSdkMatch.Groups[1].Value } else { '34' }
    $buildTools = if ($buildToolsMatch.Success) { $buildToolsMatch.Groups[1].Value } else { '34.0.0' }

    return [pscustomobject]@{
        CompileSdk = $compileSdk
        BuildTools = $buildTools
    }
}

function Ensure-AndroidPackages($sdkRoot, $sdkManagerPath, $requiredPackages) {
    if (-not $sdkRoot) {
        Fail 'Android SDK no encontrado. Instala Android Studio o Android SDK en esta PC y vuelve a ejecutar scripts\build_android_apk.bat.'
    }

    Write-Ok "Android SDK detectado en $sdkRoot"

    if ($sdkManagerPath) {
        Write-Step 'Aceptando licencias de Android SDK...'
        $licenseAnswers = for ($index = 0; $index -lt 20; $index++) { 'y' }
        $licenseAnswers | & $sdkManagerPath "--sdk_root=$sdkRoot" --licenses | Out-Host
        Write-Ok 'Licencias de Android procesadas'
    }

    $packages = @(
        @{
            Label = 'platform-tools'
            Package = 'platform-tools'
            CheckPath = Join-Path $sdkRoot 'platform-tools\adb.exe'
        },
        @{
            Label = "Android API $($requiredPackages.CompileSdk)"
            Package = "platforms;android-$($requiredPackages.CompileSdk)"
            CheckPath = Join-Path $sdkRoot "platforms\android-$($requiredPackages.CompileSdk)\android.jar"
        },
        @{
            Label = "build-tools $($requiredPackages.BuildTools)"
            Package = "build-tools;$($requiredPackages.BuildTools)"
            CheckPath = Join-Path $sdkRoot "build-tools\$($requiredPackages.BuildTools)\aapt.exe"
        }
    )

    foreach ($entry in $packages) {
        if (Test-Path $entry.CheckPath) {
            Write-Ok "$($entry.Label) listo"
            continue
        }

        if (-not $sdkManagerPath) {
            Fail "Faltan componentes de Android SDK ($($entry.Label)) y no se encontro sdkmanager. Abre Android Studio una vez para instalar el SDK o instala Android Command-line Tools."
        }

        Write-Step "Instalando $($entry.Label)..."
        & $sdkManagerPath "--sdk_root=$sdkRoot" $entry.Package | Out-Host

        if (-not (Test-Path $entry.CheckPath)) {
            Fail "No se pudo instalar $($entry.Label). Revisa tu conexion a Internet y vuelve a intentar."
        }

        Write-Ok "$($entry.Label) instalado"
    }
}

function Normalize-GradleTag($version) {
    $parts = $version.Split('.')
    if ($parts.Count -eq 2) {
        return "$version.0"
    }

    return $version
}

function Ensure-GradleWrapper($androidClientDir) {
    $propertiesPath = Join-Path $androidClientDir 'gradle\wrapper\gradle-wrapper.properties'
    $wrapperJarPath = Join-Path $androidClientDir 'gradle\wrapper\gradle-wrapper.jar'
    $gradleWrapperDir = Split-Path $wrapperJarPath -Parent

    if (-not (Test-Path $propertiesPath)) {
        Fail 'No se encontro gradle-wrapper.properties en android_client\gradle\wrapper.'
    }

    $propertiesContent = Get-Content $propertiesPath -Raw
    $versionMatch = [regex]::Match($propertiesContent, 'gradle-([0-9.]+)-bin\.zip')
    if (-not $versionMatch.Success) {
        Fail 'No se pudo detectar la version de Gradle del proyecto.'
    }

    $gradleVersion = $versionMatch.Groups[1].Value
    $jarLooksHealthy = (Test-Path $wrapperJarPath) -and ((Get-Item $wrapperJarPath).Length -gt 10000)
    if ($jarLooksHealthy) {
        Write-Ok "Gradle wrapper listo (Gradle $gradleVersion)"
        return
    }

    Write-Step 'Gradle wrapper dañado o incompleto. Reparando automaticamente...'

    $gradleTag = Normalize-GradleTag $gradleVersion
    $downloadUrl = "https://raw.githubusercontent.com/gradle/gradle/v$gradleTag/gradle/wrapper/gradle-wrapper.jar"
    $tempFile = Join-Path $env:TEMP "amefa-gradle-wrapper-$gradleVersion.jar"

    if (Test-Path $tempFile) {
        Remove-Item -Path $tempFile -Force
    }

    Invoke-WebRequest -UseBasicParsing -Uri $downloadUrl -OutFile $tempFile

    if (-not (Test-Path $tempFile) -or (Get-Item $tempFile).Length -le 10000) {
        Fail 'No se pudo descargar una copia valida de gradle-wrapper.jar.'
    }

    New-Item -ItemType Directory -Path $gradleWrapperDir -Force | Out-Null
    Move-Item -Path $tempFile -Destination $wrapperJarPath -Force
    Write-Ok "Gradle wrapper reparado (Gradle $gradleVersion)"
}

function Clear-GradleTransformCaches {
    $gradleCacheRoot = Join-Path $env:USERPROFILE '.gradle\caches'
    if (-not (Test-Path $gradleCacheRoot)) {
        return
    }

    Get-ChildItem -Path $gradleCacheRoot -Directory -Filter 'transforms-*' -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir
$androidClientDir = Join-Path $projectRoot 'android_client'
$gradleWrapper = Join-Path $androidClientDir 'gradlew.bat'

Write-Host ''
Write-Host '============================================' -ForegroundColor Cyan
Write-Host 'AMEFA - Android APK Automatic Builder' -ForegroundColor Cyan
Write-Host '============================================' -ForegroundColor Cyan

if (-not (Test-Path $androidClientDir)) {
    Fail 'No se encontro la carpeta android_client. Ejecuta este script desde la raiz del proyecto AMEFA.'
}

Write-Step 'Step 1: Verificando Java 17...'
$javaHome = Resolve-JavaHome
if (-not $javaHome) {
    Fail 'Java 17 no esta disponible. Instala Eclipse Adoptium JDK 17 y vuelve a ejecutar scripts\build_android_apk.bat.'
}
Write-Ok "Java listo en $javaHome"

Write-Step 'Step 2: Verificando Android SDK...'
$sdkRoot = Resolve-AndroidSdkRoot
$requiredPackages = Get-RequiredAndroidPackages $androidClientDir
$sdkManagerPath = Ensure-SdkManager $sdkRoot
Write-LocalProperties -androidClientDir $androidClientDir -sdkRoot $sdkRoot
Ensure-AndroidPackages -sdkRoot $sdkRoot -sdkManagerPath $sdkManagerPath -requiredPackages $requiredPackages

Write-Step 'Step 3: Verificando Gradle wrapper...'
Ensure-GradleWrapper -androidClientDir $androidClientDir

if ($PrepareOnly) {
    Write-Host ''
    Write-Ok 'Preparacion Android completada. Ya puedes ejecutar la compilacion del APK.'
    exit 0
}

if (-not (Test-Path $gradleWrapper)) {
    Fail 'No se encontro gradlew.bat en android_client.'
}

Write-Step 'Step 4: Compilando APK de depuracion...'
Push-Location $androidClientDir
try {
    & $gradleWrapper '--no-daemon' 'assembleDebug'
    if ($LASTEXITCODE -ne 0) {
        Write-Warn 'La compilacion inicial fallo. Limpiando caches locales de Gradle y reintentando una vez...'
        Clear-GradleTransformCaches
        & $gradleWrapper '--no-daemon' '--refresh-dependencies' 'assembleDebug'
    }

    if ($LASTEXITCODE -ne 0) {
        Fail 'La compilacion del APK fallo incluso despues de una reparacion automatica. Revisa el mensaje mostrado arriba.'
    }
} finally {
    Pop-Location
}

Write-Host ''
Write-Ok 'APK compilado correctamente'
Write-Host 'Archivo generado:' -ForegroundColor Cyan
Write-Host '  android_client\app\build\outputs\apk\debug\app-debug.apk'
