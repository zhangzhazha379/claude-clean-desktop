@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv || python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -I -B -c "import sys;assert sys.version_info[:2]==(3,12),'Please install Python 3.12 x64'" || goto fail
".venv\Scripts\python.exe" -I -B -m pip install --disable-pip-version-check --only-binary=:all: -r requirements.txt || goto fail
".venv\Scripts\python.exe" -I -B -X utf8 setup_desktops.py || goto fail
exit /b 0
:fail
echo Setup failed. Check README.md and the message above.
pause
exit /b 1
