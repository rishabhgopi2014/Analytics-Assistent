# ============================================================
#  Banking Analytics Assistant - Startup Script (Windows)
# ============================================================

$ProjectRoot = $PSScriptRoot
$VenvActivate = Join-Path $ProjectRoot "venv\Scripts\Activate.ps1"
$LogDir = Join-Path $ProjectRoot "logs"
$Port = 8000

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Banking Analytics Assistant - START   " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# --- 1. Ensure logs directory exists ---
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir | Out-Null
    Write-Host "[OK] Created logs directory." -ForegroundColor Green
}

# --- 2. Activate virtual environment ---
if (Test-Path $VenvActivate) {
    Write-Host "[..] Activating virtual environment..." -ForegroundColor Yellow
    & $VenvActivate
    Write-Host "[OK] Virtual environment activated." -ForegroundColor Green
}
else {
    Write-Host "[!!] venv not found at $VenvActivate" -ForegroundColor Red
    Write-Host "     Run: python -m venv venv" -ForegroundColor Red
    exit 1
}

# --- 3. Check / Start Ollama ---
Write-Host "[..] Checking Ollama status..." -ForegroundColor Yellow

$ollamaRunning = $false
try {
    Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -Method GET -TimeoutSec 3 -ErrorAction Stop | Out-Null
    $ollamaRunning = $true
}
catch {
    $ollamaRunning = $false
}

if ($ollamaRunning) {
    Write-Host "[OK] Ollama is already running." -ForegroundColor Green
}
else {
    Write-Host "[..] Ollama not running - starting it in background..." -ForegroundColor Yellow
    Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 4

    $ollamaStarted = $false
    try {
        Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -Method GET -TimeoutSec 5 -ErrorAction Stop | Out-Null
        $ollamaStarted = $true
    }
    catch {
        $ollamaStarted = $false
    }

    if ($ollamaStarted) {
        Write-Host "[OK] Ollama started successfully." -ForegroundColor Green
    }
    else {
        Write-Host "[!!] Could not start Ollama. Make sure it is installed." -ForegroundColor Red
        Write-Host "     Download: https://ollama.ai/download" -ForegroundColor Red
        exit 1
    }
}

# --- 4. Check port availability ---
$existing = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "[!!] Port $Port is already in use. Is the server already running?" -ForegroundColor Red
    Write-Host "     Run .\stop.ps1 first, or change the port in this script." -ForegroundColor Red
    exit 1
}

# --- 5. Launch FastAPI via uvicorn ---
Write-Host ""
Write-Host "[..] Starting FastAPI server on http://localhost:$Port ..." -ForegroundColor Yellow
Write-Host "     Press Ctrl+C to stop." -ForegroundColor DarkGray
Write-Host ""

Set-Location $ProjectRoot
uvicorn backend.app:app --host 0.0.0.0 --port $Port --reload
