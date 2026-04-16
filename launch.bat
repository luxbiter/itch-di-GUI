@echo off
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    echo Python 3.10 이상이 필요합니다.
    echo https://www.python.org/downloads/ 에서 설치하세요.
    pause & exit /b 1
)

python -c "import customtkinter" >nul 2>&1
if errorlevel 1 (
    echo [itch-dl GUI] customtkinter 설치 중...
    python -m pip install customtkinter --quiet
)

python -c "import requests" >nul 2>&1
if errorlevel 1 (
    echo [itch-dl GUI] requests 설치 중...
    python -m pip install requests --quiet
)

python itch_dl_gui.py
