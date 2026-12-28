@echo off
cd /d "%~dp0"
if not exist "ClaudeManager\ClaudeManager.exe" goto setup
if not exist ".venv\Scripts\python.exe" goto setup
start "" "ClaudeManager\ClaudeManager.exe"
exit /b
:setup
call Install.cmd
