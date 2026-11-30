@echo off
title Veloskyra Chatbot Service (Aria) - Port 8000
echo ============================================================
echo   Starting Veloskyra Chatbot Service (Aria)...
echo ============================================================
echo.

:: Move to the directory containing this script
cd /d "%~dp0ChatbotService.API"

:: Check if python is available
where python >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] Python is not found in your PATH!
    echo Please install Python 3.10+ and check "Add Python to PATH".
    echo.
    pause
    exit /b 1
)

:: Read from .env if present
if exist "%~dp0ChatbotService.API\.env" (
    for /f "usebackq tokens=1,* delims==" %%a in ("%~dp0ChatbotService.API\.env") do (
        if not "%%a"=="" if not "%%b"=="" set "%%a=%%b"
    )
)

:: Set fallback service URLs if not specified
if "%FLIGHT_SERVICE_URL%"=="" set FLIGHT_SERVICE_URL=http://localhost:5090
if "%BOOKING_SERVICE_URL%"=="" set BOOKING_SERVICE_URL=http://localhost:5122
if "%AUTH_SERVICE_URL%"=="" set AUTH_SERVICE_URL=http://localhost:5228

echo [INFO] Environment configured:
echo   - Port: 8000
echo   - Flight Service: %FLIGHT_SERVICE_URL%
echo   - Booking Service: %BOOKING_SERVICE_URL%
echo   - Auth Service:    %AUTH_SERVICE_URL%
echo.
echo Launching Uvicorn server on http://localhost:8000 ...
echo Press Ctrl+C to stop the chatbot.
echo.

python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Failed to start chatbot service.
    echo If dependencies are missing, run:
    echo   pip install -r requirements.txt
    echo.
    pause
)
