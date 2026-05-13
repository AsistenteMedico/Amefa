# AMEFA (परिवारी चिकित्सा सहायक) — तकनीकी दस्तावेज़

अगर आपको केवल शुरुआती मार्गदर्शिका चाहिए, तो पहले [GUIA_USUARIO_HI.md](GUIA_USUARIO_HI.md) देखें।

## अनुशंसित पथ

- अंतिम उपयोगकर्ता: [GUIA_USUARIO_HI.md](GUIA_USUARIO_HI.md)
- डिप्लॉय/ऑपरेशंस: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- सेटअप और परीक्षण: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- मुख्य दस्तावेज़ पोर्टल: [README.md](README.md)

## आर्किटेक्चर अवलोकन

AMEFA एक बुद्धिमान चिकित्सा परामर्श प्लेटफ़ॉर्म है जो जुड़ता है:

- **एज डिवाइस** (ESP32-CAM या Android क्लाइंट)
- **FastAPI बैकएंड** (ऑडियो/इमेज प्रोसेसिंग, OCR, LLM, TTS)
- **अवलोकन क्षमता स्टैक** (Prometheus, Alertmanager, Grafana)
- **Docker अवसंरचना** (Docker Compose with profiles)

## मुख्य घटक

### 1. FastAPI बैकएंड (backend/)

**सुरक्षा स्टैक:**
- JWT HS256 (python-jose 3.3.0): TTL 900s, `JWT_PREVIOUS_SECRET` के साथ कुंजी रोटेशन
- दर सीमा: 60 req/min वैश्विक (slowapi), 20 req/min पर `/auth/token`
- CORS `CORS_ALLOWED_ORIGINS` के विरुद्ध सत्यापित
- Pydantic v2 सत्यापन: `extra="forbid"`, `str_strip_whitespace=True`

**मुख्य मार्ग (app/routers/):**

| मार्ग | विधि | इनपुट | आउटपुट | नोट्स |
|-------|------|-------|---------|-------|
| `/health` | GET | — | `{"status":"ok"}` | Public liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Issues bearer token |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | TTS enabled and JWT required |
| `/metrics` | GET | JWT Bearer | Prometheus text | Protected metrics |

**सेवाएं (app/services/):**

| सेवा | जिम्मेदारी | प्रवाह |
|------|-----------|-------|
| input_validation.py | Base64 डिकोड, MIME सत्यापन, प्रीकम्प्रेसन | सत्यापन → डिकोड → भंडारण |
| audio_processor.py | PCM → WAV, ऊर्जा सामान्यीकरण | सत्यापन → प्रीप्रोसेसिंग |
| stt_service.py | वाक् से पाठ (OpenAI Whisper फॉलबैक) | ऑडियो बाइट्स → प्रतिलेखन |
| ocr_service.py | Tesseract + फॉलबैक श्रृंखला | छवि → पाठ |
| rag_service.py | वेक्टर दस्तावेज़ खोज (स्टब) | प्रश्न → प्रासंगिक दस्तावेज़ |
| llm_service.py | प्रतिक्रिया पीढ़ी (LLaMA via ollama/vLLM + फॉलबैक) | संदर्भ → प्रतिक्रिया पाठ |
| tts_service.py | वाक् संश्लेषण (MusicGen / TTS HTTP) | पाठ → ऑडियो WAV |
| guardrails_service.py | आपातकाल का पता लगाना, ध्वज | प्रतिक्रिया → urgency_level |
| consult_service.py | मुख्य समन्वयक | ऑडियो/छवि → ConsultResult |

**बजट और ह्रास:**

प्रत्येक चरण की विलंबता बजट है और ह्रास हो सकता है:

```python
_STAGE_BUDGETS = {
    "stt": 15,       # सेकंड
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}
```

### 2. ESP32 डिवाइस (esp32_firmware/)

**हार्डवेयर:**
- माइक्रो: ESP32-S3 (डुअल-कोर 240MHz, PSRAM 8MB)
- ऑडियो सेंसर: INMP441 (I2S RX 16kHz PCM 16-bit)
- कैमरा: OV2640 (JPEG 320x240)
- आउटपुट: MAX98357A + 3W स्पीकर (I2S TX)
- नियंत्रण: Servo FS5106R (PWM 50Hz)

**मुख्य प्रवाह (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  // WiFi पुनः कनेक्शन
  if (!WiFi.isConnected()) {
    WiFi.reconnect();  // घातीय बैकऑफ के साथ
  }
  
  // 80% TTL पर टोकन ताज़ा करें
  if (api_client.tokenTTL() < 900 * 0.2) {
    api_client.authenticate(DEVICE_ID);
  }
  
  // ऑडियो कैप्चर करें (500 ms)
  audio_capture.capture(buffer, 500);
  api_client.postAudio(buffer, "नैदानिक भाषण");
  
  // यदि प्रतिक्रिया में "activity_detected" है
  if (response.ai_label == "activity_detected") {
    camera_capture.capture(jpeg_buffer);
    api_client.postImage(jpeg_buffer, "फोटो विश्लेषण करें");
  }
  
  delay(2000);
}
```

### 3. अवलोकन क्षमता स्टैक

**घटक (docker-compose.observability.yml):**

| सेवा | पोर्ट | जिम्मेदारी |
|------|------|-----------|
| Prometheus | 9090 | FastAPI मेट्रिक्स स्क्रैपिंग @ :8000/metrics (JWT संरक्षित) |
| Alertmanager | 9093 | सतर्कता मूल्यांकन और रूटिंग |
| Grafana | 3000 | डैशबोर्ड + सतर्कता नियम |

**सतर्कता नियम (स्टेजिंग vs उत्पादन):**

| सतर्कता | स्टेजिंग | उत्पादन | क्रिया |
|---------|---------|---------|--------|
| p95 चरण विलंबता | > 8s 15m के लिए | > 6s 10m के लिए | चेतावनी |
| ऑडियो ह्रास अनुपात | > 15% 10m में | > 8% 10m में | चेतावनी |
| सर्किट ब्रेकर खुला | 5m के लिए | 3m के लिए | गंभीर |

फ़ाइलें:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## तकनीकी कॉन्फ़िगरेशन (पर्यावरण चर)

**.env फ़ाइल**

```bash
# ── JWT सुरक्षा ──
JWT_SECRET=<96-char-random-hex>
JWT_PREVIOUS_SECRET=<96-char-random-hex>
JWT_EXPIRES_SECONDS=900

# ── नेटवर्क / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── दर सीमा ──
RATE_LIMIT_PER_MINUTE=60

# ── भंडारण ──
STORAGE_PERSIST=false

# ── लॉगिंग ──
LOG_LEVEL=INFO

# ── AI सेवाएं ──
AI_LLM_ENABLED=false
AI_LLM_MODEL=llama3.1:8b-instruct
AI_LLM_OLLAMA_URL=http://ollama:11434

AI_TTS_ENABLED=false
AI_STT_ENABLED=false
AI_OCR_ENABLED=false

# ── अवलोकन क्षमता ──
OTEL_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── पुनः प्रयास और सर्किट ब्रेकर ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## परीक्षण और सत्यापन

### 1. यूनिट परीक्षण (backend/tests/)

```bash
python -m pytest backend/tests -v

# कवरेज:
# - test_api_contract.py: अनुरोध/प्रतिक्रिया सत्यापन
# - test_consult.py: समन्वय और बजट
# - test_input_validation.py: डिकोडिंग और प्रीकम्प्रेसन
```

### 2. एकीकरण परीक्षण (कोई वास्तविक हार्डवेयर नहीं)

```bash
bash scripts/test_integration.sh

# कदम:
# 1. docker-compose up
# 2. /health की प्रतीक्षा करें (timeout 60s)
# 3. python scripts/simulate_device.py
# 4. docker-compose down
```

### 3. प्रदर्शन ट्यूनिंग

**डैशबोर्ड:** `docs/observability/grafana_consult_tuning_dashboard.json`

**प्लेबुक:** `docs/observability/promql_tuning_playbook.md`

## तकनीकी समस्या निवारण

### JWT तेजी से समाप्त होता है

**निदान:**

```bash
grep JWT_EXPIRES_SECONDS .env
grep "401 Unauthorized" logs/backend.log
```

**समाधान:**

- ESP32 पर NTP सिंक करें
- `JWT_EXPIRES_SECONDS` बढ़ाएं
- `JWT_PREVIOUS_SECRET` तैनाती सत्यापित करें

### सर्किट ब्रेकर खुला (LLM)

**निदान:**

```
ai_circuit_breaker_events_total{service="llm", event="open"}
```

**सामान्य कारण:**

- LLM टाइमआउट बहुत कम: `AI_LLM_TIMEOUT_SECONDS` बढ़ाएं
- Ollama अप्राप्य: कनेक्टिविटी सत्यापित करें
- दर सीमा: घातीय बैकऑफ की समीक्षा करें

## त्वरित संदर्भ

- कोड: `backend/app/main.py`
- कॉन्फ़िगरेशन: `.env.example`
- परीक्षण: `backend/tests/`
- मेट्रिक्स: `backend/observability/metrics.py`

