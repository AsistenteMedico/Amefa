# AMEFA - Beginner User Guide

This guide explains AMEFA in simple terms for non-technical users.
If something sounds complicated, think of AMEFA as a system with 3 parts:

- a central server that thinks and answers
- firmware for the ESP32 board that captures audio, images, and plays responses
- an Android app to use the system from a phone

If you want the full technical version, see [README.en.md](README.en.md).

If you need a simple guide for deployment and production, see [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).

For advanced setup details (environment variables, CI/CD), see [SETUP.md](SETUP.md).

## 1. What AMEFA does

AMEFA helps capture information by voice or image, send it to the backend, and return a response.
The basic flow is:

1. The device captures audio or an image.
2. The backend processes the information.
3. The system generates a text or audio response.
4. If you use the ESP32 board, the speaker can play the response.
5. If you use the Android app, you can see the result on screen and hear it.

## 2. What you need before starting

### To use the backend

- Windows, Linux, or macOS
- Docker Desktop if you want the easiest setup
- Python 3.9+ if you prefer running the backend without Docker
- Git to download the project

### To use the ESP32 firmware

- A compatible ESP32 board
- A USB data cable
- Visual Studio Code with PlatformIO, or the PlatformIO CLI
- The Wi-Fi network the device will connect to

### To use the Android app

- An Android phone
- Android SDK and Java 17 if you want to build the APK
- A USB cable or ADB to install the app on the phone

## 3. Installing the backend

The easiest way for beginners is to use Docker.

### Recommended option: Docker

1. Install Docker Desktop.
2. Open a terminal in the project folder.
3. Run the setup script:

```powershell
scripts\setup.bat
```

4. Start the backend:

```powershell
start.bat
```

5. Open the browser and check that the system responds:

```text
https://localhost/health
```

If everything is fine, you should see something like:

```json
{"status":"ok"}
```

### Advanced option: run without Docker

This option is useful if you want more freedom to modify the backend.

1. Create the Python virtual environment.
2. Install the backend dependencies.
3. Start FastAPI with Uvicorn.

Example on Windows:

```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
# Optional (~500MB): only if you want advanced AI OCR (easyocr/paddleocr)
# pip install -r backend/requirements-optional.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

> AMEFA works without the optional package using Tesseract OCR (included). Install `requirements-optional.txt` only if you need more advanced AI-based text recognition.

### What each step does

- `setup.bat` prepares basic configuration files.
- `start.bat` starts the containers.
- `/health` checks that the backend is alive.

## 4. Basic backend configuration

Before using AMEFA, review the `.env` file.

The most important values are:

- `JWT_SECRET`: protects authentication.
- `JWT_EXPIRES_SECONDS`: how long the access lasts.
- `CORS_ALLOWED_ORIGINS`: allows your app or browser to talk to the backend.
- `RATE_LIMIT_PER_MINUTE`: request limit.
- `STORAGE_PERSIST`: decides whether data is stored only in memory or also on disk.

If you are not sure what to put, use the example file values and only change the IP or domain of your machine.

## 5. Installing and loading the ESP32 firmware

The firmware is the program that lives inside the ESP32 board.
It does three main things:

- connects the board to Wi-Fi
- captures audio or image
- sends the information to the backend and plays the response

### Step 1: open the correct folder

Open `esp32_firmware/` in Visual Studio Code or in your terminal.

### Step 2: configure your network and backend

Edit [esp32_firmware/include/user_config.h](esp32_firmware/include/user_config.h) and fill in:

- your Wi-Fi network name
- your Wi-Fi password
- the backend address
- device credentials, if needed

### Step 3: build the firmware

If you use the PlatformIO CLI, build with:

```bash
pio run -e esp32s3
```

If your board is a legacy variant, the project also supports the `esp32cam` environment.

### Step 4: upload the firmware to the board

When the build finishes, upload the firmware through USB:

```bash
pio run -e esp32s3 -t upload
```

### Step 5: check that it works

When the board starts correctly, it usually:

- connects to Wi-Fi
- requests a token from the backend
- records a short audio sample
- sends the request to the backend
- plays the response if everything is fine

### What you should expect if everything worked

- the status LED stops blinking like an error
- the console shows connection success messages
- the backend receives requests from the board

## 6. Installing the Android APK

The Android app lets you use AMEFA from a phone.

### Step 1: prepare the environment

On Windows, the easiest way is to use the automatic script:

```text
scripts\setup_android_tools.bat
```

That script helps prepare Java, the Android SDK, and the required tools.

### Step 2: build the APK

When the environment is ready, build the app:

```text
scripts\build_android_apk.bat
```

On Linux or macOS, use:

```bash
bash scripts/build_android_apk.sh
```

### Step 3: find the generated APK

The file is usually located at:

```text
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
```

### Step 4: install it on the phone

You have two simple options:

#### Option A: copy the file to the phone

1. Connect the phone by USB.
2. Copy the APK to the phone storage.
3. Open the file from the file manager app.
4. Accept the installation.

#### Option B: use ADB

```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

### Step 5: set the backend address in the app

When you open the app:

1. Go to Settings.
2. Enter the backend IP or domain.
3. Save the changes.
4. Verify that the app can connect.

## 7. How to use AMEFA every day

### If you use the backend in a browser

1. Start the backend.
2. Check `/health`.
3. Use the app or the board to send audio or image.

### If you use the ESP32 board

1. Turn on the board.
2. Wait for it to connect to Wi-Fi.
3. Speak near the microphone or start the capture.
4. Wait for the response in audio or LED, depending on the setup.

### If you use Android

1. Open the app.
2. Check that the backend is configured.
3. Tap the audio or image feature.
4. Read or listen to the response.

## 8. Common problems and a simple fix

### The backend does not open

- Check that Docker is running.
- Check that the backend container started correctly.
- Open `https://localhost/health`.

### The ESP32 does not connect

- Check the Wi-Fi name and password.
- Check the backend address.
- Rebuild the firmware if you changed the configuration.

### The Android app does not connect

- Check the backend IP or domain.
- Make sure the phone is on the right network.
- Confirm that the backend is running.

### Where to ask for help

- If the problem is technical, open the technical README for your language.
- If you only need deployment steps, open [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).
