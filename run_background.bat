@echo off
title ASTU Special School AI Assistant
echo ======================================================================
echo Starting ASTU Special School AI Assistant...
echo ======================================================================
cd /d "%~dp0"
start "" /b python app.py
echo.
echo Server is running!
echo - Student Chatbot:  http://localhost:5000
echo - Admin page:       http://localhost:5000/admin
echo ======================================================================
pause
