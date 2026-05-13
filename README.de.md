# AMEFA (Familien-Medizinischer Assistent) — Technische Dokumentation

Wenn du nur eine Anfangeranleitung brauchst, beginne mit [GUIA_USUARIO_DE.md](GUIA_USUARIO_DE.md).

## Empfohlener Pfad

- Endbenutzer: [GUIA_USUARIO_DE.md](GUIA_USUARIO_DE.md)
- Deployment/Betrieb: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- Setup und Tests: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- Zentrales Doku-Portal: [README.md](README.md)

## Architektur-Ubersicht

AMEFA ist eine intelligente medizinische Beratungsplattform, die verbindet:

- **Edge-Gerate** (ESP32-CAM oder Android-Clients)
- **FastAPI-Backend** (Audio/Bild-Verarbeitung, OCR, LLM, TTS)
- **Observability-Stack** (Prometheus, Alertmanager, Grafana)
- **Docker-Infrastruktur** (Docker Compose mit Profilen)

## Hauptkomponenten

### 1. FastAPI-Backend (backend/)

**Sicherheits-Stack:**
- JWT HS256 (python-jose 3.3.0): TTL 900s, Schlusselrotation mit `JWT_PREVIOUS_SECRET`
- Rate Limiting: 60 req/min global (slowapi), 20 req/min auf `/auth/token`
- CORS validiert gegen `CORS_ALLOWED_ORIGINS`
- Pydantic v2-Validierung: `extra="forbid"`, `str_strip_whitespace=True`

**Hauptrouten (app/routers/):**

| Route | Methode | Eingabe | Ausgabe | Notizen |
|-------|---------|---------|---------|---------|
| `/health` | GET | — | `{"status":"ok"}` | Public liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Issues bearer token |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | TTS aktiviert und JWT erforderlich |
| `/metrics` | GET | JWT Bearer | Prometheus-Text | Geschützte Metriken |

**Services (app/services/):**

| Service | Verantwortung | Fluss |
|---------|-----------------|-------|
| input_validation.py | Base64 dekodieren, MIME-Validierung, Vorkompression | Validierung → Dekoding → Speicherung |
| audio_processor.py | PCM → WAV, Energie-Normalisierung | Validierung → Vorbereitung |
| stt_service.py | Speech-to-Text (OpenAI Whisper Fallback) | Audio-Bytes → Transkription |
| ocr_service.py | Tesseract + Fallback-Kette | Bild → Text |
| rag_service.py | Vektorielle Dokumentensuche (Stub) | Anfrage → relevante Dokumente |
| llm_service.py | Antworterzeugung (LLaMA via ollama/vLLM + Fallback) | Kontext → Antworttext |
| tts_service.py | Sprachsynthese (MusicGen / TTS HTTP) | Text → Audio WAV |
| guardrails_service.py | Notfall-Erkennung, Flagging | Antwort → Dringlichkeitsstufe |
| consult_service.py | Haupt-Orchestrator | Audio/Bild → ConsultResult |

**Budgets und Degradation:**

Jede Stufe hat ein Latenz-Budget und kann sich degradieren:

```python
_STAGE_BUDGETS = {
    "stt": 15,       # Sekunden
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}
```

**Prometheus-Metriken:**

- `ai_stage_duration_seconds` (histogram): Latenz pro Stufe
- `ai_consult_degraded_total` (counter): Abfragen mit ubersprungenen Stufen
- `ai_circuit_breaker_events_total` (counter): Circuit-Breaker-Ereignisse
- `ai_input_size` (histogram): Eingabe-Bytes (Audio/Bild)

### 2. ESP32-Gerat (esp32_firmware/)

**Hardware:**
- Mikro: ESP32-S3 (Dual-Core 240MHz, PSRAM 8MB)
- Audio-Sensor: INMP441 (I2S RX 16kHz PCM 16-bit)
- Kamera: OV2640 (JPEG 320x240)
- Ausgabe: MAX98357A + 3W-Lautsprecher (I2S TX)
- Steuerung: Servo FS5106R (PWM 50Hz)

**Hauptfluss (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  // WiFi-Wiederverbindung
  if (!WiFi.isConnected()) {
    WiFi.reconnect();  // mit exponentiellem Backoff
  }
  
  // Token aktualisieren bei 80% TTL
  if (api_client.tokenTTL() < 900 * 0.2) {
    api_client.authenticate(DEVICE_ID);
  }
  
  // Audio-Erfassung (500 ms)
  audio_capture.capture(buffer, 500);
  api_client.postAudio(buffer, "diagnostische Sprache");
  
  // Wenn Antwort "activity_detected" enthalt
  if (response.ai_label == "activity_detected") {
    camera_capture.capture(jpeg_buffer);
    api_client.postImage(jpeg_buffer, "Foto analysieren");
  }
  
  delay(2000);
}
```

### 3. Observability-Stack

**Komponenten (docker-compose.observability.yml):**

| Service | Port | Verantwortung |
|---------|------|-----------------|
| Prometheus | 9090 | Scraping FastAPI-Metriken @ :8000/metrics (JWT-geschuetzt) |
| Alertmanager | 9093 | Benachrichtigungsbewertung und -weiterleitung |
| Grafana | 3000 | Dashboards + Warnregeln |

**Warnregeln (Staging vs Produktion):**

| Warnung | Staging | Produktion | Aktion |
|---------|---------|------------|--------|
| p95 Latenz-Stufe | > 8s fur 15m | > 6s fur 10m | Warnung |
| Audio-Degradation | > 15% in 10m | > 8% in 10m | Warnung |
| Circuit Breaker offen | fur 5m | fur 3m | Kritisch |

Dateien:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## Technische Konfiguration (Umgebungsvariablen)

**.env-Datei**

```bash
# ── JWT-Sicherheit ──
JWT_SECRET=<96-zeichen-zufallshex>
JWT_PREVIOUS_SECRET=<96-zeichen-zufallshex>
JWT_EXPIRES_SECONDS=900

# ── Netzwerk / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── Rate Limiting ──
RATE_LIMIT_PER_MINUTE=60

# ── Speicherung ──
STORAGE_PERSIST=false

# ── Protokollierung ──
LOG_LEVEL=INFO

# ── KI-Dienste ──
AI_LLM_ENABLED=false
AI_LLM_MODEL=llama3.1:8b-instruct
AI_LLM_OLLAMA_URL=http://ollama:11434

AI_TTS_ENABLED=false
AI_STT_ENABLED=false
AI_OCR_ENABLED=false

# ── Observability ──
OTEL_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── Retry und Circuit Breaker ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## Tests und Validierung

### 1. Unit Tests (backend/tests/)

```bash
python -m pytest backend/tests -v

# Abdeckung:
# - test_api_contract.py: Request/Response-Validierung
# - test_consult.py: Orchestrierung und Budgets
# - test_input_validation.py: Dekodierung und Vorkompression
```

### 2. Integrationstests (keine echte Hardware)

```bash
bash scripts/test_integration.sh

# Schritte:
# 1. docker-compose up
# 2. Warte auf /health (Timeout 60s)
# 3. python scripts/simulate_device.py
# 4. docker-compose down
```

### 3. Leistungsoptimierung

**Dashboard:** `docs/observability/grafana_consult_tuning_dashboard.json`

**Playbook:** `docs/observability/promql_tuning_playbook.md`

## Technische Fehlerbehebung

### JWT Verfällt Schnell

**Diagnose:**

```bash
grep JWT_EXPIRES_SECONDS .env
grep "401 Unauthorized" logs/backend.log
```

**Losung:**

- NTP auf ESP32 synchronisieren
- `JWT_EXPIRES_SECONDS` erhohen
- Deployment von `JWT_PREVIOUS_SECRET` uberprüfen

### Circuit Breaker Offen (LLM)

**Diagnose:**

```
ai_circuit_breaker_events_total{service="llm", event="open"}
```

**Häufige Ursachen:**

- LLM-Timeout zu niedrig: `AI_LLM_TIMEOUT_SECONDS` erhohen
- Ollama nicht erreichbar: Konnektivitat überprüfen
- Rate Limit: exponentiellen Backoff überprüfen

## Kurzreferenzen

- Code: `backend/app/main.py`
- Konfiguration: `.env.example`
- Tests: `backend/tests/`
- Metriken: `backend/observability/metrics.py`

