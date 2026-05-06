@echo off
REM ╔══════════════════════════════════════════════════════════════════╗
REM ║  test_firmware.bat — Prueba el firmware del dispositivo ESP32   ║
REM ║  No se necesita conectar el dispositivo fisico.                 ║
REM ║  Uso: Doble clic  -o bien-  scripts\test_firmware.bat           ║
REM ╚══════════════════════════════════════════════════════════════════╝

setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo.
echo ══════════════════════════════════════════════════════
echo    Healthcare Device Platform — Prueba de firmware
echo ══════════════════════════════════════════════════════
echo.

REM ── 1. Localizar PlatformIO ───────────────────────────────────────────────
set "PIO_EXE=%USERPROFILE%\.platformio\penv\Scripts\pio.exe"

if not exist "!PIO_EXE!" (
    echo [ERROR] PlatformIO no esta instalado.
    echo.
    echo   Solucion: ejecuta primero el archivo setup.bat
    echo   Si el problema persiste, ejecuta en una ventana de comandos:
    echo     pip install platformio
    echo.
    pause
    exit /b 1
)

REM ── 2. Corregir permisos antes de compilar ────────────────────────────────
if exist "esp32_firmware\.pio" (
    icacls "esp32_firmware\.pio" /grant "%USERNAME%:(OI)(CI)F" /T /Q >nul 2>&1
)
if exist "esp32_firmware\test" (
    icacls "esp32_firmware\test" /grant "%USERNAME%:(OI)(CI)F" /T /Q >nul 2>&1
)

REM ── 3. Ejecutar pruebas ───────────────────────────────────────────────────
echo Ejecutando pruebas del firmware...
echo (Esto puede tardar hasta 1 minuto la primera vez)
echo.

"!PIO_EXE!" test -e native --project-dir "esp32_firmware" > "%TEMP%\fw_test_output.txt" 2>&1
set "EXIT_CODE=!ERRORLEVEL!"

REM ── 4. Mostrar resultado en lenguaje claro ────────────────────────────────
if "!EXIT_CODE!"=="0" (
    echo ══════════════════════════════════════════════════════
    echo   RESULTADO: Todas las pruebas pasaron correctamente
    echo ══════════════════════════════════════════════════════
    echo.
    REM Extraer y mostrar el resumen de Unity
    findstr /C:"[PASSED]" "%TEMP%\fw_test_output.txt"
    echo.
    findstr /C:"test cases" "%TEMP%\fw_test_output.txt"
) else (
    echo ══════════════════════════════════════════════════════
    echo   RESULTADO: Alguna prueba fallo
    echo ══════════════════════════════════════════════════════
    echo.
    REM Mostrar solo los tests fallidos, no el ruido del compilador
    findstr /C:"[PASSED]" /C:"[FAILED]" /C:"test cases" "%TEMP%\fw_test_output.txt"
    echo.
    echo   Si el error dice "Permission denied":
    echo     Ejecuta setup.bat de nuevo.
    echo.
    echo   Si el error dice "file not found" o "not recognized":
    echo     Reinstala PlatformIO con:  pip install --upgrade platformio
    echo.
    echo   Para ver el detalle tecnico completo, abre:
    echo     %TEMP%\fw_test_output.txt
)

echo.
pause
exit /b !EXIT_CODE!
