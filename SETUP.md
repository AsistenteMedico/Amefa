# Installation Guide - Healthcare Device Platform

Complete step-by-step instructions for getting started with the project.

**Table of Contents**
1. [Quick Start (5 Minutes)](#quick-start-5-minutes)
2. [Setup Guides by Language](#setup-guides-by-language)
3. [Prerequisites](#prerequisites)
4. [Configuration (Environment Variables)](#configuration-environment-variables)
5. [Step 1: Clone the Repository](#step-1-clone-the-repository)
6. [Step 2: One-Time Setup](#step-2-one-time-setup)
7. [Step 3: Start Backend](#step-3-start-backend)
8. [OCR Engine Selection](#ocr-engine-selection)
9. [Building Android App (Optional)](#building-android-app-optional)
10. [Troubleshooting](#troubleshooting)

---

## Quick Start (5 Minutes)

If you just want to run the backend quickly:

```bash
# 1) Clone
git clone https://github.com/joseangelalvarez/Amefa.git
cd Amefa

# 2) One-time setup
# Windows
setup.bat

# Linux/macOS
bash setup.sh

# 3) Start
# Windows
start.bat

# Linux/macOS
bash start.sh
```

Verify:

```bash
curl http://localhost:8000/health
```

Expected:

```json
{"status":"ok"}
```

---

## Multi-Language User Guides

For non-technical users, use the beginner user guides available in multiple languages:

- [GUIA_USUARIO_ES.md](GUIA_USUARIO_ES.md) — Spanish
- [GUIA_USUARIO_EN.md](GUIA_USUARIO_EN.md) — English
- [GUIA_USUARIO_FR.md](GUIA_USUARIO_FR.md) — French
- [GUIA_USUARIO_DE.md](GUIA_USUARIO_DE.md) — German
- [GUIA_USUARIO_IT.md](GUIA_USUARIO_IT.md) — Italian
- [GUIA_USUARIO_PT.md](GUIA_USUARIO_PT.md) — Portuguese
- [GUIA_USUARIO_ZH-CN.md](GUIA_USUARIO_ZH-CN.md) — Chinese (Simplified)
- [GUIA_USUARIO_HI.md](GUIA_USUARIO_HI.md) — Hindi
- [GUIA_USUARIO_AR.md](GUIA_USUARIO_AR.md) — Arabic

These guides include everything needed to get AMEFA running: backend installation, ESP32 firmware, Android app, and daily usage.

---

## Prerequisites

Before you begin, make sure you have:

### Required Tools

- **Git**: Download from https://git-scm.com/download/
  - For Windows: Install "Git for Windows" (includes Git Bash)
  
- **Docker Desktop**: Download from https://www.docker.com/products/docker-desktop/
  - Includes Docker and Docker Compose
  - Windows: Requires WSL 2 backend
  - macOS: Apple Silicon (M1/M2) and Intel supported
  
- **Python 3.9+**: Download from https://www.python.org/downloads/
  - Windows: Check "Add Python to PATH" during installation
  - macOS: `brew install python3`
  - Linux: `sudo apt-get install python3 python3-venv`

- **Java 17** (Optional, for Android development)
  - Download from https://adoptium.net/

### Verify Installation

```bash
# Check Python
python --version          # or python3 --version

# Check Docker
docker --version
docker compose version

# Check Git
git --version
```

---

## Configuration (Environment Variables)

All configuration is now **centralized and validated** at startup via `backend/app/config.py`.

### Quick Start
```bash
# Copy example configuration (one-time)
cp .env.example .env

# Edit for your environment
# Windows: Open in Notepad
notepad .env

# Linux/macOS: Use editor
nano .env
```

### Complete Variable Reference

#### Core Application

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_ENV` | `production` | Environment: `development`, `staging`, or `production` |
| `LOG_LEVEL` | `INFO` | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |

#### Security (JWT Authentication)

| Variable | Default | Required | Description |
|----------|---------|----------|-------------|
| `JWT_SECRET` | ❌ | **YES** | Secret key for JWT signing (>32 chars recommended) |
| `JWT_PREVIOUS_SECRET` | ❌ | **YES** | Previous secret for token rotation (different from JWT_SECRET) |
| `JWT_EXPIRES_SECONDS` | `900` | no | Token expiration time (15 minutes) |

**⚠️ IMPORTANT**: Before running production, set unique secrets:
```bash
# Generate random secrets
# Windows PowerShell
[Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes([guid]::NewGuid()))

# Linux/macOS
openssl rand -base64 32
```

#### CORS (Cross-Origin Requests)

| Variable | Default | Description |
|----------|---------|-------------|
| `CORS_ALLOWED_ORIGINS` | `https://localhost` | Comma-separated list of allowed origins (Android app URL) |

Example for multiple origins:
```env
CORS_ALLOWED_ORIGINS=https://localhost,https://192.168.1.100,https://app.healthcare.com
```

#### Rate Limiting

| Variable | Default | Description |
|----------|---------|-------------|
| `RATE_LIMIT_PER_MINUTE` | `60` | Max requests per IP per minute |

#### Speech-to-Text (STT) — Whisper

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_STT_ENABLED` | `false` | Enable/disable STT (requires faster-whisper model download) |
| `AI_STT_MODEL_SIZE` | `small` | Model size: `tiny`, `base`, `small` ⭐, `medium`, `large` |
| `AI_STT_DEVICE` | `cpu` | Device: `cpu`, `cuda` (NVIDIA GPU), `mps` (Apple Silicon) |
| `AI_STT_COMPUTE_TYPE` | `int8` | Quantization: `int8`, `int8_float32`, `int8_bfloat16`, `float32` |
| `AI_STT_LANGUAGE` | `es` | Language code (ISO 639-1) |
| `AI_STT_BEAM_SIZE` | `3` | Beam search width (1-20; higher = more accurate but slower) |
| `AI_STT_ENERGY_MAX_SAMPLES` | `48000` | Max sampled PCM16 points used by non-AI energy fallback (caps CPU on long audio) |

**Recommendations:**
- `AI_STT_DEVICE=cpu` for development
- `AI_STT_DEVICE=cuda` for NVIDIA GPU (10x faster)
- `AI_STT_MODEL_SIZE=tiny` for low-resource (ESP32, mobile)
- `AI_STT_MODEL_SIZE=small` for balanced accuracy/speed

#### Optical Character Recognition (OCR)

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_OCR_ENABLED` | `false` | Enable/disable OCR |
| **`AI_OCR_ENGINE`** | **`tesseract`** | Primary OCR engine: see [OCR Engine Selection](#ocr-engine-selection). Default is tesseract because it is the only engine bundled in the standard image; `easyocr` and `paddle` require installing `backend/requirements-optional.txt`. |
| `AI_OCR_LANGUAGE` | `es` | Language code (unused if using easyocr, see AI_OCR_EASYOCR_LANGS) |
| `AI_OCR_EASYOCR_LANGS` | `es,en` | Languages for EasyOCR (comma-separated) |
| `AI_OCR_TESSERACT_LANG` | `spa+eng` | Language pack for Tesseract (e.g., `eng`, `spa+eng`) |
| `AI_OCR_EASYOCR_GPU` | `false` | Enable GPU acceleration for EasyOCR |
| `AI_OCR_FALLBACK_MODE` | `on_low_confidence` | Fallback policy: `always`, `on_error`, `on_low_confidence`, `never` |
| `AI_OCR_MIN_CONFIDENCE_FOR_ACCEPT` | `0.45` | For `on_low_confidence`: accept EasyOCR result when confidence >= threshold |
| `AI_OCR_MAX_ENGINES_PER_REQUEST` | `2` | OCR budget (1-3 engines including primary engine) |

#### Retrieval-Augmented Generation (RAG)

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_RAG_ENABLED` | `true` | Enable/disable RAG semantic search |
| `AI_EMBEDDING_MODEL` | `BAAI/bge-small-en-v1.5` | HuggingFace embedding model |
| `AI_RAG_TOP_K` | `3` | Number of documents to retrieve (1-10) |

#### Large Language Model (LLM)

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_LLM_ENABLED` | `false` | Enable/disable LLM provider integration |
| `AI_LLM_PROVIDER` | `ollama` | Provider type: `ollama`, `openai_compatible` or `gemini` |
| `AI_LLM_BASE_URL` | `http://ollama:11434` | Provider base URL. For Gemini use `https://generativelanguage.googleapis.com/v1beta` |
| `AI_LLM_OLLAMA_URL` | `http://ollama:11434` | Legacy alias kept for Ollama deployments |
| `AI_LLM_API_KEY` | empty | Optional bearer token for providers that require authentication |
| `AI_LLM_MODEL` | `llama3.1:8b-instruct` | Model name exposed by the configured provider |
| `AI_LLM_TIMEOUT_SECONDS` | `20` | Timeout for LLM response (5-120 seconds) |
| `AI_LLM_RETRY_ATTEMPTS` | `3` | Retries on transient errors (408, 429, 5xx). Range: 1-5 |
| `AI_LLM_RETRY_BACKOFF_SECONDS` | `0.15` | Base exponential backoff between retries |
| `AI_LLM_RETRY_MAX_TOTAL_BACKOFF_SECONDS` | `0.60` | Upper bound for cumulative retry sleep per LLM request |
| `AI_LLM_CIRCUIT_BREAKER_ENABLED` | `true` | Enable fast-fail circuit breaker for degraded LLM service |
| `AI_LLM_CIRCUIT_BREAKER_FAILURE_THRESHOLD` | `5` | Consecutive failed requests required to open breaker |
| `AI_LLM_CIRCUIT_BREAKER_COOLDOWN_SECONDS` | `20` | Cooldown while breaker stays open before allowing retries |
| `AI_CIRCUIT_BREAKER_STATE_CACHE_SECONDS` | `0.25` | Local cache TTL (seconds) for shared breaker state file reads |

Note: The table above reflects service defaults in code paths. The repository baseline profile in `.env.example` is `STAGING` and may intentionally use stricter values (for example, fewer retries and different breaker threshold/cooldown).

**Setup Gemini** (recommended if using LLM):
```bash
AI_LLM_PROVIDER=gemini
AI_LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta
AI_LLM_API_KEY=<tu_clave_gemini>
AI_LLM_MODEL=gemini-2.0-flash
```

**Setup Ollama** (legacy fallback):
```bash
# macOS
brew install ollama

# Linux: Download from https://ollama.ai/download
# Windows: Download from https://ollama.ai/download

# Start Ollama service
ollama serve

# In another terminal, pull model
ollama pull llama3.1:8b-instruct
```

#### Text-to-Speech (TTS) — Kokoro

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_TTS_ENABLED` | `false` | Enable/disable TTS |
| `AI_TTS_URL` | `http://tts:8880` | Kokoro-FastAPI URL |
| `AI_TTS_VOICE` | `af_sarah` | Voice: `af_sarah` 🇿🇦, `bm_george` 🇬🇧, `af_bella` 🇿🇦, etc. |
| `AI_TTS_TIMEOUT_SECONDS` | `30` | Timeout for TTS (5-120 seconds) |
| `AI_TTS_RETRY_ATTEMPTS` | `3` | Retries on transient errors (408, 429, 5xx). Range: 1-5 |
| `AI_TTS_RETRY_BACKOFF_SECONDS` | `0.12` | Base exponential backoff between retries |
| `AI_TTS_RETRY_MAX_TOTAL_BACKOFF_SECONDS` | `0.50` | Upper bound for cumulative retry sleep per TTS request |
| `AI_TTS_CIRCUIT_BREAKER_ENABLED` | `true` | Enable fast-fail circuit breaker for degraded TTS service |
| `AI_TTS_CIRCUIT_BREAKER_FAILURE_THRESHOLD` | `5` | Consecutive failed requests required to open breaker |
| `AI_TTS_CIRCUIT_BREAKER_COOLDOWN_SECONDS` | `20` | Cooldown while breaker stays open before allowing retries |

#### Input Limits & OCR Preprocess

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_INPUT_MAX_AUDIO_SECONDS` | `20` | Max accepted PCM audio duration (seconds) for `/audio` endpoint |
| `AI_INPUT_MAX_AUDIO_BYTES` | `640000` | Max accepted decoded audio bytes for `/consult/audio` endpoint |
| `AI_INPUT_MAX_IMAGE_BYTES` | `5242880` | Max accepted decoded image size in bytes |
| `AI_INPUT_MAX_IMAGE_SIDE_PX` | `1600` | Max allowed width or height (pixels) before validation rejects input |
| `AI_INPUT_MAX_IMAGE_PIXELS` | `2000000` | Max allowed total pixels (`width * height`) |
| `AI_OCR_PREPROCESS_GRAYSCALE` | `false` | Convert image to grayscale during OCR preprocess (`true`/`false`) |
| `AI_OCR_PREPROCESS_AUTOCONTRAST` | `false` | Apply autocontrast during OCR preprocess (`true`/`false`) |
| `AI_OCR_PREPROCESS_THRESHOLD_ENABLED` | `false` | Apply binary thresholding during OCR preprocess (`true`/`false`) |
| `AI_OCR_PREPROCESS_THRESHOLD_VALUE` | `160` | Threshold value (0-255) used when thresholding is enabled |

#### Consult Time Budget

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_CONSULT_TOTAL_BUDGET_SECONDS` | `20` | End-to-end time budget for `/consult/*` processing |
| `AI_CONSULT_STAGE_STT_BUDGET_SECONDS` | `6` | Minimum remaining budget required before running STT stage |
| `AI_CONSULT_STAGE_OCR_BUDGET_SECONDS` | `5` | Minimum remaining budget required before running OCR stage |
| `AI_CONSULT_STAGE_RAG_BUDGET_SECONDS` | `2` | Minimum remaining budget required before running RAG stage |
| `AI_CONSULT_STAGE_LLM_BUDGET_SECONDS` | `7` | Minimum remaining budget required before running LLM stage |

If remaining budget is below a stage threshold, that stage is skipped and the service returns a degraded-but-valid clinical response.

Prometheus metrics exposed for this behavior:
- `ai_stage_duration_seconds{stage,modality}`
- `ai_consult_degraded_total{modality,stage,reason}`
- `ai_input_size{modality,metric}`
- `ai_ocr_fallback_total{from_engine,to_engine,outcome}`
- `ai_consult_budget_remaining_seconds{modality,stage}`
- `ai_circuit_breaker_events_total{service,event}`

These limits are designed to cap per-request CPU/memory cost and protect throughput under load.

Recommended tuning checks:
- Compare p50/p95/p99 on `ai_stage_duration_seconds` by modality and stage.
- Track degradation ratio using `ai_consult_degraded_total` per stage.
- Validate whether stage budgets are too aggressive with `ai_consult_budget_remaining_seconds` distributions.
- Monitor breaker pressure with `ai_circuit_breaker_events_total{event="open"|"fast_fail"}`.

Detailed PromQL queries and tuning workflow:
- See `docs/observability/promql_tuning_playbook.md`
- Prebuilt Grafana dashboard JSON: `docs/observability/grafana_consult_tuning_dashboard.json`
- Prometheus alert rules starter file: `docs/observability/prometheus_alert_rules.yml`
- Prometheus alert rules (staging): `docs/observability/prometheus_alert_rules.staging.yml`
- Prometheus alert rules (production): `docs/observability/prometheus_alert_rules.production.yml`
- Observability stack compose (Prometheus + Alertmanager + Grafana): `docker-compose.observability.yml`
- Observability launcher (Linux/macOS): `start_observability.sh`
- Observability launcher (Windows): `start_observability.ps1`
- Observability launcher (Windows double-click): `start_observability.bat`
- Observability one-click start+check: `start_observability.* upcheck [production|staging]`
- Observability launcher default (no args): `upcheck production`
- Observability health check (Linux/macOS): `check_observability.sh`
- Observability health check (Windows): `check_observability.ps1`
- Observability health check (Windows double-click): `check_observability.bat`

#### Storage Persistence

| Variable | Default | Description |
|----------|---------|-------------|
| `STORAGE_PERSIST` | `false` | Persist consultation results to disk |
| `STORAGE_DIR` | `/tmp/healthcare_storage` | Directory for persistent storage |

**For Production**:
```env
STORAGE_PERSIST=true
STORAGE_DIR=/srv/storage
```

Docker will mount a volume to this path.

#### Model Preloading

| Variable | Default | Description |
|----------|---------|-------------|
| `AI_PRELOAD_MODELS` | `false` | Preload AI models at startup (faster requests, slower boot) |
| `AI_PRELOAD_HTTP_CLIENTS` | `false` | Preload lightweight HTTP clients (LLM/TTS), low startup cost |
| `AI_PRELOAD_STT` | `false` | Preload Whisper model at startup (high startup cost) |
| `AI_PRELOAD_OCR` | `false` | Preload OCR engine at startup (medium/high startup cost) |
| `AI_PRELOAD_RAG` | `false` | Preload RAG embedding/index runtime at startup |

`AI_PRELOAD_MODELS` remains supported as a legacy master switch.
If granular flags are unset, they inherit the legacy value.
If granular flags are explicitly set, they override the legacy switch.

---

## Example .env Configurations

### Development (Minimal, Fallback Mode)
```env
APP_ENV=development
LOG_LEVEL=DEBUG
JWT_SECRET=dev_secret_for_testing_only_32_chars!!!
JWT_PREVIOUS_SECRET=dev_prev_secret_for_testing_only__!!
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://192.168.1.100:5555

# All AI disabled (use fallbacks)
AI_STT_ENABLED=false
AI_OCR_ENABLED=false
AI_RAG_ENABLED=true
AI_LLM_ENABLED=false
AI_TTS_ENABLED=false

# Storage: in-memory
STORAGE_PERSIST=false
```

### Development (Full Features)
```env
APP_ENV=development
LOG_LEVEL=DEBUG
JWT_SECRET=dev_secret_for_testing_only_32_chars!!!
JWT_PREVIOUS_SECRET=dev_prev_secret_for_testing_only__!!

# All AI enabled
AI_STT_ENABLED=true
AI_STT_MODEL_SIZE=tiny
AI_STT_DEVICE=cpu
AI_OCR_ENABLED=true
AI_OCR_ENGINE=easyocr
AI_RAG_ENABLED=true
AI_LLM_ENABLED=true
AI_LLM_PROVIDER=ollama
AI_LLM_BASE_URL=http://localhost:11434
AI_TTS_ENABLED=true
AI_TTS_URL=http://localhost:8880

# Storage: persistent
STORAGE_PERSIST=true
STORAGE_DIR=./storage
```

### Production
```env
APP_ENV=production
LOG_LEVEL=INFO
JWT_SECRET=${VAULT_SECRET_1}  # From CI/CD secret
JWT_PREVIOUS_SECRET=${VAULT_SECRET_2}
CORS_ALLOWED_ORIGINS=https://app.healthcare.com

AI_STT_ENABLED=true
AI_STT_MODEL_SIZE=small
AI_STT_DEVICE=cuda
AI_OCR_ENABLED=true
AI_OCR_ENGINE=easyocr
AI_OCR_EASYOCR_GPU=true
AI_RAG_ENABLED=true
AI_LLM_ENABLED=true
AI_LLM_PROVIDER=ollama
AI_LLM_BASE_URL=http://ollama:11434
AI_TTS_ENABLED=true
AI_TTS_URL=http://tts:8880

STORAGE_PERSIST=true
STORAGE_DIR=/srv/storage
AI_PRELOAD_MODELS=true
RATE_LIMIT_PER_MINUTE=100
```

### OpenAI-Compatible Example
```env
APP_ENV=production
LOG_LEVEL=INFO
JWT_SECRET=${VAULT_SECRET_1}
JWT_PREVIOUS_SECRET=${VAULT_SECRET_2}

AI_LLM_ENABLED=true
AI_LLM_PROVIDER=openai_compatible
AI_LLM_BASE_URL=https://provider.example.com/v1
AI_LLM_API_KEY=${LLM_PROVIDER_TOKEN}
AI_LLM_MODEL=gpt-4o-mini
```

### Validation at Startup

The backend validates `.env` on startup. Common errors:

```
ValueError: JWT_SECRET is not set or uses default placeholder
→ Set JWT_SECRET to a random string (>32 chars)

ValueError: Invalid value 'wrong_engine'. Allowed: ['easyocr', 'tesseract', 'paddle']
→ Fix AI_OCR_ENGINE value (must be exact)

ValueError: Value 200 out of range [5, 120]
→ Set AI_LLM_TIMEOUT_SECONDS between 5-120
```

---

## Step 1: Clone the Repository

```bash
# Clone the repository
git clone https://github.com/joseangelalvarez/Amefa.git
cd Amefa
```

---

## Step 2: One-Time Setup

Run this once to prepare your environment.

### Windows:
```text
setup.bat
```

### Linux/macOS:
```bash
bash setup.sh
```

This setup automatically:
- ✓ Creates `.env` from `.env.example` (if needed)
- ✓ Creates Python virtual environment `.venv` (if needed)
- ✓ Upgrades pip and installs dependencies

---

## Step 3: Start Backend

### Windows:
```text
start.bat
```

### Linux/macOS:
```bash
bash start.sh
```

The start script will:
- ✓ Validate setup files
- ✓ Start the backend with Docker

You should see output like:
```
Step 1/3: .env already exists
Step 2/3: .venv already exists
Step 3/3: Starting backend with command: up
[run_backend] Starting stack...
[run_backend] Backend healthy after 25s
[run_backend] Stack running. Access: https://localhost
```

---

## OCR Engine Selection

Backend includes **3 OCR engines** with runtime selection via `AI_OCR_ENGINE`.

### Engine Comparison

| Engine | Accuracy | Speed | Resource | GPU | Languages |
|--------|----------|-------|----------|-----|-----------|
| **EasyOCR** ⭐ | ⭐⭐⭐⭐⭐ | 🔴 30-60s | 🔴 500MB+ | ✅ | 80+ |
| **Tesseract** | ⭐⭐⭐ | ✅ 1-5s | ✅ 50MB | ❌ | 100+ |
| **PaddleOCR** | ⭐⭐⭐⭐ | ✅ 2-10s | ✅ 100MB | ✅ | CN/JP/EN |

### Recommended Choices

**For medical images (skin, documents):**
```env
AI_OCR_ENGINE=easyocr          # Most accurate
AI_OCR_EASYOCR_LANGS=es,en,zh  # Spanish, English, Chinese
AI_OCR_EASYOCR_GPU=true        # Use GPU if available (10x faster)
```

**For low-resource environments (ESP32, embedded):**
```env
AI_OCR_ENGINE=tesseract        # Lightweight
AI_OCR_TESSERACT_LANG=spa+eng  # Spanish + English
```

**For Chinese/Japanese documents:**
```env
AI_OCR_ENGINE=paddle           # Optimized for East Asian languages
```

### Installation Notes

#### Tesseract (Default)
```bash
# System package is installed automatically:
#   - Docker image: apt-get install tesseract-ocr tesseract-ocr-spa
#   - Linux host:   sudo apt-get install tesseract-ocr tesseract-ocr-spa
#   - macOS host:   brew install tesseract tesseract-lang
#   - Windows host: choco install tesseract  (or installer from UB-Mannheim)
#
# Python binding pytesseract ships in backend/requirements.txt.
# Verify: tesseract --version
#
# Language packs: spa (Spanish), eng (English), fra (French), ...
# Combine with +: AI_OCR_TESSERACT_LANG=spa+eng
```

#### EasyOCR (Optional, ~500MB)
```bash
# NOT installed by default. To enable:
#   pip install -r backend/requirements-optional.txt
# Then set AI_OCR_ENGINE=easyocr in your .env or compose file.
#
# First run downloads models (~200MB per language) into AI_MODEL_CACHE_DIR.
# Languages: es, en, ch_sim, ch_tra, ko, ja, ...
# Full list: https://github.com/JaidedAI/EasyOCR#supported-languages
```

#### Tesseract
```bash
# Windows: Auto-installed if tesseract-ocr system package available
# Linux: sudo apt-get install tesseract-ocr tesseract-ocr-spa
# macOS: brew install tesseract

# Verify installation
tesseract --version

# Language packs: spa (Spanish), eng (English), fra (French), ...
# Format: AI_OCR_TESSERACT_LANG=spa+eng (combined with +)
```

#### PaddleOCR (Optional, ~500MB)
```bash
# NOT installed by default. To enable:
#   pip install -r backend/requirements-optional.txt
# Then set AI_OCR_ENGINE=paddle in your .env or compose file.
#
# First run downloads models (~50MB).
# Optimized for: Chinese Simplified, Chinese Traditional, Japanese, English

# Supports AI_OCR_EASYOCR_GPU=true for acceleration
```

### Fallback Chain

If primary engine fails, backend automatically tries next engine:
```
AI_OCR_ENGINE=easyocr
  ↓ (if fails)
tesseract
  ↓ (if fails)
paddle
  ↓ (if all fail)
Return empty text + confidence 0.10
```

⚠️ **Note**: Fallback is silent (no error log visible to client). Monitor backend logs to debug:
```bash
docker compose logs -f backend | grep ocr
```

---

## Accessing the Backend

The backend is now running at:
- **Frontend UI**: `https://localhost`
- **Direct API**: `http://localhost:8000`
- **Health check**: `curl http://localhost:8000/health`

---

## Viewing Logs

To see what the backend is doing:

### Real-time Logs
```bash
# Windows
start.bat logs

# Linux/macOS
bash start.sh logs
```

### Last 50 Lines
```bash
# Windows
docker compose -f docker-compose.prod.yml logs backend --tail 50

# Linux/macOS
docker compose -f docker-compose.prod.yml logs backend --tail 50
```

---

## Other Commands

### Stop Backend
```powershell
# Windows
start.bat down

# Linux/macOS
bash start.sh down
```

### Restart Backend
```powershell
# Windows
start.bat restart

# Linux/macOS
bash start.sh restart
```

---

## Building Android App (Optional)

### Prerequisites for Android Development
- Android SDK (downloaded automatically by build script)
- Java 17 (from https://adoptium.net/)

### Build Android Bundle (web/PWA)
```bash
# Windows
instalar_android.bat

# Windows (terminal)
scripts\build_android_app.bat

# Linux/macOS
bash scripts/build_android_app.sh
```

Para usuarios no tecnicos en Windows, `instalar_android.bat` (en la raiz del repo) es el flujo recomendado de doble clic.
Ese instalador:
- ejecuta `scripts\build_android_app.bat`
- valida que el bundle web/PWA se haya generado
- copia el resultado a `releases/android/android_app-dist`
- crea una copia extra con marca de tiempo en la misma carpeta

En Windows, `scripts\build_android_app.bat` prepara dependencias y ejecuta validacion/build de `android_app` para usuarios no tecnicos.

Si solo quieres preparar el entorno sin compilar todavia:

```text
scripts\setup_android_tools.bat
```

Ese script deja Node.js y herramientas Android listas para que luego ejecutes `scripts\build_android_app.bat`.

Los artefactos principales se generan en:
```
releases/android/android_app-dist/
releases/android/AMEFA-android_app-dist.zip
```

Si necesitas APK nativo para instalacion en dispositivo, usa:

```bash
# Windows
powershell -ExecutionPolicy Bypass -File scripts/build_android_native.ps1

# Linux/macOS
bash scripts/build_android_native.sh
```

Salida esperada del APK nativo:
```text
releases/android/AMEFA-android_app-debug.apk
```

### CI/CD hardening (staging/production)

The deploy workflows now use real secret-managed environment files instead of .env.example.

- Staging secret required: STAGING_ENV_FILE
- Production secret required: PROD_ENV_FILE

Each secret must contain the full .env content (multiline), for example:

```text
APP_ENV=production
JWT_SECRET=...
JWT_PREVIOUS_SECRET=...
AI_STT_ENABLED=true
AI_OCR_ENABLED=true
AI_OCR_ENGINE=easyocr
AI_RAG_ENABLED=true
STORAGE_PERSIST=true
STORAGE_DIR=/srv/storage
```

The Android app is also built and unit-tested in both workflows with:

```text
./gradlew testDebugUnitTest assembleDebug
```

---

Production compose now enforces:

- STORAGE_PERSIST=true
- STORAGE_DIR=/srv/storage
- Docker volume mount to persist records across restarts

This is configured directly in docker-compose.prod.yml and does not rely on temporary /tmp storage.

### Install on Phone

**Option 1: Via USB (Easier)**
1. Connect phone via USB
2. Unlock phone and enable "File Transfer" mode
3. Copy the APK to phone storage
4. Open Files app on phone
5. Tap the APK file
6. Confirm installation

**Option 2: Via ADB (Android Debug Bridge)**
```bash
adb install releases/android/AMEFA-android_app-debug.apk
```

### Configure Backend in App
1. Open AMEFA app on phone
2. Tap Settings (⚙️)
3. Enter backend address:
   - **Host**: IP address of your backend (e.g., `192.168.1.100`)
   - **Port**: `8000` (default)
   - **HTTPS**: Toggle on/off based on your setup
4. Tap "Save Settings"

---

## Troubleshooting

### Error: "PowerShell scripts are disabled"

If you run `start.ps1` directly, Windows may block PowerShell scripts.
Use `setup.bat` and `start.bat` first. They are the recommended path for non-technical users.

If needed, you can still enable PowerShell execution policy manually:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Error: "Python not found"

**Windows:**
- Download Python from https://www.python.org/downloads/
- **Important**: Check "Add Python to PATH" during installation
- Restart your terminal after installing

**Linux/macOS:**
- Use `python3` instead of `python`
- Install: `sudo apt-get install python3` (Ubuntu/Debian) or `brew install python3` (macOS)

### Error: "Docker is not running"

- **Windows/macOS**: Open Docker Desktop from your applications
- **Linux**: Run `sudo systemctl start docker`

### Error: "Port 8000 already in use"

```powershell
# Windows - Find what's using port 8000
netstat -ano | findstr 8000

# Linux/macOS
lsof -i :8000

# Stop the process or change backend port in docker-compose.prod.yml
```

### Error: "Connection refused" when accessing backend

- Wait 30-60 seconds for all services to start
- Check status: `docker compose -f docker-compose.prod.yml ps`
- View logs: `docker compose -f docker-compose.prod.yml logs backend`

### Backend starts but no response

```bash
# Test the API directly
curl http://localhost:8000/health

# If no response, check logs
docker compose -f docker-compose.prod.yml logs backend --tail 20
```

---

## What Each Folder Contains

| Folder | Purpose |
|--------|---------|
| `backend/` | FastAPI backend (Python) |
| `android_app/` | Cliente principal web/PWA (React + Node + empaquetado movil) |
| `esp32_firmware/` | Microcontroller code (C++) |
| `docs/` | API documentation |
| `scripts/` | Helper scripts for building/running |
| `docker-compose.prod.yml` + `nginx.conf` | Production stack and reverse proxy config |

---

## Next Steps

1. ✅ Backend is running locally
2. 🤖 Build and test the Android app
3. 🔧 Configure hardware (ESP32 + sensors)
4. 🚀 Deploy to production with real HTTPS

For production deployment, see `BACKEND_GUIDE.md` for HTTPS and domain configuration.

---

## Getting Help

- Check logs: `docker compose logs -f backend`
- Test API: `curl http://localhost:8000/health`
- Read code: Check `backend/app/main.py` for API routes
- Issue tracker: https://github.com/joseangelalvarez/Amefa/issues
