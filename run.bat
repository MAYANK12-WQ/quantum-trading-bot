@echo off
title AI Trading Bot
echo =============================================
echo         AI Trading Bot - Python Hero
echo =============================================
echo.

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt -q

REM Copy .env.example to .env if not exists
if not exist .env (
    copy .env.example .env
    echo.
    echo [!] .env file created from template.
    echo [!] Please add your GROQ_API_KEY before continuing.
    echo [!] Open .env in Notepad and fill in your keys.
    pause
    exit
)

echo.
echo Choose what to run:
echo   1. Start Bot (paper trading)
echo   2. Open Dashboard
echo   3. Both (recommended)
echo.
set /p choice="Enter 1, 2, or 3: "

if "%choice%"=="1" (
    echo Starting bot...
    set PYTHONIOENCODING=utf-8
    python bot.py
)
if "%choice%"=="2" (
    echo Opening dashboard...
    start "" streamlit run dashboard.py
)
if "%choice%"=="3" (
    echo Starting bot in background...
    set PYTHONIOENCODING=utf-8
    start "Trading Bot" python bot.py
    timeout /t 3 /nobreak > nul
    echo Opening dashboard...
    start "" streamlit run dashboard.py
)
