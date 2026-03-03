# ============================================================
#  Banking Analytics Assistant - Stop Script (Windows)
# ============================================================

$Port = 8000

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Banking Analytics Assistant - STOP    " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# --- 1. Stop uvicorn (FastAPI) ---
Write-Host "[..] Looking for uvicorn process on port $Port..." -ForegroundColor Yellow

$connection = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue

if ($connection) {
    $procId = $connection.OwningProcess
    $process = Get-Process -Id $procId -ErrorAction SilentlyContinue

    if ($process) {
        Write-Host "[..] Stopping process '$($process.Name)' (PID: $procId)..." -ForegroundColor Yellow
        Stop-Process -Id $procId -Force
        Write-Host "[OK] FastAPI server stopped." -ForegroundColor Green
    }
    else {
        Write-Host "[!!] Could not find process for PID $procId." -ForegroundColor Red
    }
}
else {
    Write-Host "[  ] No process found listening on port $Port." -ForegroundColor DarkGray
}

# --- 2. Stop Ollama (optional) ---
Write-Host ""
$stopOllama = Read-Host "Stop Ollama as well? (y/N)"

if ($stopOllama -match '^[Yy]$') {
    $ollamaProc = Get-Process -Name "ollama" -ErrorAction SilentlyContinue
    if ($ollamaProc) {
        Stop-Process -Name "ollama" -Force
        Write-Host "[OK] Ollama stopped." -ForegroundColor Green
    }
    else {
        Write-Host "[  ] Ollama is not running." -ForegroundColor DarkGray
    }
}
else {
    Write-Host "[  ] Ollama left running." -ForegroundColor DarkGray
}

Write-Host ""
Write-Host "[OK] Shutdown complete." -ForegroundColor Green
Write-Host ""
