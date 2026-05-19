# Arquitectura del Sistema — Healthcare Device Platform

## Visión general

El sistema conecta dispositivos médicos de borde (ESP32-CAM) con un backend en la nube que procesa audio e imágenes con modelos de IA.

```
┌─────────────────────────────────────────────────────────────────┐
│                       RED LOCAL / INTERNET                       │
│                                                                   │
│  ┌─────────────────┐    HTTPS/443    ┌───────────────────────┐  │
│  │  ESP32-CAM      │ ──────────────► │  Nginx 1.27 (Alpine)  │  │
│  │  AI Thinker     │                 │  TLS termination       │  │
│  │                 │                 │  JSON access log       │  │
│  │  - OV2640 cam   │                 └──────────┬────────────┘  │
│  │  - I2S mic      │                            │ HTTP/8000     │
│  │  - Servo        │                            ▼               │
│  └─────────────────┘                 ┌───────────────────────┐  │
│                                      │  FastAPI 0.115        │  │
│  ┌─────────────────┐                 │  Python 3.12 (Docker) │  │
│  │  Simulator      │ ──────────────► │                       │  │
│  │  (scripts/)     │    HTTPS/443    │  - JWT (HS256)         │  │
│  └─────────────────┘                 │  - Rate limit 60/min  │  │
│                                      │  - Pydantic v2        │  │
│                                      │  - Prometheus metrics │  │
│                                      │  - OpenTelemetry      │  │
│                                      └──────────┬────────────┘  │
│                                                 │               │
│                               ┌─────────────────┴─────────────┐ │
│                               │      OTEL Collector 0.109      │ │
│                               │  OTLP HTTP :4318 → debug       │ │
│                               └───────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## Componentes

### Edge — ESP32-CAM AI Thinker

| Módulo | Responsabilidad |
|---|---|
| `wifi_manager` | Conecta a WiFi, reconexión automática en `loop()` |
| `api_client` | Obtiene JWT, envía audio e imágenes, maneja 401/429 |
| `audio_capture` | I2S RX → buffer PCM 16-bit en PSRAM |
| `camera_capture` | OV2640 → JPEG en PSRAM |
| `audio_playback` | I2S TX → DAC interno |
| `servo_control` | PWM 50 Hz en GPIO 13 vía ESP32Servo |
| `main.cpp` | Orquestador: WiFi → JWT → Audio → [Speech?] → Image → delay |

**Ciclo de captura (simplificado):**

```
setup()
  │
  ├── WiFi.connect()
  ├── api.checkHealth()
  └── api.authenticate(DEVICE_ID)

loop()
  │
  ├── wifi.maintain()            ← reconecta si se cae
  ├── ensureAuthenticated()      ← refresca token al 80% TTL
  │
  ├── [camera PWDN = HIGH]       ← libera GPIO32 para I2S
  ├── audio.capture(500 ms)
  ├── [camera PWDN = LOW]        ← reactiva cámara
  │
  ├── api.postAudio(...)
  │     └── ai_label == "speech"?
  │           YES → camera.capture() → api.postImage(...)
  │                   └── ai_label == "activity_detected"?
  │                         YES → servo.setAngle(45) → 90
  │
  └── delay(2000 ms)
```

### Backend — FastAPI (Docker)

| Capa | Tecnología | Detalle |
|---|---|---|
| HTTP | FastAPI 0.115 + Uvicorn | Puerto 8000 (interno), expuesto vía Nginx |
| Seguridad | python-jose 3.3.0 | HS256, TTL 900 s, rotación de clave |
| Validación | Pydantic v2 | `extra="forbid"`, `str_strip_whitespace=True` |
| Rate limiting | slowapi 0.1.9 | 60 req/min global, 20 req/min en `/auth/token`, `/health` exento |
| CORS | FastAPI CORSMiddleware | Orígenes desde `CORS_ALLOWED_ORIGINS` env |
| AI | `ai_engine.py` | Stub reemplazable — energía PCM / tamaño JPEG |
| Storage | `storage.py` | In-memory thread-safe; disco opcional con `STORAGE_PERSIST=true` |
| Métricas | prometheus-client 0.21 | `http_requests_total`, `http_request_duration_seconds` |
| Trazas | OpenTelemetry 1.28.2 | OTLP HTTP → otel-collector, desactivable con `OTEL_ENABLED=false` |
| Logs | JSON structured | `{"timestamp","level","logger","message"}` |

### Infraestructura Docker

```
docker-compose.prod.yml
 ├── backend        (python:3.12-slim, non-root appuser UID 10001)
 │     read_only: true, tmpfs: /tmp
 ├── nginx          (nginx:1.27-alpine + openssl para cert auto-firmado)
 │     ports: 80, 443
 ├── otel-collector (otel/opentelemetry-collector-contrib:0.109.0)
 └── certbot        (profile: letsencrypt — opcional para cert real)
```

---

## Flujo de autenticación

```
Device                Backend              JWT Handler
  │                      │                      │
  ├─ POST /auth/token ──►│                      │
  │   {"subject":"..."}  │                      │
  │                      ├─ _current_secret() ─►│
  │                      │◄─ HS256 sign + claims│
  │◄── 200 access_token ─┤                      │
  │                      │                      │
  ├─ POST /audio ────────►│                      │
  │  Authorization: Bearer│                      │
  │                      ├─ decode_token() ─────►│
  │                      │◄─ {sub, role, device_id, exp, jti} │
  │                      ├─ RBAC device check ──►│
  │◄── 200 AudioResult ──┤                      │
```

Los tokens con `role=user` quedan ligados al `device_id` del `subject` emitido por `/auth/token`; por tanto, `/audio`, `/image`, `/consult/audio`, `/consult/image` y la lectura de `/consult/{consult_id}` solo aceptan acceso al propio dispositivo. Los tokens `admin` mantienen acceso transversal para métricas y operaciones de soporte.

---

## CI/CD

| Rama | Pipeline | Acción |
|---|---|---|
| `develop` | `.github/workflows/staging.yml` | pytest → SSH deploy staging |
| `main` | `.github/workflows/production.yml` | pytest → SSH deploy producción |

Los tests requieren `JWT_SECRET=TEST_SECRET` y `OTEL_ENABLED=false` (configurados en conftest.py y en los workflows).

---

## Variables de entorno críticas

| Variable | Descripción | Valor por defecto seguro |
|---|---|---|
| `JWT_SECRET` | Clave de firma activa | **Sin valor predeterminado** (arroja `RuntimeError` si es `CHANGE_ME_SECRET`) |
| `JWT_PREVIOUS_SECRET` | Clave anterior (rotación) | Vacío = deshabilitado |
| `JWT_EXPIRES_SECONDS` | TTL del token | `900` |
| `CORS_ALLOWED_ORIGINS` | Orígenes CORS permitidos | `https://localhost` |
| `RATE_LIMIT_PER_MINUTE` | Límite global por IP | `60/minute` |
| `OTEL_ENABLED` | Activa OpenTelemetry | `true` (poner `false` en tests) |
| `LOG_LEVEL` | Nivel de log | `INFO` |
| `STORAGE_PERSIST` | Persistencia en disco | `false` |
