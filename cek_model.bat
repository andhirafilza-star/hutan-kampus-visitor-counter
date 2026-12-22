@echo off
cd /d "%~dp0"
call venv\Scripts\activate
python cek_kelas.py
pause
