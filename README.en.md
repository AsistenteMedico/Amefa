# AMEFA - Family Medical Assistant

## What is AMEFA?

AMEFA is a smart medical consultation system with two components:
- 🖥️ **Backend**: server that processes medical consultations (runs on PC/server)
- 📱 **Client Device**: ESP32 (hardware) or Android phone (app)
- 📡 **Connection**: communicate via local WiFi or with a remote server (VPN/secure Internet)

⚠️ **Important note about internet**:
- **Initial setup (first time)**: YES requires internet to download Docker, AI models, etc.
- **Daily use on local network**: NO external internet needed.
- **Daily use with remote server**: YES, requires internet or VPN between client and backend.

You can:
- 🗣️ **Speak** about your symptoms
- 📸 **Take photos** of skin conditions, medications, or prescriptions
- 👂 **Listen** to medical recommendations

All **private, secure, and locally networked**.

## Features

✅ **Voice Consultation** - Just speak naturally  
✅ **Image Consultation** - Show symptoms or documents  
✅ **Voice Response** - Listen to recommendations  
✅ **Private** - Your data travels on controlled network paths (LAN/VPN/HTTPS)  
✅ **Flexible topology** - Local backend or remote backend
✅ **24/7 Available** - Always ready while backend is running  

## Quick Installation (No Technical Experience)

### On Windows

1. **Download the project**
   - Ask your technical contact for `AMEFA.zip`
   - Or download from GitHub as ZIP

2. **Extract on your PC**
   - Right-click → Extract All
   - Choose a folder (example: `C:\AMEFA`)

3. **Run installation**
   - Open the extracted folder
   - Find the `scripts` folder
   - Double-click `setup.bat`
   - Wait for it to finish

4. **Start the system**
   - Double-click `run_backend.bat`
   - Wait 1-2 minutes to start

5. **Verify it works**
   - Open browser: `https://localhost/health`
   - If you see `{"status":"ok"}`, it works ✅

### On Linux/macOS

```bash
# Download
git clone https://github.com/joseangelalvarez/healthcare-device-platform AMEFA
cd AMEFA

# Install
bash scripts/setup.sh

# Run
bash scripts/run_backend.sh
```

## Daily Use Tools

**On Windows, these are your main tools:**

| File | What it does |
|------|-------------|
| `run_backend.bat` | Start the system |
| `stop_backend.bat` | Stop the system |
| `restart_backend.bat` | Restart if something fails |
| `view_logs.bat` | See what's happening |

Simply **double-click** any of these.

## Install on Android (Optional)

AMEFA includes an Android app to consult from your phone:

```bash
# From the project root folder:
scripts\build_android_apk.bat     # Windows
scripts/build_android_apk.sh      # Linux/macOS
```

The APK will appear in:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

Then install it on your phone.

## Hardware Setup (Optional)

If you want to use the physical device:

### Required Components
- 1x ESP32-S3 (main board)
- 1x INMP441 Microphone (record voice)
- 1x MAX98357A Amplifier (listen to responses)
- 1x 3W Speaker (audio output)
- 1x OV2640 Camera (optional, for photos)

### Wiring Diagram

**Microphone INMP441:**
```
INMP441 VDD  → ESP32 3V3
INMP441 GND  → ESP32 GND
INMP441 WS   → ESP32 GPIO41
INMP441 SCK  → ESP32 GPIO42
INMP441 SD   → ESP32 GPIO40
```

**Amplifier MAX98357A:**
```
MAX98357A VIN   → 5V
MAX98357A GND   → GND
MAX98357A BCLK  → ESP32 GPIO38
MAX98357A LRC   → ESP32 GPIO39
MAX98357A DIN   → ESP32 GPIO37
Speaker → SPK+ and SPK- of MAX98357A
```

## First Complete Test

### 1. Backend is working
```bash
curl -k https://localhost/health
# Should respond: {"status":"ok"}
```

### 2. Connect ESP32 (if you have one)
- Connect ESP32 via USB
- Open `esp32_firmware` folder
- Install PlatformIO extension in VS Code
- Edit `esp32_firmware/include/user_config.h`:
  ```c
  #define WIFI_SSID "your_wifi"
  #define WIFI_PASSWORD "your_password"
  #define BACKEND_BASE_URL "https://your_ip:8000"
  ```
- Click Build → Upload

### 3. Make a consultation
- Press the button on ESP32
- Speak near the microphone
- Wait for response

## Common Problems

| Problem | Solution |
|---------|----------|
| "Ports 80/443 in use" | Another program is using them. Close Docker or IIS |
| "Can't connect to backend" | Check that backend is running (`run_backend.bat`) |
| "No sound from speaker" | Check MAX98357A connections |
| "First run is slow" | Normal - downloading AI components (5-10 min) |

## Safety Notice

⚠️ **AMEFA helps but does NOT replace professional doctors.**

In emergencies, call ambulance: **911 or your local emergency number.**

## Get Help

1. Read the logs: `view_logs.bat`
2. Check documentation: `docs/` folder
3. Open an "Issue" on GitHub describing your problem
4. Contact your institution's technical team

## License

AMEFA is open-source software under MIT license.
You can use, modify, and distribute it freely.

## Next Step

Now run:
```bash
scripts/run_backend.bat    # Windows
scripts/run_backend.sh     # Linux/macOS
```

And open in your browser: **https://localhost/health**

Your system is ready! 🎉
