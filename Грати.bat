@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo Python не знайдено. Встанови його з https://www.python.org/downloads/ ^(галочка "Add python.exe to PATH"^).
    pause
    exit /b 1
)
python -c "import pygame" >nul 2>nul
if errorlevel 1 (
    echo Встановлюю pygame...
    python -m pip install --user pygame
)
python main.py %*
if errorlevel 1 pause
