@echo off
cd /d "%~dp0"
setlocal
set "PYTHONPATH=%CD%\src"
".venv\Scripts\python.exe" -X utf8 -m tracelens %*
