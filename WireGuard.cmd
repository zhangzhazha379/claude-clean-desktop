@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -B -I -X utf8 CrownLA\desktop_relay.py
if errorlevel 1 pause
