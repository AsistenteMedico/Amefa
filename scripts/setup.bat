@echo off
REM ╔══════════════════════════════════════════════════════════════════╗
REM ║  setup.bat — Configuración inicial del backend (Windows)        ║
REM ║  Ejecuta este archivo UNA SOLA VEZ antes de iniciar el sistema. ║
REM ╚══════════════════════════════════════════════════════════════════╝
REM Uso: Doble clic en setup.bat  —o bien—  ejecutar desde PowerShell:
REM      .\scripts\setup.bat

setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo.
echo ══════════════════════════════════════════════════════
echo    Healthcare Device Platform — Configuracion inicial
echo ══════════════════════════════════════════════════════
echo.

REM ── 1. Comprobar Docker ───────────────────────────────────────────────────
docker --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker no esta instalado.
    echo   Descargalo desde: https://www.docker.com/products/docker-desktop/
    echo   Instala "Docker Desktop for Windows" y vuelve a ejecutar este archivo.
    pause
    exit /b 1
)
echo [OK] Docker encontrado.

docker compose version >nul 2>&1
if errorlevel 1 (
    echo ERROR: docker compose no disponible.
    echo   Actualiza Docker Desktop a la version mas reciente.
    pause
    exit /b 1
)
echo [OK] Docker Compose disponible.

REM ── 2. Crear .env si no existe ────────────────────────────────────────────
if exist ".env" (
    echo [OK] .env ya existe - se conserva el existente.
) else (
    copy ".env.example" ".env" >nul
    echo [OK] .env creado a partir de .env.example
)

REM ── 3. Generar JWT_SECRET aleatorio con PowerShell ────────────────────────
findstr /C:"CHANGE_ME_SECRET" ".env" >nul 2>&1
if not errorlevel 1 (
    for /f %%i in ('powershell -NoProfile -Command "[System.Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(48))"') do set "NEW_SECRET=%%i"
    for /f %%i in ('powershell -NoProfile -Command "[System.Convert]::ToHexString([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(48))"') do set "NEW_PREV=%%i"
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'JWT_SECRET=CHANGE_ME_SECRET', 'JWT_SECRET=!NEW_SECRET!' | Set-Content '.env'"
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'JWT_PREVIOUS_SECRET=CHANGE_ME_PREVIOUS_SECRET', 'JWT_PREVIOUS_SECRET=!NEW_PREV!' | Set-Content '.env'"
    echo [OK] JWT_SECRET generado automaticamente ^(96 caracteres aleatorios^)
) else (
    echo [OK] JWT_SECRET ya configurado - se conserva.
)

REM ── 4. Preguntar dirección del servidor ───────────────────────────────────
echo.
echo ?Desde que direccion accederas al sistema?
echo   Ejemplo con IP local: https://192.168.1.50
echo   Ejemplo con dominio:  https://mi-servidor.com
echo   ^(Presiona ENTER para dejar https://localhost^)
echo.
set /p "SERVER_ADDR=Direccion del servidor [https://localhost]: "
if "!SERVER_ADDR!"=="" set "SERVER_ADDR=https://localhost"

powershell -NoProfile -Command "(Get-Content '.env') -replace 'CORS_ALLOWED_ORIGINS=.*', 'CORS_ALLOWED_ORIGINS=!SERVER_ADDR!' | Set-Content '.env'"
echo [OK] CORS configurado para: !SERVER_ADDR!

REM ── 5. Perfil IA para hardware del usuario ─────────────────────────────────
echo.
echo Perfil de rendimiento para IA medica:
echo   1^) Estandar ^(recomendado^) - mejor precision, mas recursos
echo   2^) Ligero - menor consumo de CPU/RAM
set /p "AI_PROFILE=Selecciona perfil [1]: "
if "!AI_PROFILE!"=="" set "AI_PROFILE=1"

if "!AI_PROFILE!"=="2" (
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'AI_STT_MODEL_SIZE=.*', 'AI_STT_MODEL_SIZE=tiny' | Set-Content '.env'"
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'AI_PRELOAD_MODELS=.*', 'AI_PRELOAD_MODELS=false' | Set-Content '.env'"
    echo [OK] Perfil IA: Ligero ^(tiny, sin precarga^)
) else (
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'AI_STT_MODEL_SIZE=.*', 'AI_STT_MODEL_SIZE=small' | Set-Content '.env'"
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'AI_PRELOAD_MODELS=.*', 'AI_PRELOAD_MODELS=true' | Set-Content '.env'"
    echo [OK] Perfil IA: Estandar ^(small, con precarga^)
)

REM ── 6. Habilitar LLM local (Ollama) ───────────────────────────────────────
echo.
echo ^?Habilitar el asistente clinico LLM local ^(Ollama^)?
echo   Requiere ~5 GB de espacio en disco y Docker activo al iniciar.
echo   El modelo se descargara automaticamente la primera vez.
set /p "LLM_CHOICE=Habilitar LLM [S/n]: "
if "!LLM_CHOICE!"=="" set "LLM_CHOICE=S"

if /I "!LLM_CHOICE!"=="S" (
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'AI_LLM_ENABLED=.*', 'AI_LLM_ENABLED=true' | Set-Content '.env'"
    for /f "tokens=2 delims==" %%M in ('findstr /B "AI_LLM_MODEL=" ".env"') do set "LLM_MODEL=%%M"
    if "!LLM_MODEL!"=="" set "LLM_MODEL=llama3.1:8b-instruct"
    echo [OK] LLM habilitado — modelo: !LLM_MODEL!
    echo      El modelo se descargara automaticamente al ejecutar run_backend.sh
) else (
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'AI_LLM_ENABLED=.*', 'AI_LLM_ENABLED=false' | Set-Content '.env'"
    echo [OK] LLM deshabilitado — se usaran respuestas predefinidas.
)

REM ── 7. Habilitar TTS local (síntesis de voz / Kokoro) ────────────────────
echo.
echo ^?Habilitar sintesis de voz ^(TTS^) para que el dispositivo escuche las respuestas?
echo   Requiere ~500 MB de espacio en disco adicional.
set /p "TTS_CHOICE=Habilitar TTS [S/n]: "
if "!TTS_CHOICE!"=="" set "TTS_CHOICE=S"

if /I "!TTS_CHOICE!"=="S" (
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'AI_TTS_ENABLED=.*', 'AI_TTS_ENABLED=true' | Set-Content '.env'"
    echo [OK] TTS habilitado — las respuestas clinicas se sintetizaran en audio
) else (
    powershell -NoProfile -Command "(Get-Content '.env') -replace 'AI_TTS_ENABLED=.*', 'AI_TTS_ENABLED=false' | Set-Content '.env'"
    echo [OK] TTS deshabilitado — respuestas solo en texto
)

REM ── 8. Instalar PlatformIO (para tests del firmware) ─────────────────────
echo.
echo Comprobando PlatformIO para pruebas del firmware...

set "PIO_EXE=%USERPROFILE%\.platformio\penv\Scripts\pio.exe"

if exist "!PIO_EXE!" (
    echo [OK] PlatformIO ya instalado.
) else (
    echo Instalando PlatformIO ^(puede tardar 1-2 minutos^)...
    pip install platformio --quiet
    if errorlevel 1 (
        echo [AVISO] No se pudo instalar PlatformIO automaticamente.
        echo         Los tests del firmware no estaran disponibles.
        echo         Para instalar manualmente: pip install platformio
    ) else (
        echo [OK] PlatformIO instalado.
    )
)

REM ── 9. Corregir permisos del directorio de firmware ───────────────────────
if exist "%~dp0..\esp32_firmware\.pio" (
    icacls "%~dp0..\esp32_firmware\.pio" /grant "%USERNAME%:(OI)(CI)F" /T /Q >nul 2>&1
    echo [OK] Permisos del firmware corregidos.
)
if exist "%~dp0..\esp32_firmware\test" (
    icacls "%~dp0..\esp32_firmware\test" /grant "%USERNAME%:(OI)(CI)F" /T /Q >nul 2>&1
)

REM ── 10. Resumen ────────────────────────────────────────────────────────────
echo.
echo ══════════════════════════════════════════════════════
echo    Configuracion completada.
echo.
echo    Para iniciar el sistema:
echo      scripts\run_backend.bat
echo.
echo    Para probar el firmware del dispositivo:
echo      scripts\test_firmware.bat
echo.
echo    Para verificar que el servidor funciona, abre:
echo      !SERVER_ADDR!/health
echo ══════════════════════════════════════════════════════
echo.
pause
