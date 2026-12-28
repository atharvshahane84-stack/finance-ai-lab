@echo off
setlocal
cd /d "%~dp0"
title FinLens AI
set "ENV_DIR=%LOCALAPPDATA%\FinLensAI\venv"
set "PY=%ENV_DIR%\Scripts\python.exe"
if exist "%PY%" goto install
echo Creating a private Python environment for FinLens...
py -3.12 -m venv "%ENV_DIR%" 2>nul
if exist "%PY%" goto install
py -3.13 -m venv "%ENV_DIR%" 2>nul
if exist "%PY%" goto install
python -c "import sys;sys.exit(sys.version_info[:2] not in [(3,12),(3,13)])" 2>nul
if errorlevel 1 goto missing
python -m venv "%ENV_DIR%"
if errorlevel 1 goto failed
:install
if not exist "%ENV_DIR%\installed.txt" goto setup
fc /b requirements.txt "%ENV_DIR%\installed.txt" >nul
if not errorlevel 1 goto start
:setup
echo Installing requirements. The first launch needs internet access.
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt "%ENV_DIR%\installed.txt" >nul
:start
echo Keep this window open while using FinLens. Press Ctrl+C to stop.
"%PY%" -m streamlit run app.py --server.address 127.0.0.1 --server.headless false --browser.serverAddress localhost
if errorlevel 1 goto failed
exit /b 0
:missing
echo Install 64-bit Python 3.12 from python.org with the Python launcher, then try again.
pause
exit /b 1
:failed
echo FinLens could not start. See the message above and the troubleshooting section in README.md.
pause
exit /b 1
