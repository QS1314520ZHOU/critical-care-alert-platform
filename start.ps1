# Critical Care Alert Platform - Startup Script

Set-Location $PSScriptRoot

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host " Critical Care Alert Platform" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Check Python
Write-Host "[1/3] Checking Python..." -ForegroundColor Yellow
try {
    python --version
} catch {
    Write-Host "[ERROR] Python not found" -ForegroundColor Red
    exit 1
}
Write-Host ""

# 2. Activate venv
Write-Host "[2/3] Activating virtual environment..." -ForegroundColor Yellow
if (-not (Test-Path ".venv")) {
    Write-Host "Creating .venv and installing dependencies..."
    python -m venv .venv
    & .venv\Scripts\Activate.ps1
    pip install -e ".[dev]" -q --disable-pip-version-check -i https://pypi.tuna.tsinghua.edu.cn/simple
    Write-Host "Dependencies installed" -ForegroundColor Green
} else {
    & .venv\Scripts\Activate.ps1
    Write-Host "Ready" -ForegroundColor Green
}
Write-Host ""

# 3. Start server
Write-Host "[3/3] Starting server..." -ForegroundColor Yellow
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host " URLs:" -ForegroundColor White
Write-Host "   http://localhost:8000/" -ForegroundColor Green
Write-Host "   http://localhost:8000/patient-monitor" -ForegroundColor Green
Write-Host "   http://localhost:8000/workbench" -ForegroundColor Green
Write-Host "   http://localhost:8000/docs" -ForegroundColor Green
Write-Host ""
Write-Host " Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

python -m uvicorn ccalert.api.app:create_app --factory --reload --host 0.0.0.0 --port 8000
