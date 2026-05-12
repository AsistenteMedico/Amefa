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
