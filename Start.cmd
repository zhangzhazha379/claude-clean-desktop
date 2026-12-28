@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
if not exist ".venv\ccd-ready-v0.2" goto setup
if not exist "ClaudeManager\ClaudeManager.exe" goto setup
if not exist ".venv\Scripts\python.exe" goto setup
start "" "ClaudeManager\ClaudeManager.exe"
exit /b
:setup
call Install.cmd
