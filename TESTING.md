# Testing Guide

Guia rapida para ejecutar pruebas y validar cambios antes de integrar.

## 1. Backend (Python/FastAPI)

Ejecutar toda la suite:

```powershell
python -m pytest backend/tests -q
```

Ejecutar pruebas por modulo:

```powershell
python -m pytest backend/tests/test_api_contract.py -q
python -m pytest backend/tests/test_consult.py -q
```

## 2. Contract tests (obligatorio para cambios de API)

Archivo principal:

- `backend/tests/test_api_contract.py`

Cobertura esperada:

- formato request/response de `/auth/token`, `/consult/audio`, `/consult/image` y `/consult/{id}`
- tipado de campos y campos extra rechazados con `extra="forbid"`
- validacion Base64 NO_WRAP (sin saltos de linea)
- validacion de timestamps Unix enteros
- contrato de `subject` en `/auth/token`
- contrato de `device_id`, `timestamp`, `language`, `query_type`, `audio_base64` y `image_base64` en consults

## 3. Unit tests de services

Usar para cambios internos de logica:

- LLM lifecycle: `backend/tests/test_llm_service.py`
- RAG runtime: `backend/tests/test_rag_service.py`
- OCR / consult pipeline: `backend/tests/test_consult.py`

## 4. Tests de endpoints y seguridad

Usar cuando cambian rutas, permisos o metricas:

- Audio ingest: `backend/tests/test_audio.py`
- Image ingest: `backend/tests/test_image.py`
- Auth + JWT en `/audio`: `backend/tests/test_auth.py`
- `/metrics` protegido por JWT: `backend/tests/test_health.py`

## 5. Cliente Android/Web (`android_app`)

Desde `android_app`:

```powershell
npm ci
npm run lint
npm run build
```

Notas:

- `npm run lint` ejecuta `tsc --noEmit` para validar `server.ts` y la UI React.
- `npm run build` valida el bundle Vite y el bundle Node del servidor.

## 6. Firmware ESP32

Desde `esp32_firmware`:

```powershell
pio test
```

## 7. Criterio de salida minima

Un cambio se considera listo cuando:

1. Pasa `backend/tests` completo.
2. Si toca contratos API, pasa `test_api_contract.py` y, si aplica, `test_audio.py`, `test_image.py` y `test_health.py`.
3. Si toca `android_app`, pasa `npm run lint` y `npm run build`.
4. No introduce nuevos errores de lint/sintaxis.

## 8. Cobertura minima (recomendado en PR)

Generar reporte de cobertura para validar confiabilidad de cambios:

```powershell
python -m pytest backend/tests --cov=backend/app --cov-report=term-missing
```

Si `pytest-cov` no esta instalado:

```powershell
python -m pip install pytest-cov
```

## 9. Troubleshooting rapido

### ModuleNotFoundError en tests

Instalar dependencias faltantes en el entorno activo:

```powershell
python -m pip install -r backend/requirements.txt
```

### Fallos por secretos JWT

Asegurar variables de entorno validas antes de correr tests:

- `JWT_SECRET`
- `JWT_PREVIOUS_SECRET`

La suite de salud/metricas espera que `/metrics` responda solo con JWT valido.

### Tests inestables por recursos HTTP

Si hay problemas por clientes HTTP compartidos, reiniciar entorno y reintentar suite completa:

```powershell
python -m pytest backend/tests -q
```

## 10. Perfiles fijos LLM Breaker (dev/staging/prod)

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
python -m pytest backend/tests/test_llm_service.py -q
python -m pytest backend/tests/test_consult.py -q
```

## 11. Benchmark basico de backend

Con backend levantado, medir latencia/throughput de un endpoint:

```powershell
python scripts/benchmark_backend.py --url http://localhost:8000/health --requests 500 --concurrency 25
```

Salida esperada: `throughput_rps`, `latency_p50_ms`, `latency_p95_ms`, `latency_p99_ms` y `success_rate`.

## 12. Release readiness automatizado (GO/NO-GO tecnico)

Para validar una release de forma automatizada en Windows:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts/release_readiness.ps1 -Mode full -BackendUrl https://localhost -CheckObservability
```

Salida esperada:

- reporte en `releases/validation/release_readiness_<timestamp>.md`
- decision automatica `AUTO_GO`, `AUTO_GO_DEV_ONLY` o `AUTO_NO_GO`
- plantilla de gate manual en `releases/validation/manual_gate_<timestamp>.md`
- plantilla de seguimiento 24h en `releases/validation/post_release_24h_<timestamp>.md`

Notas:

- `AUTO_GO` significa que pasaron pruebas tecnicas automatizadas.
- `AUTO_GO_DEV_ONLY` significa validacion tecnica local (sin validar politicas Git de release).
- La decision final de release requiere completar el gate manual y el seguimiento post-release.

Ruta automatizada recomendada (dev + estricto):

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts/go_no_go_route.ps1 -BackendUrl https://localhost
```

## 13. Probe manual post-release (24h)

Durante las primeras 24 horas tras despliegue, ejecutar checkpoints periodicos:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts/post_release_probe.ps1 -BackendUrl https://localhost
```

Salida esperada:

- reporte por checkpoint en `releases/validation/post_release/probe_<timestamp>.md`
- estado `HEALTH_OK` cuando `/health` responde correctamente

Frecuencia sugerida:

- T+0 min, T+15 min, T+30 min, T+1 h, T+2 h, T+4 h, T+8 h, T+12 h y T+24 h.

## 14. Smoke test reutilizable de backend vivo

Para una validacion funcional rapida contra un despliegue ya levantado:

```powershell
PowerShell -ExecutionPolicy Bypass -File smoke_test_backend.ps1
```

Linux/macOS:

```bash
bash smoke_test_backend.sh
```

Comprobaciones incluidas:

- `GET /health`
- `POST /auth/token`
- `POST /consult/audio`
- `GET /consult/{consult_id}`
- verificacion RBAC negativa sobre `/audio` con `device_id` incorrecto

Opciones utiles:

```powershell
PowerShell -ExecutionPolicy Bypass -File smoke_test_backend.ps1 --base-url https://localhost --output-json
PowerShell -ExecutionPolicy Bypass -File smoke_test_backend.ps1 --base-url https://mi-host.example --verify-ssl
```

Salida esperada:

- estado final `PASS>0 FAIL=0`
- codigo de salida `0` si todo pasa
- codigo de salida `1` si falla cualquier check

## 15. Túnel ngrok para staging local desde tu PC

Si tu backend de pruebas vive en tu PC y no tiene una URL publica, puedes crear un túnel `ngrok` y sincronizar automaticamente `STAGING_PUBLIC_URL` para que el workflow de staging pueda usar esa URL en el smoke post-deploy.

Prerequisitos:

- `ngrok` instalado y autenticado
- token GitHub con permisos de escritura sobre variables de entorno del repo, en `GITHUB_TOKEN` o `GH_TOKEN`

Inicio rapido en Windows:

```powershell
$env:NGROK_AUTHTOKEN="tu_token_ngrok"
$env:GITHUB_TOKEN="tu_token_github"
PowerShell -ExecutionPolicy Bypass -File staging_tunnel.ps1 start
```

Linux/macOS:

```bash
export NGROK_AUTHTOKEN="tu_token_ngrok"
export GITHUB_TOKEN="tu_token_github"
bash staging_tunnel.sh start
```

Comportamiento por defecto:

- crea un túnel a `https://127.0.0.1:443`
- obtiene la URL publica `https://...ngrok...`
- actualiza `STAGING_PUBLIC_URL` en el entorno GitHub `staging`
- crea automaticamente el environment `staging` si aun no existe
- guarda el estado del túnel en el directorio temporal del sistema

Comandos utiles:

```powershell
PowerShell -ExecutionPolicy Bypass -File staging_tunnel.ps1 status --output-json
PowerShell -ExecutionPolicy Bypass -File staging_tunnel.ps1 stop
PowerShell -ExecutionPolicy Bypass -File staging_tunnel.ps1 start --upstream-url http://127.0.0.1:8000 --scope repository
PowerShell -ExecutionPolicy Bypass -File staging_tunnel.ps1 start --no-update-github
```

Notas operativas:

- `stop` elimina `STAGING_PUBLIC_URL` por defecto si encuentra token GitHub, para no dejar una URL caducada.
- Si ya tienes `gh auth login`, la herramienta puede reutilizar ese login aunque no exportes `GITHUB_TOKEN`.
- Esto resuelve el acceso HTTP del smoke test. Si GitHub Actions tambien necesita entrar por SSH a tu PC para desplegar, tendras que exponer esa conectividad por separado.
