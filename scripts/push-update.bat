@echo off
REM Double-clic ou : push-update.bat "Message du commit"
cd /d "%~dp0.."
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0push-update.ps1" %*
