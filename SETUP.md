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

## Step 2: Create Python Virtual Environment

**IMPORTANT:** `.venv` is NOT included in the repository (it's in `.gitignore`). You must create it.

### Windows:
```powershell
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
```

### Linux/macOS:
```bash
bash scripts/setup_venv.sh
```

This creates a `.venv` folder and installs dependencies.

---

## Step 3: Setup Backend Configuration

The `.env` file is also not in the repository. Create it from the example:

```bash
# Copy example to create .env
cp .env.example .env
```

The `.env` file contains:
- JWT security secrets (auto-generated)
- AI feature flags (LLM, TTS, OCR, STT - all disabled by default)
- CORS settings
- Storage configuration

---

## Step 4: Start the Backend

### Option A: Using Docker (Recommended)

```bash
# Windows
PowerShell -ExecutionPolicy Bypass -File scripts\start_backend.ps1 -Command up

# Linux/macOS
bash scripts/run_backend.sh up
```

The backend will be available at:
- Frontend: `https://localhost`
- Direct API: `http://localhost:8000`
- Health check: `curl http://localhost:8000/health`

### Option B: Running Backend Locally (Without Docker)

```bash
# Activate virtual environment (if not already active)
# Windows:
.\.venv\Scripts\Activate.ps1
# Linux/macOS:
source .venv/bin/activate

# Install dependencies (if not done yet)
pip install -r backend/requirements.txt

# Start backend
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## Step 5: View Logs

### Docker Backend:

```bash
# Real-time logs
# Windows
PowerShell -ExecutionPolicy Bypass -File scripts\view_logs.ps1
# Linux/macOS
docker compose -f docker-compose.prod.yml logs -f backend

# Last 50 lines
docker compose -f docker-compose.prod.yml logs backend --tail 50
```

### Local Backend:
When running with `uvicorn`, logs appear in the terminal.

---

## Step 6: Install Android App (Optional)

### Build APK

```bash
# Windows
scripts\build_android_apk.bat

# Linux/macOS
bash scripts/build_android_apk.sh
```

The APK will be at:
```
android_client/app/build/outputs/apk/debug/app-debug.apk
```

### Install on Phone

**Method 1: Via ADB (Android Debug Bridge)**
```bash
adb install android_client/app/build/outputs/apk/debug/app-debug.apk
```

**Method 2: Manual**
1. Copy APK to phone via USB
2. Open Files app
3. Tap the APK file
4. Confirm installation

### Configure Backend Address

In the Android app:
1. Open Settings (⚙️)
2. Enter backend address (e.g., `192.168.1.50`)
3. Set port (default: 8000)
4. Toggle HTTPS if needed
5. Save

---

## Troubleshooting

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
