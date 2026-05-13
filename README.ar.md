# AMEFA (مساعد طبي عائلي) — التوثيق التقني

إذا كنت تحتاج فقط إلى دليل للمبتدئين، فابدأ بـ [GUIA_USUARIO_AR.md](GUIA_USUARIO_AR.md).

## المسار الموصى به

- المستخدم النهائي: [GUIA_USUARIO_AR.md](GUIA_USUARIO_AR.md)
- النشر والتشغيل: [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md) -> [PRODUCTION_DEPLOYMENT.md](PRODUCTION_DEPLOYMENT.md)
- الإعداد والاختبارات: [SETUP.md](SETUP.md) + [TESTING.md](TESTING.md)
- بوابة التوثيق الرئيسية: [README.md](README.md)

## نظرة عامة على الهندسة المعمارية

AMEFA هي منصة استشارة طبية ذكية تربط:

- **أجهزة Edge** (ESP32-CAM أو عملاء Android)
- **FastAPI Backend** (معالجة الصوت والصور وOCR وLLM وTTS)
- **مكدس المراقبة** (Prometheus و Alertmanager و Grafana)
- **البنية التحتية لـ Docker** (Docker Compose مع الملفات الشخصية)

## المكونات الرئيسية

### 1. FastAPI Backend (backend/)

**مكدس الأمان:**
- JWT HS256 (python-jose 3.3.0): TTL 900s، تدوير المفتاح باستخدام `JWT_PREVIOUS_SECRET`
- تحديد السرعة: 60 req/min عام (slowapi)، 20 req/min على `/auth/token`
- التحقق من CORS مقابل `CORS_ALLOWED_ORIGINS`
- التحقق من Pydantic v2: `extra="forbid"`، `str_strip_whitespace=True`

**المسارات الرئيسية (app/routers/):**

| مسار | طريقة | الإدخال | الإخراج | الملاحظات |
|------|------|--------|---------|-----------|
| `/health` | GET | — | `{"status":"ok"}` | Public liveness |
| `/auth/token` | POST | JSON body `{subject}` | TokenResponse | Issues bearer token |
| `/audio` | POST | AudioPayload: `device_id`, `timestamp`, `sample_rate`, `channels`, `audio_base64` | AudioResult | JWT required |
| `/image` | POST | ImagePayload: `device_id`, `timestamp`, `format`, `image_base64` | ImageResult | JWT required |
| `/consult/audio` | POST | ConsultAudioPayload: `device_id`, `timestamp`, `language`, `query_type`, `audio_base64`, `transcript_hint?` | ConsultResult | JWT required |
| `/consult/image` | POST | ConsultImagePayload: `device_id`, `timestamp`, `language`, `query_type`, `format`, `image_base64`, `question?`, `ocr_hint?` | ConsultResult | JWT required |
| `/consult/{id}` | GET | consult_id | ConsultResult | JWT required |
| `/consult/{id}/tts` | GET | consult_id | audio/wav | TTS enabled and JWT required |
| `/metrics` | GET | JWT Bearer | Prometheus text | Protected metrics |

**الخدمات (app/services/):**

| الخدمة | المسؤولية | التدفق |
|--------|-----------|--------|
| input_validation.py | فك تشفير base64، التحقق من MIME، الضغط المسبق | التحقق → فك التشفير → التخزين |
| audio_processor.py | PCM → WAV، تطبيع الطاقة | التحقق → المعالجة المسبقة |
| stt_service.py | التحويل الكلام إلى نص (OpenAI Whisper fallback) | بايتات الصوت → النسخ |
| ocr_service.py | Tesseract + سلسلة fallback | الصورة → النص |
| rag_service.py | البحث المتجه في المستندات (stub) | الاستعلام → المستندات ذات الصلة |
| llm_service.py | توليد الرد (LLaMA عبر ollama/vLLM + fallback) | السياق → نص الرد |
| tts_service.py | تخليق الكلام (MusicGen / TTS HTTP) | النص → صوت WAV |
| guardrails_service.py | اكتشاف الطوارئ والوضع العلم | الرد → urgency_level |
| consult_service.py | المنسق الرئيسي | الصوت/الصورة → ConsultResult |

**الميزانيات والتدهور:**

لكل مرحلة ميزانية زمن انتظار وقد تتدهور:

```python
_STAGE_BUDGETS = {
    "stt": 15,       # ثانية
    "ocr": 8,
    "rag": 5,
    "llm": 20,
    "tts": 10,
    "overall": 60
}
```

### 2. جهاز ESP32 (esp32_firmware/)

**الأجهزة:**
- مايكرو: ESP32-S3 (ثنائي النواة 240MHz، PSRAM 8MB)
- مستشعر الصوت: INMP441 (I2S RX 16kHz PCM 16-bit)
- الكاميرا: OV2640 (JPEG 320x240)
- الإخراج: MAX98357A + مكبر صوت 3W (I2S TX)
- التحكم: Servo FS5106R (PWM 50Hz)

**التدفق الرئيسي (src/main.cpp):**

```cpp
setup() {
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  api_client.authenticate(DEVICE_ID);
}

loop() {
  // إعادة الاتصال بـ WiFi
  if (!WiFi.isConnected()) {
    WiFi.reconnect();  // مع الانحدار الأسي
  }
  
  // تحديث الرمز بنسبة 80٪ من TTL
  if (api_client.tokenTTL() < 900 * 0.2) {
    api_client.authenticate(DEVICE_ID);
  }
  
  // التقاط الصوت (500 ms)
  audio_capture.capture(buffer, 500);
  api_client.postAudio(buffer, "كلام تشخيصي");
  
  // إذا كان الرد يحتوي على "activity_detected"
  if (response.ai_label == "activity_detected") {
    camera_capture.capture(jpeg_buffer);
    api_client.postImage(jpeg_buffer, "تحليل الصورة");
  }
  
  delay(2000);
}
```

### 3. مكدس المراقبة

**المكونات (docker-compose.observability.yml):**

| الخدمة | المنفذ | المسؤولية |
|--------|--------|-----------|
| Prometheus | 9090 | كشط مقاييس FastAPI @ :8000/metrics (محمي بـ JWT) |
| Alertmanager | 9093 | تقييم التنبيهات والتوجيه |
| Grafana | 3000 | لوحات المعلومات + قواعد التنبيهات |

**قواعد التنبيهات (الاختبار مقابل الإنتاج):**

| تنبيه | الاختبار | الإنتاج | الإجراء |
|-------|---------|---------|--------|
| زمن انتظار المرحلة p95 | > 8s لمدة 15m | > 6s لمدة 10m | تحذير |
| نسبة تدهور الصوت | > 15% في 10m | > 8% في 10m | تحذير |
| قاطع الدائرة مفتوح | لمدة 5m | لمدة 3m | حرج |

الملفات:
- `docs/observability/prometheus_alert_rules.staging.yml`
- `docs/observability/prometheus_alert_rules.production.yml`

## التكوين التقني (متغيرات البيئة)

**.env ملف**

```bash
# ── أمان JWT ──
JWT_SECRET=<96-char-random-hex>
JWT_PREVIOUS_SECRET=<96-char-random-hex>
JWT_EXPIRES_SECONDS=900

# ── الشبكة / CORS ──
CORS_ALLOWED_ORIGINS=https://192.168.1.100

# ── تحديد السرعة ──
RATE_LIMIT_PER_MINUTE=60

# ── التخزين ──
STORAGE_PERSIST=false

# ── تسجيل ──
LOG_LEVEL=INFO

# ── خدمات الذكاء الاصطناعي ──
AI_LLM_ENABLED=false
AI_LLM_MODEL=llama3.1:8b-instruct
AI_LLM_OLLAMA_URL=http://ollama:11434

AI_TTS_ENABLED=false
AI_STT_ENABLED=false
AI_OCR_ENABLED=false

# ── المراقبة ──
OTEL_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

# ── إعادة المحاولة وقاطع الدائرة ──
AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.70
AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS=0.50
```

## الاختبار والتحقق

### 1. اختبارات الوحدة (backend/tests/)

```bash
python -m pytest backend/tests -v

# التغطية:
# - test_api_contract.py: التحقق من الطلب/الرد
# - test_consult.py: التنسيق والميزانيات
# - test_input_validation.py: فك التشفير والضغط المسبق
```

### 2. اختبارات التكامل (بدون أجهزة حقيقية)

```bash
bash scripts/test_integration.sh

# الخطوات:
# 1. docker-compose up
# 2. انتظار /health (timeout 60s)
# 3. python scripts/simulate_device.py
# 4. docker-compose down
```

### 3. ضبط الأداء

**لوحة المعلومات:** `docs/observability/grafana_consult_tuning_dashboard.json`

**كتيب:** `docs/observability/promql_tuning_playbook.md`

## استكشاف الأخطاء التقنية

### انتهاء صلاحية JWT بسرعة

**التشخيص:**

```bash
grep JWT_EXPIRES_SECONDS .env
grep "401 Unauthorized" logs/backend.log
```

**الحل:**

- مزامنة NTP على ESP32
- زيادة `JWT_EXPIRES_SECONDS`
- التحقق من نشر `JWT_PREVIOUS_SECRET`

### قاطع الدائرة مفتوح (LLM)

**التشخيص:**

```
ai_circuit_breaker_events_total{service="llm", event="open"}
```

**الأسباب الشائعة:**

- انتهاء الصلاحية LLM منخفض جداً: زيادة `AI_LLM_TIMEOUT_SECONDS`
- Ollama غير قابل للوصول: التحقق من الاتصال
- تحديد السرعة: مراجعة الانحدار الأسي

## المراجع السريعة

- الكود: `backend/app/main.py`
- التكوين: `.env.example`
- الاختبارات: `backend/tests/`
- المقاييس: `backend/observability/metrics.py`

