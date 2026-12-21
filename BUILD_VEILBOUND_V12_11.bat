@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title VEILBOUND 1.3.2 - SAFE BUILD v12.11

echo ========================================================================
echo  VEILBOUND 1.3.2 - SAFE BUILD v12.11
echo ========================================================================
echo [LAUNCHER VERSION] BUILD_VEILBOUND_V12_11.bat
echo [PROJECT ROOT] %~dp0

echo.
if not exist "%~dp0build.gradle" (
  echo [FATAL] build.gradle not found.
  echo Extract this archive into the VEILBOUND project root.
  pause
  exit /b 1
)
if not exist "%~dp0src\" (
  echo [FATAL] src folder not found.
  pause
  exit /b 1
)
if not exist "%~dp0VEILBOUND_BUILD_V12_11.ps1" (
  echo [FATAL] VEILBOUND_BUILD_V12_11.ps1 not found beside this launcher.
  pause
  exit /b 1
)

echo [OK] Dedicated v12.11 safe-build launcher found.
echo.
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0VEILBOUND_BUILD_V12_11.ps1"
set "BUILD_RESULT=%ERRORLEVEL%"

echo.
if "%BUILD_RESULT%"=="0" (
  echo [SUCCESS] VEILBOUND v12.11 build completed.
) else (
  echo [ERROR] VEILBOUND v12.11 build failed with exit code %BUILD_RESULT%.
)
echo.
echo Press any key to close this window...
pause >nul
exit /b %BUILD_RESULT%