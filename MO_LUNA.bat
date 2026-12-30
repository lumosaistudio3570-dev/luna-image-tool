@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title LUNA Image Tool Launcher
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0LUNA_START.ps1"
if errorlevel 1 (
  echo.
  echo LUNA could not start. Please read the message above.
  pause
)
endlocal
