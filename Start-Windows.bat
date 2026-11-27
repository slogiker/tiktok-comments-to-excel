@echo off
setlocal
cd /d "%~dp0"
set "PY=py -3"
%PY% -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1
if errorlevel 1 set "PY=python"
%PY% -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1
if errorlevel 1 (
    echo Install Python 3.10 or newer from python.org, then try again.
    echo On the installer, select Add Python to PATH.
    goto fail
)
if not exist ".venv\Scripts\python.exe" (
    echo Preparing the app for first use...
    %PY% -m venv .venv
    if errorlevel 1 goto fail
)
if not exist ".venv\ready" (
    ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto fail
    type nul > ".venv\ready"
)
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup or startup did not complete. See the message above.
pause
exit /b 1
