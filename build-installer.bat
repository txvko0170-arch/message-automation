@echo off
setlocal
cd /d "%~dp0"

echo [1/3] Pull latest updates from GitHub...
git checkout -- bun.lock >nul 2>&1
git pull
if errorlevel 1 (
  echo Local files differ from GitHub. Resetting them to the latest version...
  git fetch origin
  git reset --hard origin/main
  if errorlevel 1 (
    echo.
    echo git pull failed. Check the internet connection and try again.
    pause
    exit /b 1
  )
)

echo [2/3] Install dependencies with Bun...
call bun install
if errorlevel 1 (
  echo.
  echo bun install failed. Install Bun first: https://bun.sh
  pause
  exit /b 1
)

echo [3/3] Build the Windows installer...
call bun run dist
if errorlevel 1 (
  echo.
  echo Build failed.
  pause
  exit /b 1
)

echo.
echo Installer is ready in the releases folder:
dir /b releases\OmniReach-Setup-*.exe
echo.
pause
