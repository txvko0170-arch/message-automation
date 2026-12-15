@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo [1/4] Pull the latest changes from GitHub...
git pull
if errorlevel 1 goto failed

if not exist ".venv\Scripts\python.exe" (
  echo [2/4] Create the Python environment...
  py -3 -m venv .venv 2>nul || python -m venv .venv
  if not exist ".venv\Scripts\python.exe" goto failed
) else (
  echo [2/4] Python environment is ready.
)

set "PY=%~dp0.venv\Scripts\python.exe"

echo [3/4] Install dependencies...
"%PY%" -m pip install --upgrade pip >nul
"%PY%" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto failed

echo [4/4] Build the Windows app...
taskkill /IM OmniReach.exe /F >nul 2>nul
timeout /t 2 /nobreak >nul
if exist "dist\OmniReach" (
  rmdir /s /q "dist\OmniReach" >nul 2>nul
  if exist "dist\OmniReach" (
    echo.
    echo The old build folder is in use: dist\OmniReach
    echo Close OmniReach.exe, then run this file again.
    goto failed
  )
)
"%PY%" -m PyInstaller --noconfirm --clean OmniReach.spec
if errorlevel 1 goto failed

echo.
echo Build finished.
echo File: %~dp0dist\OmniReach\OmniReach.exe
start "" "%~dp0dist\OmniReach"
pause
exit /b 0

:failed
echo.
echo Build failed. Read the messages above.
pause
exit /b 1
