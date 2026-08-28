@echo off
rem Bugunun gonderisini uretir ve (anahtarlar varsa) paylasir.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
"%~dp0venv\Scripts\python.exe" calistir.py %*
