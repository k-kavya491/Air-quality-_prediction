# AirSense — Start all services
# Run from: c:\projects\airsense\
# Usage:  .\start.ps1

Write-Host "Starting AirSense..." -ForegroundColor Cyan

# 1. Databases
Write-Host "`n[1/3] Starting databases..." -ForegroundColor Yellow
docker compose up -d
Start-Sleep -Seconds 5

# 2. Backend (in new terminal window)
Write-Host "[2/3] Starting backend..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd 'c:\projects\airsense\backend'; `$env:TF_CPP_MIN_LOG_LEVEL='3'; `$env:TF_ENABLE_ONEDNN_OPTS='0'; .\venv\Scripts\python.exe -m uvicorn main:app --port 8000; Read-Host"
) -WindowStyle Normal

Write-Host "  Waiting 45 seconds for TensorFlow models to load..." -ForegroundColor Gray
Start-Sleep -Seconds 45

# 3. Frontend (in new terminal window)
Write-Host "[3/3] Starting frontend..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd 'c:\projects\airsense\frontend'; npm run dev; Read-Host"
) -WindowStyle Normal

Start-Sleep -Seconds 8

# 4. Verify
Write-Host "`nChecking services..." -ForegroundColor Cyan
try {
    $h = Invoke-RestMethod "http://127.0.0.1:8000/api/health" -TimeoutSec 5
    Write-Host "  Backend : OK ($($h.status))" -ForegroundColor Green
} catch {
    Write-Host "  Backend : still loading, open browser in a moment" -ForegroundColor Yellow
}

Write-Host "`n  Frontend : http://localhost:5173" -ForegroundColor Green
Write-Host "  Backend  : http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "  API Docs : http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "`nOpen http://localhost:5173 in your browser." -ForegroundColor Cyan
