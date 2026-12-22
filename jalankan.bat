@echo off
cd /d "%~dp0"
if not exist venv\Scripts\activate.bat (
  echo Setup belum dijalankan. Klik dua kali setup_pertama_kali.bat dulu.
  pause
  exit /b 1
)
call venv\Scripts\activate
python main.py
if errorlevel 1 (
  echo.
  echo [ERROR] Aplikasi berhenti karena error di atas. Screenshot dan kirim ke Claude.
  pause
)
