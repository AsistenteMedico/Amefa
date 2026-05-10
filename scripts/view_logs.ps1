# View backend logs in real-time
# Usage: PowerShell -ExecutionPolicy Bypass -File scripts\view_logs.ps1

Write-Host "╔════════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║         Healthcare Backend - Live Log Viewer                   ║" -ForegroundColor Cyan
Write-Host "╚════════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""
Write-Host "Starting live log stream for backend service..." -ForegroundColor Green
Write-Host "Press Ctrl+C to stop watching logs" -ForegroundColor Yellow
Write-Host ""

# Execute docker compose logs with follow flag
docker compose -f docker-compose.prod.yml logs -f backend

Write-Host ""
Write-Host "Log stream ended." -ForegroundColor Cyan
