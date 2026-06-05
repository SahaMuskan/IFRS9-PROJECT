@echo off
REM Launch the IFRS 9 benchmarking website using the project's virtual env.
REM Double-click this file, then open http://127.0.0.1:5000 in your browser.
cd /d "%~dp0"
".venv\Scripts\python.exe" "webapp\app.py"
pause
