# AMEFA (Family Medical Assistant)

AMEFA is a medical-assistant platform that connects a backend AI server with client devices:
- ESP32 hardware device (microphone/camera/speaker)
- Android mobile app

It supports both deployment topologies:
- Local backend on the same LAN
- Remote backend over VPN/secure internet

## Key Points

- Voice and image consultations
- AI processing on backend (STT, OCR, RAG, LLM, TTS)
- Audio response back to device
- Works with local or remote backend architecture

## Internet Requirements

- Initial setup (first time): internet required (Docker images, dependencies, model downloads)
- Daily use with local backend: no external internet required
- Daily use with remote backend: internet or VPN required between client and backend

## Quick Start

### Windows

1. Run [scripts/setup.bat](scripts/setup.bat)
2. Run [scripts/run_backend.bat](scripts/run_backend.bat)
3. Open `https://localhost/health`

### Linux/macOS

1. Run `bash scripts/setup.sh`
2. Run `bash scripts/run_backend.sh`
3. Open `https://localhost/health`

Expected health response:

```json
{"status":"ok"}
```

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

### ⚠️ CRITICAL: Configure Backend Address

The app needs to know where your backend is located. **Edit before building:**

**For Local Backend (192.168.1.100:8000):**
```
Edit: android_client/app/src/main/java/com/healthcare/android/MainActivity.kt
Line: .baseUrl("http://10.0.2.2:8000/")
Change to: .baseUrl("http://192.168.1.100:8000/")
```

**For Remote Backend (HTTPS domain):**
```
.baseUrl("https://yourdomain.com/")
```

Then rebuild and reinstall APK.

**Future:** Settings screen planned to configure address in-app without code editing.

### Build APK

```bash
scripts\build_android_apk.bat    # Windows
scripts/build_android_apk.sh     # Linux/macOS
```

**Manual (If script fails):**

```bash
cd android_client
gradlew.bat assembleDebug       # Windows
./gradlew assembleDebug         # Linux/macOS
```

**APK output:**

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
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
- ESP32 hardware notes: [docs/hardware/esquema_esp32.md](docs/hardware/esquema_esp32.md)

## Safety Notice

AMEFA provides guidance support only and does not replace professional medical diagnosis.
In emergencies, contact your local emergency services immediately.
