# ARCHITECTURE — Sistema Integrado de Consulta Médica

Plataforma para consultas médicas inteligentes: dispositivo ESP32 (audio/imagen) → Backend Python (AI/RAG) → Móvil Android.

---

## 1. Componentes Principales

### Backend (Python FastAPI)
- **app/main.py**: Servidor HTTP con middleware (JWT, rate-limit, CORS)
- **app/services/**: Procesamiento AI (STT, OCR, RAG, LLM, TTS, guardrails)
- **app/routers/**: Endpoints REST (/consult/audio, /consult/image, /consult/{id}/tts)
- **app/models/schemas.py**: Validación Pydantic de requests/responses
- **app/utils/storage.py**: Almacenamiento en-memoria + persistencia en disco (configurable)
- **app/config.py**: Centralizado de variables de entorno (validación tipada, fallbacks)

### Android (Kotlin + Jetpack Compose)
- **viewmodel/ConsultViewModel.kt**: Lógica de estado (MVVM)
- **data/ConsultRepository.kt**: Llamadas API con retry exponencial
- **data/TokenManager.kt**: JWT via SecurePreferences + refresh automático
- **ui/ConsultScreen.kt**: Compose UI (grabar audio, seleccionar imagen, mostrar respuesta)

### ESP32 (C++ PlatformIO)
- **main.cpp**: WiFi + API REST al backend (envía audio/imagen)
- **audio_capture.cpp**: Captura micrófono (PCM 16-bit, 16kHz)
- **camera_capture.cpp**: Captura cámara (JPEG)
- **servo_control.cpp**: Control de servomotores (posicionamiento)

---

## 2. Flujos de Datos

### Flujo 1: Consulta por Audio (Síntomas)

```
┌──────────────────────────────────────────────────────────────────┐
│ USUARIO: Presiona grabar → habla síntomas → presiona enviar      │
└─────────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
        ┌─────────────────────────────────────────┐
        │ Android ConsultScreen.kt                 │
        │ • MediaRecorder captura PCM 16-bit       │
        │ • Base64.NO_WRAP encoding                │
        │ • POST /consult/audio                    │
        └────────┬────────────────────────────────┘
                 │
                 │ HTTP + JWT
                 ▼
        ┌─────────────────────────────────────────┐
        │ Backend /consult/audio endpoint          │
        │ • input_validation.validate_timestamp()  │
        │ • input_validation._validate_base64...   │
        │ • input_validation.decode_audio_pcm..    │
        └────────┬────────────────────────────────┘
                 │
                 ▼
        ┌─────────────────────────────────────────┐
        │ audio_processor.py                       │
        │ • audio_processor.process_audio()        │
        │ • stt_service.transcribe() → STT         │
        │ • rag_service.retrieve_docs()            │
        │ • llm_service.generate_response()        │
        │ • guardrails_service.assess_urgency()    │
        │ • tts_service.synthesize() → audio       │
        └────────┬────────────────────────────────┘
                 │
                 ▼
        ┌─────────────────────────────────────────┐
        │ storage.py: Almacenar ConsultResult      │
        │ • En-memoria (dict)                      │
        │ • Disco (si STORAGE_PERSIST=true)        │
        └────────┬────────────────────────────────┘
                 │
                 │ HTTP response ConsultResult
                 ▼
        ┌─────────────────────────────────────────┐
        │ Android ConsultViewModel.kt              │
        │ • Mostrar transcripción + respuesta      │
        │ • Reproducir audio TTS via MediaPlayer   │
        └─────────────────────────────────────────┘
```

### Flujo 2: Consulta por Imagen (Piel/Medicamentos/Documentos)

```
┌──────────────────────────────────────────────────────────────────┐
│ USUARIO: Selecciona imagen → escribe pregunta → presiona enviar  │
└─────────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
        ┌─────────────────────────────────────────┐
        │ Android ConsultScreen.kt                 │
        │ • ImageCompressor: reducir tamaño        │
        │ • Base64.NO_WRAP encoding                │
        │ • POST /consult/image                    │
        └────────┬────────────────────────────────┘
                 │
                 │ HTTP + JWT
                 ▼
        ┌─────────────────────────────────────────┐
        │ Backend /consult/image endpoint          │
        │ • input_validation.validate_timestamp()  │
        │ • input_validation._validate_base64...   │
        │ • input_validation.decode_and_validate.. │
        └────────┬────────────────────────────────┘
                 │
                 ▼
        ┌─────────────────────────────────────────┐
        │ image_processor.py                       │
        │ • image_processor.process_image()        │
        │ • ocr_service.extract_text()             │
        │   └─ AI_OCR_ENGINE:                      │
        │      • easyocr (default, preciso)        │
        │      • tesseract (fallback, rápido)      │
        │      • paddle (fallback, ligero)         │
        │ • rag_service.retrieve_docs()            │
        │ • llm_service.generate_response()        │
        │ • guardrails_service.assess_urgency()    │
        │ • tts_service.synthesize() → audio       │
        └────────┬────────────────────────────────┘
                 │
                 ▼
        ┌─────────────────────────────────────────┐
        │ storage.py: Almacenar ConsultResult      │
        └────────┬────────────────────────────────┘
                 │
                 │ HTTP response ConsultResult
                 ▼
        ┌─────────────────────────────────────────┐
        │ Android ConsultViewModel.kt              │
        │ • Mostrar OCR + respuesta                │
        │ • Reproducir audio TTS                   │
        └─────────────────────────────────────────┘
```

### Flujo 3: Recuperar Resultado + Reproducir TTS

```
┌────────────────────────────────┐
│ Usuario solicita reproductor   │
│ GET /consult/{consult_id}/tts  │
└───────────┬────────────────────┘
            │
            ▼
┌────────────────────────────────────────┐
│ Backend: Buscar resultado almacenado   │
│ storage[consult_id] → TTS bytes        │
└───────────┬────────────────────────────┘
            │
            │ HTTP response (audio/wav)
            ▼
┌────────────────────────────────────────┐
│ Android MediaPlayer                    │
│ • Reproducir WAV                       │
│ • Limpiar archivo temporal             │
└────────────────────────────────────────┘
```

---

## 3. Servicios AI — Patrones

### Speech-to-Text (STT)
```python
stt_service.transcribe(audio_bytes, language="es")
  ├─ PRIMARY: faster-whisper (si AI_STT_ENABLED=true)
  │    └─ Model size: tiny|base|small|medium|large (configurable)
  │    └─ Device: cpu|cuda|mps (configurable)
  │
  └─ FALLBACK: energy-based (silence vs speech)
      └─ Retorna etiqueta genérica + confianza
```

### Optical Character Recognition (OCR)
```python
ocr_service.extract_text(image_bytes)
  ├─ PRIMARY: Configured Engine (AI_OCR_ENGINE)
  │    ├─ easyocr: Preciso, 30+ idiomas, GPU-capable
  │    ├─ tesseract: Rápido, offline, requiere pytesseract
  │    └─ paddle: Ligero, optimizado para chino/japonés
  │
  └─ FALLBACK CHAIN: Si PRIMARY falla
      ├─ Intenta siguiente engine
      └─ Fallback final: "" (vacío) + confianza 0.10
      
  ⚠️ NOTA: Fallback silencioso — sin logs — puede ocultar problemas
```

### Retrieval-Augmented Generation (RAG)
```python
rag_service.retrieve_docs(query, top_k=3)
  ├─ EMBEDDING: fastembed (BAAI/bge-small-en-v1.5)
  │    └─ Convierte query → vector 384-dim
  │
  ├─ SEARCH: FAISS (In-memory semantic search)
  │    └─ Busca 3 documentos más similares
  │
  └─ FALLBACK: Búsqueda léxica (keyword matching)
      └─ Si FAISS no disponible
```

### Large Language Model (LLM)
```python
llm_service.generate_response(context, query, language="es")
  ├─ PRIMARY: proveedor LLM configurable (httpx.Client global)
  │    └─ Provider: ollama | openai_compatible
  │    └─ Model: configurable (llama3.1:8b-instruct default)
  │    └─ Timeout: 20s (configurable)
  │
  └─ FALLBACK: Respuesta estructurada determinista
      └─ Si el proveedor LLM no disponible
```

### Text-to-Speech (TTS)
```python
tts_service.synthesize(text, voice="af_sarah", language="es")
  ├─ PRIMARY: Kokoro-FastAPI (vía urllib)
  │    └─ Voice: af_sarah|bm_george|af_bella|... (configurable)
  │    └─ Timeout: 30s (configurable)
  │
  └─ FALLBACK: Retorna bytes vacíos
      └─ Si Kokoro no disponible (sin error visible al cliente)
```

### Guardrails (Evaluación de Urgencia)
```python
guardrails_service.assess_urgency(response_text)
  ├─ KEYWORDS: Busca palabras clave en respuesta
  │    ├─ EMERGENCY: "emergencia", "emergencia médica", "llamar 911"
  │    ├─ HIGH: "urgent", "hospitalización", "médico ahora"
  │    └─ LOW: todo lo demás
  │
  └─ ⚠️ NO ML-BASED: Basado en patrones simples
```

---

## 4. Configuración Centralizada (app/config.py)

**NUEVO en esta release**: Todas las variables de entorno validadas en startup:

```python
from backend.app.config import get_config

cfg = get_config()
# Acceso tipado:
cfg.stt.enabled        # bool
cfg.ocr.engine         # "easyocr"|"tesseract"|"paddle"
cfg.llm.provider       # "ollama"|"openai_compatible"
cfg.llm.base_url       # str
cfg.storage.persist    # bool
cfg.jwt.secret         # str (validado >= 32 chars)
```

**Validaciones**:
- ✅ Enums (device, engine, log_level): rechaza valores inválidos
- ✅ Bounds (rate_limit_per_minute, timeout): min/max enforced
- ✅ Secrets (JWT_SECRET): requiere >0 chars, rechaza placeholder "CHANGE_ME_*"
- ✅ Fallbacks: valores por defecto sensatos para desarrollo

---

## 5. Almacenamiento (storage.py)

### En-Memoria (DEFAULT)
```python
storage = {}  # {consult_id: ConsultResult}
# Rápido, no persiste entre restarts
```

### Persistencia en Disco (STORAGE_PERSIST=true)
```python
# Docker: Volumen mounted en /tmp/healthcare_storage
# Desarrollo: Archivos JSON por consult_id
# Thread-safe: Lock de lectura/escritura
```

---

## 6. Autenticación (JWT)

### Token Flow
```
┌──────────────┐
│  Android UI  │
│  POST /auth/token
│  {subject: "usuario123"}
└──────┬───────┘
       │
       ▼
┌──────────────────────────┐
│ Backend /auth/token      │
│ Genera JWT + expira 900s │
│ Retorna access_token     │
└──────┬───────────────────┘
       │
       ▼
┌──────────────────────────┐
│ Android TokenManager.kt  │
│ Almacena en              │
│ SecurePreferences        │
└──────┬───────────────────┘
       │
       ▼
┌──────────────────────────┐
│ Android ConsultRepository│
│ Incluye JWT en header    │
│ "Authorization: Bearer.."│
└──────┬───────────────────┘
       │
       ▼
┌──────────────────────────┐
│ Backend middleware JWT   │
│ Valida firma + exp       │
│ Si inválido: 401         │
│ Si expirado: retry con   │
│   JWT_PREVIOUS_SECRET    │
└──────────────────────────┘
```

---

## 7. Rate Limiting

```python
slowapi middleware: max 60 req/min por IP
# /health exento para probes y validacion E2E
# Configurable: RATE_LIMIT_PER_MINUTE
# /auth/token: 20 req/min
# Exceso: 429 Too Many Requests
```

---

## 8. Observabilidad

### Logging (JSON)
```python
# backend/logging/json_logger.py
# Estructurado: {timestamp, level, message, fields...}
# Stdout → Docker logs
```

### Métricas (OpenTelemetry)
```
GET /metrics
Prometheus-compatible:
  - consult_audio_duration_seconds (histogram)
  - stt_latency_seconds (gauge)
  - ocr_latency_seconds (gauge)
  - llm_latency_seconds (gauge)
  - http_requests_total (counter)
```

### Trazas Distribuidas
```python
# OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
# Traza todo: API → STT → RAG → LLM → TTS
# Docker: otel-collector-config.yaml
```

---

## 9. Stack Técnico

| Componente | Tecnología | Versión |
|---|---|---|
| Backend | Python + FastAPI | 3.12 + 0.115 |
| Web Server | Uvicorn | 0.30.6 |
| STT | faster-whisper | 1.1.0 |
| OCR | EasyOCR / Tesseract / PaddleOCR | 1.7.1 / 3.x / 2.8.1 |
| Embeddings | fastembed | 0.4.2 |
| Vector DB | FAISS | via fastembed |
| LLM | Ollama | via httpx |
| TTS | Kokoro-FastAPI | vía urllib |
| JWT | python-jose | 3.3.0 |
| Rate Limit | slowapi | 0.1.9 |
| Android | Kotlin + Jetpack Compose | 1.9.24 + BOM 2024.01.00 |
| HTTP (Android) | Retrofit 2 + OkHttp | 2.12.0 + 4.12.0 |
| Storage (Android) | EncryptedSharedPreferences | 1.1.0-alpha06 |
| ESP32 | C++ + PlatformIO | Arduino framework |

---

## 10. Configuración por Entorno

### Development
```env
APP_ENV=development
LOG_LEVEL=DEBUG
AI_STT_ENABLED=false      # Simular fallback
AI_OCR_ENGINE=easyocr
AI_LLM_ENABLED=false      # Simular fallback
STORAGE_PERSIST=false
JWT_SECRET=dev_secret_for_testing_only_32chars!
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8000
```

### Production
```env
APP_ENV=production
LOG_LEVEL=INFO
AI_STT_ENABLED=true
AI_OCR_ENGINE=easyocr
AI_LLM_ENABLED=true
STORAGE_PERSIST=true
JWT_SECRET=${VAULT_SECRET}  # Ej: env-secret
CORS_ALLOWED_ORIGINS=https://app.healthcare.example.com
```

---

## 11. Despliegue

### Docker Compose (Production)
```yaml
services:
  backend:
    build: ./backend
    ports: ["8000:8000"]
    volumes: ["/data/healthcare_storage:/tmp/healthcare_storage"]
    environment: [$PROD_ENV_FILE]
    
  ollama:
    image: ollama/ollama:latest
    volumes: ["/data/ollama:/root/.ollama"]
    
  tts:
    image: kokoro-fastapi:latest
    ports: ["8880:8880"]
    
  otel-collector:
    image: otel/opentelemetry-collector:latest
    volumes: ["./otel-collector-config.yaml:/etc/otel-collector-config.yaml"]
    
  nginx:
    image: nginx:latest
    ports: ["80:80", "443:443"]
    volumes: ["./nginx.conf:/etc/nginx/nginx.conf"]
```

### GitHub Actions CI/CD
```yaml
# .github/workflows/production.yml
- Python tests
- Android build + test
- PlatformIO firmware tests
- Docker build
- SSH deploy + env setup
```

---

## 12. Notas Importantes

### Seguridad
- ✅ JWT firmado + expiración 900s
- ✅ CORS whitelist por origen
- ✅ Rate limiting 60 req/min
- ✅ Base64 NO_WRAP validation (previene encoding confusion)
- ✅ Timestamp validation (no aceptar futuro)
- ⚠️ TLS/HTTPS en producción obligatorio

### Confiabilidad
- ✅ Fallback chains para todos los servicios AI
- ⚠️ OCR fallback chain sin logs explícitos (puede ocultar problemas)
- ⚠️ LLM httpx.Client global + atexit cleanup (problemas en tests)
- ⚠️ RAG threading.Lock con dict mutable (double-checked locking risky)

### Performance
- ✅ @lru_cache para modelos STT (reutiliza instancia)
- ✅ FAISS in-memory (búsqueda O(log n))
- ⚠️ EasyOCR + LLM pueden ser lentos (30-60s), considerar async
- ⚠️ TTS timeout 30s en playback puede bloquear UI (considera worker thread)

---

**Última actualización**: Mayo 2026 | Versión: 1.0
