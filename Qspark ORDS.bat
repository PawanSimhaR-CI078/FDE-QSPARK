@echo off
title QSPARK Smart Parking System
cd /d "%~dp0"

echo ========================================================
echo   Starting QSPARK Smart Parking System...
echo ========================================================

:: Check if virtual environment exists
if not exist ".venv\Scripts\python.exe" (
    echo Virtual environment not found. Creating one...
    python -m venv .venv
    if errorlevel 1 (
        echo Failed to create virtual environment. Install Python 3.11+ and add it to PATH.
        pause
        exit /b 1
    )
)

:: Install dependencies
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
    echo Failed to install dependencies.
    pause
    exit /b 1
)

:: Set environment for development
set APP_ENV=development
set SECRET_KEY=change_me_in_production
set PORT=8000

:: Launch default browser once the server has had time to start
start /b "" powershell -NoProfile -WindowStyle Hidden -Command "Start-Sleep -Seconds 2; Start-Process 'http://localhost:8000/'"

:: Run the Flask application using the project's virtual environment
:: For production, run: .\.venv\Scripts\waitress-serve.exe --listen=0.0.0.0:8000 --call app:create_app
.\.venv\Scripts\python.exe run.py

pause
