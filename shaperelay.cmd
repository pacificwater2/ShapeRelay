@echo off
"%~dp0.model-env\Scripts\python.exe" -X utf8 "%~dp0shaperelay\app.py" %*
exit /b %errorlevel%
