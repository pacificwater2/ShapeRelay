@echo off
cd /d "%~dp0"
"..\..\.venv\Scripts\python.exe" -X utf8 viewer.py --wrist
if errorlevel 1 pause
