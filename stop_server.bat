@echo off
echo Stopping ASTU Special School AI Assistant...
for %%p in (5000 5001) do for /f "tokens=5" %%a in ('netstat -aon ^| findstr /r /c:":%%p .*LISTENING"') do taskkill /f /pid %%a 2>nul
echo Server stopped.
pause
