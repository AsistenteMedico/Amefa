# AMEFA (Family Medical Assistant)

AMEFA is a medical-assistant platform that connects a backend AI server with client devices:
- ESP32 hardware device (microphone/camera/speaker)
- Android mobile app

It supports both deployment topologies:
- Local backend on the same LAN
- Remote backend over VPN/secure internet

## Quick Start - Two Simple Commands! 🚀

### Step 1: One-Time Setup (Install Everything)

**Windows:**
```powershell
setup.bat
```

**Linux/macOS:**
```bash
bash setup.sh
```

This automatically installs:
- ✓ Python 3.9+
- ✓ Docker Desktop
- ✓ Git Bash
- ✓ Java 17 (for Android)
- ✓ Virtual environment (.venv)
- ✓ Configuration file (.env)

### Step 2: Start Backend

**Windows:**
```powershell
start.bat
```

**Linux/macOS:**
```bash
bash start.sh
```

That's it! The backend will be available at:
- **Web UI:** `https://localhost`
- **API:** `http://localhost:8000`
- **Health check:** `curl http://localhost:8000/health`

### Other Commands

View logs:
```powershell
# Windows
start.bat logs
# Linux/macOS
bash start.sh logs
```

Stop backend:
```powershell
# Windows
start.bat down
# Linux/macOS
bash start.sh down
```

Start observability stack:
```powershell
# Windows
start_observability.bat up production

# Windows (PowerShell)
PowerShell -ExecutionPolicy Bypass -File start_observability.ps1 -Command up -Profile production
# Linux/macOS
bash start_observability.sh up production
```

One-click start + health-check:
```powershell
# Windows
start_observability.bat upcheck production

# Linux/macOS
bash start_observability.sh upcheck production
```

Default behavior without arguments:
- `start_observability.bat` runs `upcheck production`
- `start_observability.ps1` runs `upcheck production`
- `start_observability.sh` runs `upcheck production`

Check observability health:
```powershell
# Windows (double click compatible)
check_observability.bat

# Windows (PowerShell)
PowerShell -ExecutionPolicy Bypass -File check_observability.ps1

# Linux/macOS
bash check_observability.sh
```

## Key Features

- Voice and image consultations
- AI processing on backend (STT, OCR, RAG, LLM, TTS)
- Audio response back to device
- Works with local or remote backend architecture

## System Requirements

- **Minimum:** 4GB RAM, 20GB free disk space
- **Recommended:** 8GB RAM, 50GB free disk space
- **Supported OS:** Windows 10+, macOS 10.15+, Linux (Ubuntu 20.04+)

## Internet Requirements

- Initial setup (first time): internet required (Docker images, dependencies, model downloads)
- Daily use with local backend: no external internet required
- Daily use with remote backend: internet or VPN required between client and backend

## Need Help?

See detailed guides:
- **[SETUP.md](SETUP.md)** - Complete installation troubleshooting
- **[BACKEND_GUIDE.md](BACKEND_GUIDE.md)** - Backend operation and configuration

## Android Client

### What is an APK?
An **APK** is the installation file for Android apps (like .exe on Windows).
It contains the complete application: code, images, and configuration.

### How the App Works

**Mode Selection:**
- 🎤 **Audio Mode**: Press record → speak 4 seconds → get response
- 🖼️ **Image Mode**: Select photo → ask question → submit

**Connection Flow:**
1. Connect to WiFi where backend is running
2. App sends consultation (audio/image) to backend via HTTP
3. Backend processes and returns response
4. App displays text response
5. Optional: Play response as audio (TTS)

### Configure Backend Address (No Code Editing)

The app now includes a Settings screen to configure backend connection directly on the phone.

1. Open AMEFA on your phone.
2. Tap the `Settings` button.
3. Enter:
	- Backend host (IP or domain)
	- Port (usually `8000`)
	- HTTPS on/off
	- Recording duration (1-60 seconds)
4. Tap `Save Settings`.

The new configuration is saved and used immediately.

Default behavior: if no settings are saved yet, the app uses `http://10.0.2.2:8000/` (Android emulator default).

### Build APK

```bash
# Windows (recommended, double-click from repo root)
instalar_android.bat

# Windows (terminal)
scripts\build_android_apk.bat

# Linux/macOS
scripts/build_android_apk.sh     # Linux/macOS
```

For non-technical Windows users, `instalar_android.bat` is the easiest path.
It compiles the app and copies the APK to `releases/android/AMEFA-android-debug.apk`.
It also keeps a timestamped copy on each run.

**Manual (If script fails):**

```bash
cd android_client
gradlew.bat assembleDebug       # Windows
./gradlew assembleDebug         # Linux/macOS
```

**APK output:**

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

**Installation on phone:**
1. Copy APK to your phone
2. Open Files app → find APK file
3. Tap to install → confirm permissions

For details, see [android_client/README.md](android_client/README.md)

### ✨ Configure Backend Address (NEW)
## ESP32 Firmware

- Firmware project: [esp32_firmware](esp32_firmware)
- Main user config: [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h)
- Build script: [scripts/build_firmware.sh](scripts/build_firmware.sh)

## Recommended Server Hardware

| Profile | CPU | RAM | SSD |
|---|---:|---:|---:|
| Basic (no local LLM) | 4 vCPU | 8 GB | 30 GB |
| Recommended (LLM + TTS) | 8 vCPU | 16 GB | 80 GB |
| Clinic 24/7 (multi-device) | 12-16 vCPU | 32-64 GB | 150+ GB NVMe |

## Documentation by Language

- Spanish: [README.es.md](README.es.md)
- English (friendly): [README.en.md](README.en.md)
- French: [README.fr.md](README.fr.md)
- German: [README.de.md](README.de.md)
- Italian: [README.it.md](README.it.md)
- Portuguese: [README.pt.md](README.pt.md)
- Chinese (Simplified): [README.zh-CN.md](README.zh-CN.md)
- Hindi: [README.hi.md](README.hi.md)
- Arabic: [README.ar.md](README.ar.md)

## Technical Docs

- API spec: [docs/api_spec.yaml](docs/api_spec.yaml)
- Architecture: [docs/arquitectura.md](docs/arquitectura.md)
- Observability tuning (PromQL): [docs/observability/promql_tuning_playbook.md](docs/observability/promql_tuning_playbook.md)
- Observability stack compose: [docker-compose.observability.yml](docker-compose.observability.yml)
- ESP32 hardware notes: [docs/hardware/esquema_esp32.md](docs/hardware/esquema_esp32.md)

## Safety Notice

AMEFA provides guidance support only and does not replace professional medical diagnosis.
In emergencies, contact your local emergency services immediately.
