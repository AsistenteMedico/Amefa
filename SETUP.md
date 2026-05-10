# Installation Guide - Healthcare Device Platform

Complete step-by-step instructions for getting started with the project.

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

### Build APK
```bash
# Windows
instalar_android.bat

# Windows (terminal)
scripts\build_android_apk.bat

# Linux/macOS
bash scripts/build_android_apk.sh
```

Para usuarios no tecnicos en Windows, `instalar_android.bat` (en la raiz del repo) es el flujo recomendado de doble clic.
Ese instalador:
- ejecuta `scripts\build_android_apk.bat`
- valida que el APK se haya generado
- copia el resultado a `releases/android/AMEFA-android-debug.apk`
- crea una copia extra con marca de tiempo en la misma carpeta

En Windows, `scripts\build_android_apk.bat` ahora hace la preparacion automaticamente para usuarios no tecnicos:
- detecta Java 17 en rutas comunes y ajusta `JAVA_HOME` para la sesion actual
- detecta Android SDK y crea `android_client\local.properties`
- descarga Android Command-line Tools si el SDK existe pero no trae `sdkmanager`
- instala `platform-tools`, `platforms;android-34` y `build-tools;34.0.0` si `sdkmanager` ya esta disponible
- repara `android_client\gradle\wrapper\gradle-wrapper.jar` si esta dañado o incompleto
- ejecuta la compilacion del APK sin pedir comandos extra de Gradle

Si solo quieres preparar el entorno sin compilar todavia:

```text
scripts\setup_android_tools.bat
```

Ese script usa la misma automatizacion y deja el proyecto listo para que luego ejecutes `scripts\build_android_apk.bat`.

The APK will be generated at:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
releases/android/AMEFA-android-debug.apk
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

### OCR engine selection (backend)

Backend OCR now supports real engines with runtime selection:

- AI_OCR_ENGINE=easyocr (recommended default)
- AI_OCR_ENGINE=tesseract
- AI_OCR_ENGINE=paddle

Optional variables:

- AI_OCR_EASYOCR_LANGS=es,en
- AI_OCR_TESSERACT_LANG=spa+eng

In Docker production image, Tesseract binaries are installed automatically.

### Persistent storage in production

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
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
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

### Python: "command not found"

**Windows:** Python might not be in PATH
```powershell
# Find Python installation
Get-Command python
# Or use full path
C:\Users\YourName\AppData\Local\Programs\Python\Python312\python.exe --version
```

**Linux/macOS:** Use `python3` instead of `python`
```bash
python3 --version
# Make alias (optional)
alias python=python3
```

### Docker: "Docker daemon is not running"

- Windows: Open Docker Desktop application
- macOS: Open Docker.app from Applications folder
- Linux: `sudo systemctl start docker`

### Backend won't start: "Port 8000 already in use"

```powershell
# Windows - Find what's using port 8000
netstat -ano | findstr 8000

# Linux/macOS
lsof -i :8000

# Kill the process or choose different port
```

### Virtual environment not activating

```powershell
# Windows - Fix execution policy
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

# Then activate manually
.\.venv\Scripts\Activate.ps1
```

### Backend shows "Connection refused"

- Wait 30 seconds (services need time to boot)
- Check Docker is running: `docker ps`
- View logs: `docker compose logs backend`

### Java not found (for Android)

```bash
# Windows - Set Java path
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot'
$env:Path="$env:JAVA_HOME\bin;$env:Path"

# Linux/macOS
export JAVA_HOME=/usr/libexec/java_home -v 17
```

---

## What Each Folder Contains

| Folder | Purpose |
|--------|---------|
| `backend/` | FastAPI backend (Python) |
| `android_client/` | Android app (Kotlin/Compose) |
| `esp32_firmware/` | Microcontroller code (C++) |
| `docs/` | API documentation |
| `scripts/` | Helper scripts for building/running |
| `healthcare-device-platform/` | Docker compose and nginx config |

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
