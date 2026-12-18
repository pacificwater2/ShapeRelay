@echo off
cd /d "%~dp0"
"..\..\.venv\Scripts\python.exe" -X utf8 viewer.py --plc --service
if errorlevel 1 pause
