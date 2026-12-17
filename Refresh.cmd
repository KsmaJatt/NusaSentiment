@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" daily.py
if errorlevel 1 pause
