# AMEFA (Assistente Medico Familiare) — Documentazione Tecnica

Se ti serve solo una guida per principianti, inizia da [GUIA_USUARIO_IT.md](GUIA_USUARIO_IT.md).

## Percorso Consigliato

- Utente finale: [GUIA_USUARIO_IT.md](GUIA_USUARIO_IT.md)
- Deploy/operazioni: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- Setup e test: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- Portale documentazione completo: [README.md](README.md)

## Panoramica dell''Architettura

AMEFA è una piattaforma intelligente di consulto medico che collega:

- **Dispositivi edge** (ESP32-CAM o client Android)
- **Backend FastAPI** (elaborazione audio, immagini, OCR, LLM, TTS)
- **Stack di osservabilita** (Prometheus, Alertmanager, Grafana)
- **Infrastruttura Docker** (Docker Compose con profili)

## Componenti Principali

### 1. Backend FastAPI (backend/)

**Stack di Sicurezza:**
- JWT HS256 (python-jose 3.3.0): TTL 900s, rotazione chiave con `JWT_PREVIOUS_SECRET`
- Rate limiting: 60 req/min globale (slowapi), 20 req/min su `/auth/token`
- CORS validato contro `CORS_ALLOWED_ORIGINS`
- Validazione Pydantic v2: `extra="forbid"`, `str_strip_whitespace=True`

**Rotte Principali (app/routers/):**

| Rotta | Metodo | Input | Output | Note |
|-------|--------|-------|--------|------|
| `/health` | GET | — | `{"status":"ok"}` | Public liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Issues bearer token |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | TTS enabled and JWT required |
| `/metrics` | GET | JWT Bearer | Prometheus text | Protected metrics |

**Servizi (app/services/):**

| Servizio | Responsabilita | Flusso |
|----------|-----------------|--------|
| input_validation.py | Decodifica base64, validazione MIME, precompressione | Validazione → Decodifica → Salvataggio |
| audio_processor.py | PCM → WAV, normalizzazione energia | Validazione → Preprocessazione |
| stt_service.py | Speech-to-text (fallback Whisper OpenAI) | Bytes audio → trascrizione |
| ocr_service.py | Tesseract + catena fallback | Immagine → testo |
| rag_service.py | Ricerca vettoriale documenti (stub) | Query → documenti rilevanti |
| llm_service.py | Generazione risposta (LLaMA via ollama/vLLM + fallback) | Contesto → testo risposta |
| tts_service.py | Sintesi vocale (MusicGen / TTS HTTP) | Testo → audio WAV |
| guardrails_service.py | Rilevamento emergenza, flagging | Risposta → urgency_level |
| consult_service.py | Orchestratore principale | Audio/Immagine → ConsultResult |

**Budget e Degradazione:**

Ogni stadio ha un budget di latenza e puo degradarsi:

```python
_STAGE_BUDGETS = {
    "stt": 15,       # secondi
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}
```

### 2. Dispositivo ESP32 (esp32_firmware/)

**Hardware:**
- Micro: ESP32-S3 (Dual-core 240MHz, PSRAM 8MB)
- Sensore audio: INMP441 (I2S RX 16kHz PCM 16-bit)
- Fotocamera: OV2640 (JPEG 320x240)
- Output: MAX98357A + altoparlante 3W (I2S TX)
- Controllo: Servo FS5106R (PWM 50Hz)

**Flusso Principale (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  // Riconnessione WiFi
  if (!WiFi.isConnected()) {
    WiFi.reconnect();  // con backoff esponenziale
  }
  
  // Aggiorna token al 80% TTL
  if (api_client.tokenTTL() < 900 * 0.2) {
    api_client.authenticate(DEVICE_ID);
  }
  
  // Cattura audio (500 ms)
  audio_capture.capture(buffer, 500);
  api_client.postAudio(buffer, "diagnosi vocale");
  
  // Se risposta contiene "activity_detected"
  if (response.ai_label == "activity_detected") {
    camera_capture.capture(jpeg_buffer);
    api_client.postImage(jpeg_buffer, "analizza foto");
  }
  
  delay(2000);
}
```

### 3. Stack di Osservabilita

**Componenti (docker-compose.observability.yml):**

| Servizio | Porta | Responsabilita |
|----------|-------|-----------------|
| Prometheus | 9090 | Scraping metriche FastAPI @ :8000/metrics (protetto da JWT) |
| Alertmanager | 9093 | Valutazione e routing avvisi |
| Grafana | 3000 | Dashboard + regole avvisi |

**Regole di Avviso (Staging vs Produzione):**

| Avviso | Staging | Produzione | Azione |
|--------|---------|------------|--------|
| p95 latenza stadio | > 8s per 15m | > 6s per 10m | Avvertimento |
| Rapporto degradazione audio | > 15% in 10m | > 8% in 10m | Avvertimento |
| Circuit breaker aperto | per 5m | per 3m | Critico |

File:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## Configurazione Tecnica (Variabili di Ambiente)

**.env File**

```bash
# ── Sicurezza JWT ──
JWT_SECRET=<96-char-random-hex>
JWT_PREVIOUS_SECRET=<96-char-random-hex>
JWT_EXPIRES_SECONDS=900

# ── Rete / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── Rate Limiting ──
RATE_LIMIT_PER_MINUTE=60

# ── Archiviazione ──
STORAGE_PERSIST=false

# ── Logging ──
LOG_LEVEL=INFO

# ── Servizi IA ──
AI_LLM_ENABLED=false
AI_LLM_MODEL=llama3.1:8b-instruct
AI_LLM_OLLAMA_URL=http://ollama:11434

AI_TTS_ENABLED=false
AI_STT_ENABLED=false
AI_OCR_ENABLED=false

# ── Osservabilita ──
OTEL_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── Retry e Circuit Breaker ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## Test e Validazione

### 1. Test Unitari (backend/tests/)

```bash
python -m pytest backend/tests -v

# Copertura:
# - test_api_contract.py: Validazione request/response
# - test_consult.py: Orchestrazione e budget
# - test_input_validation.py: Decodifica e precompressione
```

### 2. Test d''Integrazione (senza hardware reale)

```bash
bash scripts/test_integration.sh

# Passi:
# 1. docker-compose up
# 2. Attesa /health (timeout 60s)
# 3. python scripts/simulate_device.py
# 4. docker-compose down
```

### 3. Tuning delle Prestazioni

**Dashboard:** `docs/observability/grafana_consult_tuning_dashboard.json`

**Playbook:** `docs/observability/promql_tuning_playbook.md`

## Troubleshooting Tecnico

### JWT Scade Rapidamente

**Diagnosi:**

```bash
grep JWT_EXPIRES_SECONDS .env
grep "401 Unauthorized" logs/backend.log
```

**Soluzione:**

- Sincronizzare NTP su ESP32
- Aumentare `JWT_EXPIRES_SECONDS`
- Verificare il deployment di `JWT_PREVIOUS_SECRET`

### Circuit Breaker Aperto (LLM)

**Diagnosi:**

```
ai_circuit_breaker_events_total{service="llm", event="open"}
```

**Cause Frequenti:**

- Timeout LLM troppo basso: aumentare `AI_LLM_TIMEOUT_SECONDS`
- Ollama non raggiungibile: verificare connettivita
- Rate limit: rivedere backoff esponenziale

## Riferimenti Rapidi

- Codice: `backend/app/main.py`
- Configurazione: `.env.example`
- Test: `backend/tests/`
- Metriche: `backend/observability/metrics.py`

