# AMEFA (Asistente Medico de Familia) — Documentacion Tecnica

Si solo necesitas seguir las fases de produccion y eres principiante, empieza por [GUIA_USUARIO_ES.md](GUIA_USUARIO_ES.md).

## Ruta Recomendada

- Usuario final: [GUIA_USUARIO_ES.md](GUIA_USUARIO_ES.md)
- Operacion y despliegue: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- Setup y pruebas: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- Portada general de documentacion: [README.md](README.md)

## Vision General de Arquitectura

AMEFA es una plataforma de consulta medica inteligente que conecta:

- **Dispositivos edge** (ESP32-CAM o clientes Android)
- **Backend FastAPI** (procesamiento de audio, imagen, OCR, LLM, TTS)
- **Stack de observabilidad** (Prometheus, Alertmanager, Grafana)
- **Infraestructura Docker** (Docker Compose con profiles)

```
┌─────────────────┐         HTTPS/443         ┌────────────────┐
│  ESP32-CAM      │ ──────────────────────────►│   Nginx 1.27   │
│  Android Web    │         (+JWT)             │  TLS termin.   │
└─────────────────┘                            └────────┬───────┘
                                                        │ HTTP/8000
                                                        ▼
                                         ┌──────────────────────┐
                                         │  FastAPI 0.115       │
                                         │  uvicorn + gunicorn  │
                                         │  Python 3.12         │
                                         │  (docker container)  │
                                         └────────┬─────────────┘
                                                  │
                        ┌─────────────────────────┼─────────────────────────┐
                        │                         │                         │
                        ▼                         ▼                         ▼
                ┌──────────────┐         ┌──────────────┐         ┌──────────────┐
                │ Storage.py   │         │ AI Services  │         │ Prometheus   │
                │ (memoria +   │         │ (STT, OCR,   │         │ :9090        │
                │  disk opt.)  │         │  LLM, TTS)   │         │              │
                └──────────────┘         └──────────────┘         └──────────────┘
                                                  │
                                 ┌────────────────┼────────────────┐
                                 │                │                │
                                 ▼                ▼                ▼
                        ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
                        │ httpx retry  │  │ LLM service  │  │ TTS service  │
                        │ + circuit br │  │ (LLaMA,      │  │ (MusicGen    │
                        │              │  │  Claude...)  │  │  fallback)   │
                        └──────────────┘  └──────────────┘  └──────────────┘
```

## Componentes Principales

### 1. Backend FastAPI (backend/)

**Stack de seguridad:**
- JWT HS256 (python-jose 3.3.0): TTL 900s, rotacion de clave con `JWT_PREVIOUS_SECRET`
- Rate limiting: 60 req/min global (slowapi), 20 req/min en `/auth/token`
- CORS validado contra `CORS_ALLOWED_ORIGINS`
- Validacion Pydantic v2: `extra="forbid"`, `str_strip_whitespace=True`

**Rutas principales (app/routers/):**

| Ruta | Metodo | Entrada | Salida | Notas |
|------|--------|---------|--------|-------|
| `/health` | GET | — | `{"status":"ok"}` | Publico, liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Emite token bearer |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | Requiere TTS habilitado y JWT |
| `/metrics` | GET | JWT Bearer | Texto Prometheus | Metricas protegidas |

**Servicios (app/services/):**

| Servicio | Responsabilidad | Flujo |
|----------|-----------------|-------|
| input_validation.py | Decodificar base64, validar tipos MIME, precomprimir | Validación → Decode → Save disk |
| audio_processor.py | PCM → WAV, normalizacion de energia | Validation → Preprocessing |
| stt_service.py | Speech-to-text (OpenAI Whisper fallback) | Audio bytes → transcripcion |
| ocr_service.py | Tesseract + fallback chain (base64 OCR API) | Imagen → texto |
| rag_service.py | Busqueda vectorial de documentos (stub) | Query → docs relevantes |
| llm_service.py | Generacion de respuesta (LLaMA via ollama/vLLM + fallback) | Contexto → respuesta texto |
| tts_service.py | Sintesis de voz (MusicGen / TTS HTTP) | Texto → audio WAV |
| guardrails_service.py | Deteccion de emergencia, flagging | Respuesta → urgency_level |
| consult_service.py | Orquestador principal: sync linear | Audio/Image → ConsultResult |

**Budgets y Degradacion:**

Cada etapa tiene presupuesto de latencia y puede degradarse:

```python
# backend/app/services/consult_service.py

_STAGE_BUDGETS = {
    "stt": 15,       # segundos
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}

# Si se excede: skip stage, emit degraded metric, continua con default
```

**Metricas Prometheus:**

- `ai_stage_duration_seconds` (histogram): latencia por etapa
- `ai_consult_degraded_total` (counter): consultas con etapas skipeadas
- `ai_circuit_breaker_events_total` (counter): eventos de circuit breaker (open/fast_fail/close)
- `ai_input_size` (histogram): bytes de entrada (audio/imagen)
- `ai_ocr_fallback_counter` (counter): intentos OCR fallback
- `ai_consult_budget_remaining` (gauge): presupuesto disponible

### 2. Dispositivo ESP32 (esp32_firmware/)

**Hardware:**
- Micro: ESP32-S3 (Dual-core 240MHz, PSRAM 8MB)
- Sensor audio: INMP441 (I2S RX 16kHz PCM 16-bit)
- Camara: OV2640 (JPEG 320x240)
- Output: MAX98357A + speaker 3W (I2S TX)
- Control: Servo FS5106R (PWM 50Hz)

**Flujo Principal (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  wifi.maintain();
  ensureAuthenticated();

  // 1. Captura de audio (4 s)
  size_t pcmLen = 0;
  const uint8_t* pcmData = audio.capture(AUDIO_CAPTURE_MS, pcmLen);
  audio.end();

  if (!pcmData || pcmLen == 0) {
    delay(CAPTURE_INTERVAL_MS);
    return;
  }

  // 2. POST /consult/audio
  uint32_t ts = (uint32_t)(millis() / 1000);
  ConsultResult consult = api.postConsultAudio(
      DEVICE_ID, ts, "es", "symptoms", pcmData, pcmLen);

  if (!consult.ok) {
    handleAuthError(consult.http_code);
    delay(CAPTURE_INTERVAL_MS);
    return;
  }

  // 3. Alerta si la consulta es urgente
  if (strncmp(consult.urgency_level, "emergency", 9) == 0) {
    blinkAlert(10);
  }

  // 4. GET /consult/{id}/tts y reproduccion de audio
  if (consult.consult_id[0] != '\0') {
    TtsResult tts = api.getTTSAudio(consult.consult_id);
    if (tts.ok && tts.data && tts.len > 44) {
      playback.play(tts.data + 44, tts.len - 44);
      free(tts.data);
    }
  }

  // 5. Captura de imagen adicional y actuacion
  size_t jpegLen = 0;
  const uint8_t* jpegData = camera.capture(jpegLen);
  if (jpegData && jpegLen > 0) {
    ApiResult imgResult = api.postImage(DEVICE_ID, ts, jpegData, jpegLen);
    camera.releaseFrame();
    if (imgResult.ok && strcmp(imgResult.ai_label, "activity_detected") == 0) {
      servo.setAngle(45);
      delay(500);
      servo.setAngle(90);
    }
  }

  delay(CAPTURE_INTERVAL_MS);
}
```

**Manejo de JWT:**
- Obtiene token inicial en setup()
- Re-autentica si falta token o esta proximo a expirar
- Envía en header Authorization: Bearer {token}
- Maneja 401 con reintento de auth

### 3. Cliente Android web (android_app/)

**Tech Stack:**
- React + TypeScript + Vite
- Servidor Express para proxy `/api/*` y hosting en produccion
- Arquitectura backend-first: cliente -> backend -> API de Gemini
- Entrega web/PWA para navegadores Android

**Flujo de consulta (`android_app/server.ts` -> backend):**

1. La UI movil envia consultas de imagen o texto al servidor Express local.
2. El servidor obtiene token en `/auth/token`.
3. El servidor reenvia la peticion a `/consult/image` o `/consult/text`.
4. El backend ejecuta RAG + generacion de respuesta con Gemini.
5. La UI muestra la respuesta medica y la accion recomendada.

**Empaquetado nativo opcional:**
- `scripts/build_android_native.bat` genera un APK debug nativo con Capacitor.
- Salida principal: `releases/android/AMEFA-android_app-debug.apk`.

### 4. Stack de Observabilidad

**Componentes (docker-compose.observability.yml):**

| Servicio | Puerto | Responsabilidad |
|----------|--------|-----------------|
| Prometheus | 9090 | Scraping de metricas FastAPI @ :8000/metrics (protegido por JWT) |
| Alertmanager | 9093 | Evaluacion y enrutamiento de alertas |
| Grafana | 3000 | Dashboards + alerting rules |

**Configuracion Prometheus:**

```yaml
# docs/observability/stack/prometheus/prometheus.yml

global:
  scrape_interval: 15s
  evaluation_interval: 30s

alerting:
  alertmanagers:
    - static_configs:
        - targets: ['alertmanager:9093']

rule_files:
  - '/etc/prometheus/rules/alert_rules.yml'

scrape_configs:
  - job_name: 'amefa-backend'
    static_configs:
      - targets: ['fastapi:8000']
    metrics_path: '/metrics'
```

**Reglas de alerta (Staging vs Production):**

| Alerta | Condicion Staging | Condicion Produccion | Accion |
|--------|-------------------|----------------------|--------|
| p95 latencia etapa | > 8s por 15m | > 6s por 10m | Warning |
| Ratio degradacion audio | > 15% en 10m | > 8% en 10m | Warning |
| Circuit breaker abierto | por 5m | por 3m | Critical |

Archivos:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## Configuracion Tecnica (Variables de Entorno)

**Archivo: .env**

```bash
# ── Seguridad JWT ──
JWT_SECRET=<96-char-random-hex>          # Generada por setup.sh
JWT_PREVIOUS_SECRET=<96-char-random-hex> # Rotacion
JWT_EXPIRES_SECONDS=900

# ── Red / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── Rate Limiting ──
RATE_LIMIT_PER_MINUTE=60

# ── Storage ──
STORAGE_PERSIST=false                    # Si true: /tmp/consults/*.json

# ── Logging ──
LOG_LEVEL=INFO

# ── AI Services (default: deshabilitados, comportamiento stub) ──
AI_LLM_ENABLED=false
AI_LLM_MODEL=llama3.1:8b-instruct        # Si ollama local
AI_LLM_OLLAMA_URL=http://ollama:11434       # Or claude/openai endpoint

AI_TTS_ENABLED=false
AI_TTS_MODEL=musicgen                    # O tts-1 openai
AI_TTS_URL=...

AI_STT_ENABLED=false                     # Usa fallback Whisper
AI_OCR_ENABLED=false                     # Tesseract local fallback

# ── Observabilidad ──
OTEL_ENABLED=true                        # OpenTelemetry
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── Retry y Circuit Breaker ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70  # Cap en backoff acumulativo
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## Staging vs Production (Perfiles de Alerta)

### Staging (desarrollo, demos, testing)

**Caracteristicas:**

- Alertas mas tolerantes (threshold más alto)
- Evaluacion cada 30s (no tan sensible)
- TTL de evaluacion: 15m
- Util para tuning sin ruido de alertas

**Ejemplo regla staging:**

```yaml
- alert: AmefaConsultStageP95High
  expr: histogram_quantile(0.95, sum by (le, stage) (rate(ai_stage_duration_seconds_bucket[10m]))) > 8
  for: 15m  # tolera spikes cortos
  labels:
    severity: warning
    env: staging
```

### Production (operacion real, SLA 99.5%)

**Caracteristicas:**

- Alertas estrictas (threshold bajo)
- Evaluacion cada 30s (pero mas sensible a cambios)
- TTL: 10m (respuesta más rápida)
- Enrutamiento a PagerDuty / Slack

**Ejemplo regla production:**

```yaml
- alert: AmefaConsultStageP95High
  expr: histogram_quantile(0.95, sum by (le, stage) (rate(ai_stage_duration_seconds_bucket[10m]))) > 6
  for: 10m  # menos tolerancia
  labels:
    severity: warning
    env: production
```

**Como usar:**

```bash
# Staging
bash start_observability.sh upcheck staging
docker compose -f docker-compose.observability.yml \
  -e ALERT_RULES_FILE=./docs/observability/prometheus_alert_rules.staging.yml up

# Production
bash start_observability.sh upcheck production
docker compose -f docker-compose.observability.yml \
  -e ALERT_RULES_FILE=./docs/observability/prometheus_alert_rules.production.yml up
```

## Testing y Validacion

### 1. Unit Tests (backend/tests/)

**Suite pytest:**

```bash
python -m pytest backend/tests -v

# Cobertura:
# - test_api_contract.py: Validacion de request/response
# - test_consult.py: Orquestacion y budgets
# - test_input_validation.py: Decodificacion y precompresion
# - test_llm_service.py: Circuit breaker + backoff
# - test_tts_service.py: Retry + degradacion
# - test_ocr_service.py: Fallback chain
```

**Configuracion conftest.py:**

```python
# backend/tests/conftest.py

@pytest.fixture
def mock_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "TEST_SECRET_64_BYTES_MIN")
    monkeypatch.setenv("JWT_PREVIOUS_SECRET", "PREV_SECRET")
    monkeypatch.setenv("OTEL_ENABLED", "false")
    monkeypatch.setenv("AI_LLM_ENABLED", "false")
    return monkeypatch
```

### 2. Integration Tests (sin hardware real)

```bash
bash scripts/test_integration.sh

# Pasos:
# 1. docker-compose up
# 2. Espera /health (timeout 60s)
# 3. python scripts/simulate_device.py
#    - Genera audio PCM aleatorio
#    - Envia POST /consult/audio
#    - Valida estructura ConsultResult
# 4. docker-compose down
```

### 3. Performance Tuning Dashboard

**Importar en Grafana:**

```json
// docs/observability/grafana_consult_tuning_dashboard.json
// - Per-stage latency (p50, p95, p99)
// - Degradation ratio por modality (audio vs image)
// - Circuit breaker state transitions
// - Budget exhaustion alerts
```

**Ajustes recomendados (playbook):**

Ver: `docs/observability/promql_tuning_playbook.md`

```
# Si p95 STT > 12s en staging:
  - Aumentar timeout STT: AI_STT_TIMEOUT_SECONDS=20
  - Revisar logs del STT service
  - Considerar fallback a Whisper local (AI_STT_API_URL=...)

# Si degradacion OCR > 20%:
  - Revisar AI_OCR_FALLBACK_CHAIN order
  - Aumentar timeout fallback: AI_OCR_FALLBACK_TIMEOUT=15
```

## Troubleshooting Tecnico

### JWT expira rapidamente

**Diagnostico:**

```bash
# Verificar TTL en .env
grep JWT_EXPIRES_SECONDS .env

# Revisar logs device
grep "401 Unauthorized" logs/esp32.log

# Verificar reloj sistema
# ESP32: verificar NTP sync (time.nist.gov)
# Backend: timedatectl status
```

**Solucion:**

- Si clock skew: sincronizar NTP en ESP32
- Si TTL bajo: aumentar JWT_EXPIRES_SECONDS (seguridad-tradable)
- Si rotacion lenta: revisar JWT_PREVIOUS_SECRET deployment

### Circuit Breaker abierto en LLM

**Diagnostico:**

```
# En Prometheus:
ai_circuit_breaker_events_total{service="llm", event="open"}

# Logs backend:
grep "circuit.*open" logs/backend.log
```

**Causas comunes:**

- LLM timeout excesivo: `AI_LLM_TIMEOUT_SECONDS` muy bajo
- Ollama no responde: verificar `AI_LLM_OLLAMA_URL` accesible
- Rate limit del API externo: revisar backoff exponencial

**Solucion:**

1. Incrementar `AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS`
2. Validar conectividad: `curl -v http://ollama:11434/api/tags`
3. En production: activar fallback a stub (respond default)

### Memoria docker backend crece sin limite

**Diagnostico:**

```bash
docker stats --no-stream | grep backend

# Revisar storage.py en memoria:
docker exec backend python -c "import json; print(len(json.dumps(CONSULTS_STORAGE)))"
```

**Causa:**

STORAGE_PERSIST=false sin limite de edad en storage.py

**Solucion:**

```python
# backend/app/utils/storage.py
# Agregar cleanup periodico de consultas antiguas

# O activar persistencia en disco:
STORAGE_PERSIST=true
# Implementar garbage collection en disk cada 1h
```

## Referencias Rapidas

- Codigo: `backend/app/main.py` (entry point)
- Config: `.env.example`
- Tests: `backend/tests/`
- Metricas: `backend/observability/metrics.py`
- Docker: `docker-compose.prod.yml`

