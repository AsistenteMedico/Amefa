# Healthcare Device Platform - Backend Setup Guide

## ⚙️ First-Time Setup

### 1. Create Python Virtual Environment

The `.venv` folder is NOT in the repository (it's in `.gitignore` for security). You must create it first.

#### On Windows:
```powershell
cd d:\Amefa
PowerShell -ExecutionPolicy Bypass -File scripts\setup_venv.ps1
```

#### On Linux/macOS:
```bash
cd ~/Amefa
bash scripts/setup_venv.sh
```

This script will:
- ✓ Check that Python 3.9+ is installed
- ✓ Create `.venv` folder
- ✓ Activate the environment
- ✓ Upgrade pip, setuptools, wheel
- ✓ Optionally install backend dependencies

> **Dependencias opcionales (OCR avanzado + RAG)**: el archivo
> `backend/requirements.txt` instala solo lo esencial (Tesseract OCR + RAG
> lexical, ~50MB). Para activar `easyocr`, `paddleocr` o RAG con embeddings
> instala además `backend/requirements-optional.txt` (~500MB, incluye
> `torch`). Los scripts `scripts/setup_venv.{sh,ps1}` preguntan al final si
> quieres instalarlas. El backend arranca igual sin ellas (degrada con un
> warning explicativo en logs).

### 2. Docker Setup (Optional for Direct Backend Development)

If you want to run the backend locally without Docker:

```powershell
# Windows
.\\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

```bash
# Linux/macOS
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## ✅ Backend is Now Running!

### Current Status
- **Backend service**: ✅ Running (Healthy)
- **Nginx reverse proxy**: ✅ Running  
- **OpenTelemetry collector**: ✅ Running
- **Access URL**: `https://localhost` (or `http://localhost:8000` directly)

### Quick Commands

#### Start Backend
```powershell
cd d:\Amefa
start.bat
```

#### View Live Logs
```powershell
cd d:\Amefa
docker compose -f docker-compose.prod.yml logs -f backend
```

#### View Backend Logs (Last 50 lines)
```powershell
cd d:\Amefa
docker compose -f docker-compose.prod.yml logs backend --tail 50
```

#### Check Backend Health
```powershell
cd d:\Amefa
docker compose -f docker-compose.prod.yml ps
```

#### Stop Backend
```powershell
cd d:\Amefa
docker compose -f docker-compose.prod.yml down
```

#### Restart Backend
```powershell
cd d:\Amefa
docker compose -f docker-compose.prod.yml restart backend
```

## Configuration

The `.env` file (created automatically) contains all backend settings:

- **JWT_SECRET**: Security keys for API authentication
- **LOG_LEVEL**: Logging verbosity (INFO, DEBUG, etc.)
- **CORS_ALLOWED_ORIGINS**: Which domains can access the backend
- **AI features**: All disabled by default for faster startup
  - STT (Speech-to-Text)
  - OCR (Image recognition)
  - LLM (Large Language Model)
  - TTS (Text-to-Speech)
  - RAG (Document retrieval)

### To Enable AI Features

Edit `.env` and set to `true`:
```env
AI_LLM_ENABLED=true
AI_TTS_ENABLED=true
AI_STT_ENABLED=true
```

Then restart:
```powershell
docker compose -f docker-compose.prod.yml down
start.bat
```

## Logs Explained

### Healthy Backend Looks Like:
```
backend-1  | INFO:     Uvicorn running on http://0.0.0.0:8000
backend-1  | INFO:     Started server process [1]
backend-1  | INFO:     Application startup complete.
backend-1  | {"timestamp": "...", "level": "INFO", "message": "request_processed method=GET path=/health status=200"}
```

### Common Issues

**Backend won't start:**
- Check if port 8000 or 443 are already in use
- Ensure Docker Desktop is running
- Run: `docker system prune` to free space

**Logs show "Connection refused":**
- Wait 30 seconds after starting (services need time to boot)
- Check: `docker compose -f docker-compose.prod.yml ps`

**Logs show "Out of memory":**
- Increase Docker Desktop memory in Settings > Resources

## Integration with Android App

1. Android app connects to backend at: `http://10.0.2.2:8000` (default)
2. You can change this in the **Settings** screen (no code editing needed)
3. Backend responds with audio/text medical recommendations

## Production Deployment

For production (outside localhost):
- Update `.env` with real domain and HTTPS certificate
- Set: `CORS_ALLOWED_ORIGINS=https://yourdomain.com`
- Enable SSL: `LETSENCRYPT_DOMAIN=yourdomain.com`

## Need Help?

- **Logs not showing?** → Run: `docker logs amefa-backend-1 --follow`
- **Port blocked?** → Run: `netstat -ano | findstr 8000` to find what's using it
- **Docker issues?** → Restart Docker Desktop completely

---

**Everything is configured and ready to go!** 🚀
