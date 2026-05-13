# AMEFA (Assistant Medical Familial) — Documentation Technique

Si tu veux un guide debutant, commence par [GUIA_USUARIO_FR.md](GUIA_USUARIO_FR.md).

## Parcours Recommande

- Utilisateur final: [GUIA_USUARIO_FR.md](GUIA_USUARIO_FR.md)
- Deploiement/operations: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- Installation et tests: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- Portail principal de documentation: [README.md](README.md)

## Vision Generale de l''Architecture

AMEFA est une plateforme intelligente de consultation medicale connectant:

- **Appareils edge** (ESP32-CAM ou clients Android)
- **Backend FastAPI** (traitement audio, image, OCR, LLM, TTS)
- **Stack d''observabilite** (Prometheus, Alertmanager, Grafana)
- **Infrastructure Docker** (Docker Compose avec profiles)

## Composants Principaux

### 1. Backend FastAPI (backend/)

**Stack de Securite:**
- JWT HS256 (python-jose 3.3.0): TTL 900s, rotation de clé avec `JWT_PREVIOUS_SECRET`
- Rate limiting: 60 req/min global (slowapi), 20 req/min sur `/auth/token`
- CORS validé contre `CORS_ALLOWED_ORIGINS`
- Validation Pydantic v2: `extra="forbid"`, `str_strip_whitespace=True`

**Routes Principales (app/routers/):**

| Route | Methode | Entree | Sortie | Notes |
|-------|---------|--------|--------|-------|
| `/health` | GET | — | `{"status":"ok"}` | Public liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Issues bearer token |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | TTS enabled and JWT required |
| `/metrics` | GET | JWT Bearer | Prometheus text | Protected metrics |

**Services (app/services/):**

| Service | Responsabilite | Flux |
|---------|-----------------|------|
| input_validation.py | Decodage base64, validation MIME, precompression | Validation → Decode → Save |
| audio_processor.py | PCM → WAV, normalisation energie | Validation → Preprocessing |
| stt_service.py | Speech-to-text (Whisper fallback OpenAI) | Audio bytes → transcription |
| ocr_service.py | Tesseract + fallback chain | Image → texte |
| rag_service.py | Recherche vectorielle documents (stub) | Query → docs relevant |
| llm_service.py | Generation reponse (LLaMA via ollama/vLLM + fallback) | Contexte → texte |
| tts_service.py | Synthese vocale (MusicGen / TTS HTTP) | Texte → audio WAV |
| guardrails_service.py | Detection urgence, flagging | Reponse → urgency_level |
| consult_service.py | Orchestrateur principal | Audio/Image → ConsultResult |

**Budgets et Degradation:**

Chaque etape a un budget de latence et peut se degrader:

```python
_STAGE_BUDGETS = {
    "stt": 15,       # secondes
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}
```

**Metriques Prometheus:**

- `ai_stage_duration_seconds` (histogram): latence par etape
- `ai_consult_degraded_total` (counter): consultations avec etapes sautees
- `ai_circuit_breaker_events_total` (counter): evenements circuit breaker
- `ai_input_size` (histogram): octets entree (audio/image)
- `ai_ocr_fallback_counter` (counter): tentatives fallback OCR

### 2. Appareil ESP32 (esp32_firmware/)

**Hardware:**
- Micro: ESP32-S3 (Dual-core 240MHz, PSRAM 8MB)
- Capteur audio: INMP441 (I2S RX 16kHz PCM 16-bit)
- Camera: OV2640 (JPEG 320x240)
- Sortie: MAX98357A + haut-parleur 3W (I2S TX)
- Controle: Servo FS5106R (PWM 50Hz)

**Flux Principal (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  // Reconnexion WiFi
  if (!WiFi.isConnected()) {
    WiFi.reconnect();  // avec backoff exponentiel
  }
  
  // Rafraichit token à 80% du TTL
  if (api_client.tokenTTL() < 900 * 0.2) {
    api_client.authenticate(DEVICE_ID);
  }
  
  // Capture audio (500 ms)
  audio_capture.capture(buffer, 500);
  api_client.postAudio(buffer, "diagnostic parole");
  
  // Si reponse contient "activity_detected"
  if (response.ai_label == "activity_detected") {
    camera_capture.capture(jpeg_buffer);
    api_client.postImage(jpeg_buffer, "analyser photo");
  }
  
  delay(2000);
}
```

### 3. Stack d''Observabilite

**Composants (docker-compose.observability.yml):**

| Service | Port | Responsabilite |
|---------|------|-----------------|
| Prometheus | 9090 | Scraping metriques FastAPI @ :8000/metrics (protege par JWT) |
| Alertmanager | 9093 | Evaluation et routage alertes |
| Grafana | 3000 | Dashboards + regles alertes |

**Regles Alertes (Staging vs Production):**

| Alerte | Staging | Production | Action |
|--------|---------|------------|--------|
| p95 latence etape | > 8s par 15m | > 6s par 10m | Warning |
| Ratio degradation audio | > 15% en 10m | > 8% en 10m | Warning |
| Circuit breaker ouvert | par 5m | par 3m | Critical |

Fichiers:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## Configuration Technique (Variables d''Environnement)

**.env File**

```bash
# ── Securite JWT ──
JWT_SECRET=<96-char-random-hex>
JWT_PREVIOUS_SECRET=<96-char-random-hex>
JWT_EXPIRES_SECONDS=900

# ── Reseau / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── Rate Limiting ──
RATE_LIMIT_PER_MINUTE=60

# ── Storage ──
STORAGE_PERSIST=false

# ── Logging ──
LOG_LEVEL=INFO

# ── AI Services ──
AI_LLM_ENABLED=false
AI_LLM_MODEL=llama3.1:8b-instruct
AI_LLM_OLLAMA_URL=http://ollama:11434

AI_TTS_ENABLED=false
AI_STT_ENABLED=false
AI_OCR_ENABLED=false

# ── Observabilite ──
OTEL_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── Retry et Circuit Breaker ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## Tests et Validation

### 1. Tests Unitaires (backend/tests/)

```bash
python -m pytest backend/tests -v

# Couverture:
# - test_api_contract.py: Validation request/response
# - test_consult.py: Orchestration et budgets
# - test_input_validation.py: Decodage et precompression
# - test_llm_service.py: Circuit breaker + backoff
```

### 2. Tests Integration (pas de hardware reel)

```bash
bash scripts/test_integration.sh

# Etapes:
# 1. docker-compose up
# 2. Attend /health (timeout 60s)
# 3. python scripts/simulate_device.py
# 4. docker-compose down
```

### 3. Tuning Performance

**Dashboard:** `docs/observability/grafana_consult_tuning_dashboard.json`

**Playbook:** `docs/observability/promql_tuning_playbook.md`

## Depannage Technique

### JWT Expire Rapidement

**Diagnostique:**

```bash
grep JWT_EXPIRES_SECONDS .env
grep "401 Unauthorized" logs/backend.log
```

**Solution:**

- Synchroniser NTP sur ESP32
- Augmenter `JWT_EXPIRES_SECONDS`
- Verifier le deploiement `JWT_PREVIOUS_SECRET`

### Circuit Breaker Ouvert (LLM)

**Diagnostique:**

```
ai_circuit_breaker_events_total{service="llm", event="open"}
```

**Causes Frequentes:**

- Timeout LLM trop bas: augmenter `AI_LLM_TIMEOUT_SECONDS`
- Ollama inaccessible: verifier connectivite
- Rate limit: revoir backoff exponentiel

## References Rapides

- Code: `backend/app/main.py`
- Config: `.env.example`
- Tests: `backend/tests/`
- Metriques: `backend/observability/metrics.py`

