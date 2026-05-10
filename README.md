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

Build APK:

```bash
scripts\build_android_apk.bat    # Windows
scripts/build_android_apk.sh     # Linux/macOS
```

APK output:

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
```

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
