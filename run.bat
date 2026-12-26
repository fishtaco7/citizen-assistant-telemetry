@echo off
rem Start the app without a console window. Extra words are passed on.
setlocal
cd /d "%~dp0"

set "PY=pythonw"
if exist "C:\scov\Scripts\pythonw.exe" set "PY=C:\scov\Scripts\pythonw.exe"
if exist "%~dp0.venv\Scripts\pythonw.exe" set "PY=%~dp0.venv\Scripts\pythonw.exe"

if /i "%PY%"=="pythonw" (
    where pythonw >nul 2>nul
    if errorlevel 1 (
        echo Python was not found on this PC.
        echo.
        echo Run setup.bat once, or install Python 3.11+ from python.org
        echo and tick "Add python.exe to PATH" during setup.
        echo.
        pause
        exit /b 1
    )
)

rem The overlay's Python folder does not have the telemetry library yet.
set "CON=%PY:pythonw=python%"
"%CON%" -c "import grpc, PySide6, google.protobuf" >nul 2>nul
if errorlevel 1 (
    echo First start: adding what is missing ...
    call "%~dp0setup.bat" --no-pause || exit /b 1
    if exist "C:\scov\Scripts\pythonw.exe" set "PY=C:\scov\Scripts\pythonw.exe"
)

start "" "%PY%" -m cockpit %*
endlocal
