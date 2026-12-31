@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src"
".venv\Scripts\python.exe" -X utf8 -m tracelens.lab %*
