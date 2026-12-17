@echo off
title ASTU Special School AI Assistant
echo ======================================================================
echo Starting ASTU Special School AI Assistant...
echo ======================================================================
cd /d "%~dp0"
start "" /b cmd /c pnpm start
start "" /b cmd /c pnpm admin
echo.
echo Both websites are starting:
echo - Student website:  http://localhost:5000
echo - Admin website:    http://localhost:5001
echo ======================================================================
pause
