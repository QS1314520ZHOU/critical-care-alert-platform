@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo.
echo ========================================
echo  Critical Care Alert Platform
echo ========================================
echo.

echo [1/3] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.11+
    pause
    exit /b 1
)
python --version
echo.

echo [2/3] Activating virtual environment...
if not exist ".venv" (
    echo Creating .venv and installing dependencies...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    pip install -e ".[dev]" -q --disable-pip-version-check -i https://pypi.tuna.tsinghua.edu.cn/simple
    echo Dependencies installed
) else (
    call .venv\Scripts\activate.bat
    echo Ready
)
echo.

echo [3/3] Starting server...
echo.
echo ========================================
echo  URLs:
echo    http://localhost:8000/
echo    http://localhost:8000/patient-monitor
echo    http://localhost:8000/workbench
echo    http://localhost:8000/docs
echo.
echo  Press Ctrl+C to stop
echo ========================================
echo.

python -m uvicorn ccalert.api.app:create_app --factory --reload --host 0.0.0.0 --port 8000

pause
