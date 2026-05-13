# Testing Guide

Guia rapida para ejecutar pruebas y validar cambios antes de integrar.

## 1. Backend (Python/FastAPI)

Ejecutar toda la suite:

```powershell
d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests -q
```

Ejecutar pruebas por modulo:

```powershell
d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests/test_api_contract.py -q
d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests/test_consult.py -q
```

## 2. Contract tests (obligatorio para cambios de API)

Archivo principal:

- `backend/tests/test_api_contract.py`

Cobertura esperada:

- formato request/response
- tipado de campos
- validacion Base64 NO_WRAP
- validacion de timestamps
- rutas de auth y consultas

## 3. Unit tests de services

Usar para cambios internos de logica:

- LLM lifecycle: `backend/tests/test_llm_service.py`
- RAG runtime: `backend/tests/test_rag_service.py`
- OCR / consult pipeline: `backend/tests/test_consult.py`

## 4. Android

Desde `android_client`:

```powershell
./gradlew testDebugUnitTest assembleDebug
```

Notas:

- Los tests unitarios viven en `android_client/app/src/test`.
- Los tests instrumentados viven en `android_client/app/src/androidTest`.
- Ver resultado de unit tests en `android_client/app/build/test-results/testDebugUnitTest`.

## 5. Firmware ESP32

Desde `esp32_firmware`:

```powershell
pio test
```

## 6. Criterio de salida minima

Un cambio se considera listo cuando:

1. Pasa `backend/tests` completo.
2. Si toca contratos API, pasa `test_api_contract.py`.
3. Si toca Android, pasa unit tests + build APK.
4. No introduce nuevos errores de lint/sintaxis.

## 7. Troubleshooting rapido

### ModuleNotFoundError en tests

Instalar dependencias faltantes en el entorno activo:

```powershell
d:/Ameba/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
```

### Fallos por secretos JWT

Asegurar variables de entorno validas antes de correr tests:

- `JWT_SECRET`
- `JWT_PREVIOUS_SECRET`

### Tests inestables por recursos HTTP

Si hay problemas por clientes HTTP compartidos, reiniciar entorno y reintentar suite completa:

```powershell
d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests -q
```

## 8. Perfiles fijos LLM Breaker (dev/staging/prod)

Se implemento una tabla fija de parametros LLM breaker/retry en [.env.example](.env.example).
Por defecto, ese archivo trae valores de STAGING.

### DEV

- `AI_LLM_TIMEOUT_SECONDS=25`
- `AI_LLM_RETRY_ATTEMPTS=3`
- `AI_LLM_RETRY_BACKOFF_SECONDS=0.20`
- `AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=1.00`
- `AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD=6`
- `AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS=15`
- `AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS=0.10`

### STAGING (default en .env.example)

- `AI_LLM_TIMEOUT_SECONDS=22`
- `AI_LLM_RETRY_ATTEMPTS=2`
- `AI_LLM_RETRY_BACKOFF_SECONDS=0.15`
- `AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70`
- `AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD=4`
- `AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS=25`
- `AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS=0.20`

### PROD

- `AI_LLM_TIMEOUT_SECONDS=20`
- `AI_LLM_RETRY_ATTEMPTS=2`
- `AI_LLM_RETRY_BACKOFF_SECONDS=0.12`
- `AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50`
- `AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD=3`
- `AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS=30`
- `AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS=0.25`

### Validacion minima tras aplicar perfil

```powershell
d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests/test_llm_service.py -q
d:/Ameba/.venv/Scripts/python.exe -m pytest backend/tests/test_consult.py -q
```
