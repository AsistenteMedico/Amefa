# AMEFA - Beginner User Guide

This guide explains AMEFA in simple terms for non-technical users.
If something sounds complicated, think of AMEFA as a system with 3 parts:

- a central server that thinks and answers
- firmware for the ESP32 board that captures audio, images, and plays responses
- an Android web/PWA client to use the system from a phone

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
5. If you use the Android web client, you can see the result on screen and hear it.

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

### To use the Android web client

- An Android phone with a modern browser
- Node.js 22+ if you want to run or build the client locally
- Access from the phone to the backend URL on the same network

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

## 6. Using the Android web client

The main mobile client is now `android_app`, a web/PWA client served by Node.js.

### Step 1: build the client package

On Windows, the easiest way is:

```text
scripts\build_android_app.bat
```

On Linux or macOS, use:

```bash
bash scripts/build_android_app.sh
```

### Step 2: find the generated package

The build leaves the client here:

```text
releases/android/android_app-dist/
releases/android/AMEFA-android_app-dist.zip
```

### Step 3: start the client server

From the generated package folder:

```text
cd releases\android\android_app-dist
set BACKEND_BASE_URL=https://YOUR-BACKEND
node server.cjs
```

On Linux or macOS:

```bash
cd releases/android/android_app-dist
BACKEND_BASE_URL=https://YOUR-BACKEND node server.cjs
```

### Step 4: open it on the phone

1. Connect the phone to the same network as the machine running the client.
2. Open `http://YOUR-PC-IP:3000` in the phone browser.
3. If the browser offers it, install it as a web app/PWA.
4. Verify that the client can answer through the backend.

### Step 5: set the backend address

Before starting the client server:

1. Set `BACKEND_BASE_URL` to the backend IP or domain.
2. Verify that the backend responds on `/health` from the same network.
3. Start `node server.cjs`.
4. Open the client from the phone browser.

### Optional: build a native Android APK

If you prefer installing an APK instead of using the browser/PWA:

```text
scripts\build_android_native.bat
```

The resulting debug APK is generated at:

```text
releases/android/AMEFA-android_app-debug.apk
```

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

1. Open the web client in the browser or installed PWA.
2. Check that `BACKEND_BASE_URL` points to the backend.
3. Tap the image or chat feature.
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

### The Android web client does not connect

- Check the backend IP or domain.
- Make sure the phone is on the right network.
- Confirm that the backend is running.

### Where to ask for help

- If the problem is technical, open the technical README for your language.
- If you only need deployment steps, open [GUIA_PRODUCCION_PRINCIPIANTES.md](GUIA_PRODUCCION_PRINCIPIANTES.md).
