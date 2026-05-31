# AMEFA (Family Medical Assistant) — Technical Documentation

If you only need a beginner guide, start with [GUIA_USUARIO_EN.md](GUIA_USUARIO_EN.md).

## Recommended Path

- End user: [GUIA_USUARIO_EN.md](GUIA_USUARIO_EN.md)
- Deployment/operator flow: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- Setup and validation: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- Full documentation portal: [README.md](README.md)

## Architecture Overview

AMEFA is an intelligent medical consultation platform connecting:

- **Edge Devices** (ESP32-CAM or Android clients)
- **FastAPI Backend** (audio/image processing, OCR, LLM, TTS)
- **Observability Stack** (Prometheus, Alertmanager, Grafana)
- **Docker Infrastructure** (Docker Compose with profiles)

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
                │ Storage      │         │ AI Services  │         │ Prometheus   │
                │ (memory +    │         │ (STT, OCR,   │         │ :9090        │
                │  disk opt.)  │         │  LLM, TTS)   │         │              │
                └──────────────┘         └──────────────┘         └──────────────┘
```

## Core Components

### 1. FastAPI Backend (backend/)

**Security Stack:**
- JWT HS256 (python-jose 3.3.0): TTL 900s, key rotation with `JWT_PREVIOUS_SECRET`
- Rate limiting: 60 req/min global (slowapi), 20 req/min on `/auth/token`
- CORS validated against `CORS_ALLOWED_ORIGINS`
- Pydantic v2 validation: `extra="forbid"`, `str_strip_whitespace=True`

**Main Routes (app/routers/):**

| Route | Method | Input | Output | Notes |
|-------|--------|-------|--------|-------|
| `/health` | GET | — | `{"status":"ok"}` | Public liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Issues bearer token |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | TTS-enabled and JWT required |
| `/metrics` | GET | JWT Bearer | Prometheus text | Protected metrics |

**Services (app/services/):**

| Service | Responsibility | Flow |
|---------|-----------------|------|
| input_validation.py | Base64 decode, MIME validation, precompression | Validation → Decode → Save |
| audio_processor.py | PCM → WAV, energy normalization | Validation → Preprocessing |
| stt_service.py | Speech-to-text (OpenAI Whisper fallback) | Audio bytes → transcript |
| ocr_service.py | Tesseract + fallback chain (base64 OCR API) | Image → text |
| rag_service.py | Vector search of documents (stub) | Query → relevant docs |
| llm_service.py | Response generation (LLaMA via ollama/vLLM + fallback) | Context → response text |
| tts_service.py | Voice synthesis (MusicGen / TTS HTTP) | Text → audio WAV |
| guardrails_service.py | Emergency detection, flagging | Response → urgency_level |
| consult_service.py | Main orchestrator: linear sync | Audio/Image → ConsultResult |

**Budgets and Degradation:**

Each stage has latency budget and can degrade:

```python
# backend/app/services/consult_service.py

_STAGE_BUDGETS = {
    "stt": 15,       # seconds
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}

# If exceeded: skip stage, emit degraded metric, continue with default
```

**Prometheus Metrics:**

- `ai_stage_duration_seconds` (histogram): latency per stage
- `ai_consult_degraded_total` (counter): consulted with skipped stages
- `ai_circuit_breaker_events_total` (counter): circuit breaker events (open/fast_fail/close)
- `ai_input_size` (histogram): input bytes (audio/image)
- `ai_ocr_fallback_counter` (counter): OCR fallback attempts
- `ai_consult_budget_remaining` (gauge): available budget

### 2. ESP32 Device (esp32_firmware/)

**Hardware:**
- Micro: ESP32-S3 (Dual-core 240MHz, PSRAM 8MB)
- Audio sensor: INMP441 (I2S RX 16kHz PCM 16-bit)
- Camera: OV2640 (JPEG 320x240)
- Output: MAX98357A + 3W speaker (I2S TX)
- Control: Servo FS5106R (PWM 50Hz)

**Main Flow (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  // WiFi reconnection
  if (!WiFi.isConnected()) {
    WiFi.reconnect();  // with exponential backoff
  }
  
  // Refresh token at 80% TTL
  if (api_client.tokenTTL() < 900 * 0.2) {
    api_client.authenticate(DEVICE_ID);
  }
  
  // Capture audio (500 ms)
  audio_capture.capture(buffer, 500);
  api_client.postAudio(buffer, "diagnostic speech");
  
  // If response contains "activity_detected"
  if (response.ai_label == "activity_detected") {
    camera_capture.capture(jpeg_buffer);
    api_client.postImage(jpeg_buffer, "analyze photo");
  }
  
  // Servo control if action required
  if (response.requires_action) {
    servo_control.setAngle(45);
    delay(500);
    servo_control.setAngle(90);
  }
  
  delay(2000);
}
```

### 3. Android Web Client (android_app/)

**Tech Stack:**
- React + TypeScript + Vite
- Express server for `/api/*` proxying and production hosting
- Backend-first architecture: client -> backend -> Gemini API
- Web/PWA delivery for Android browsers

**Consultation Flow (`android_app/server.ts` -> backend):**

1. The mobile UI sends image or text interactions to the local Express server.
2. The server authenticates against `/auth/token`.
3. The server forwards the request to `/consult/image` or `/consult/text`.
4. The backend handles RAG + Gemini response generation.
5. The UI renders the medical response and recommended action.

**Optional native packaging:**
- `scripts/build_android_native.bat` builds a native debug APK with Capacitor.
- Main output: `releases/android/AMEFA-android_app-debug.apk`.

### 4. Observability Stack

**Components (docker-compose.observability.yml):**

| Service | Port | Responsibility |
|---------|------|-----------------|
| Prometheus | 9090 | Scraping FastAPI metrics @ :8000/metrics (JWT protected) |
| Alertmanager | 9093 | Alert evaluation and routing |
| Grafana | 3000 | Dashboards + alerting rules |

**Staging vs Production Alert Rules:**

| Alert | Staging Threshold | Production Threshold | Action |
|-------|-------------------|----------------------|--------|
| p95 stage latency | > 8s for 15m | > 6s for 10m | Warning |
| Audio degradation ratio | > 15% in 10m | > 8% in 10m | Warning |
| Circuit breaker open | for 5m | for 3m | Critical |

Files:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## Environment Configuration

**.env File**

```bash
# ── JWT Security ──
JWT_SECRET=<96-char-random-hex>          # Generated by setup.sh
JWT_PREVIOUS_SECRET=<96-char-random-hex> # Rotation
JWT_EXPIRES_SECONDS=900

# ── Network / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── Rate Limiting ──
RATE_LIMIT_PER_MINUTE=60

# ── Storage ──
STORAGE_PERSIST=false                    # If true: /tmp/consults/*.json

# ── Logging ──
LOG_LEVEL=INFO

# ── AI Services (default: disabled, stub behavior) ──
AI_LLM_ENABLED=false
AI_LLM_PROVIDER=ollama                   # ollama | openai_compatible
AI_LLM_MODEL=llama3.1:8b-instruct
AI_LLM_BASE_URL=http://ollama:11434      # or https://provider.example/v1
AI_LLM_OLLAMA_URL=http://ollama:11434    # legacy alias for ollama deployments

AI_TTS_ENABLED=false
AI_TTS_MODEL=musicgen
AI_TTS_URL=...

AI_STT_ENABLED=false                     # Uses fallback Whisper
AI_OCR_ENABLED=false                     # Tesseract local fallback

# ── Observability ──
OTEL_ENABLED=true                        # OpenTelemetry
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── Retry and Circuit Breaker ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## Testing and Validation

### 1. Unit Tests (backend/tests/)

```bash
python -m pytest backend/tests -v

# Coverage:
# - test_api_contract.py: Request/response validation
# - test_consult.py: Orchestration and budgets
# - test_input_validation.py: Decoding and precompression
# - test_llm_service.py: Circuit breaker + backoff
# - test_tts_service.py: Retry + degradation
```

### 2. Integration Tests (no real hardware)

```bash
bash scripts/test_integration.sh

# Steps:
# 1. docker-compose up
# 2. Wait /health (timeout 60s)
# 3. python scripts/simulate_device.py
# 4. docker-compose down
```

### 3. Performance Tuning

**Dashboard:** `docs/observability/grafana_consult_tuning_dashboard.json`

**Playbook:** `docs/observability/promql_tuning_playbook.md`

## Technical Troubleshooting

### JWT Expires Quickly

**Diagnosis:**

```bash
grep JWT_EXPIRES_SECONDS .env
grep "401 Unauthorized" logs/backend.log
timedatectl status  # Clock sync
```

**Solution:**

- Sync NTP on ESP32
- Increase `JWT_EXPIRES_SECONDS` (security-tradable)
- Verify `JWT_PREVIOUS_SECRET` deployment

### Circuit Breaker Open (LLM)

**Diagnosis:**

```
# Prometheus:
ai_circuit_breaker_events_total{service="llm", event="open"}

# Logs:
grep "circuit.*open" logs/backend.log
```

**Common Causes:**

- LLM timeout too low: increase `AI_LLM_TIMEOUT_SECONDS`
- Ollama unreachable: verify `AI_LLM_OLLAMA_URL` connectivity
- Rate limit: review exponential backoff

## Quick References

- Code: `backend/app/main.py`
- Config: `.env.example`
- Tests: `backend/tests/`
- Metrics: `backend/observability/metrics.py`
- Docker: `docker-compose.prod.yml`

