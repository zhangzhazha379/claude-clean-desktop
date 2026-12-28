@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if exist "%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe" set "PS=%SystemRoot%\Sysnative\WindowsPowerShell\v1.0\powershell.exe"
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0Bootstrap.ps1"
set "RC=%errorlevel%"
if not "%RC%"=="0" (
  echo See docs\Troubleshooting.md and run Check.cmd for diagnostics.
  pause
)
exit /b %RC%
