@echo off
cd /d "%~dp0"
title Setup Hutan Kampus Visitor Counter
echo ============================================================
echo   SETUP PERTAMA KALI - Hutan Kampus Visitor Counter
echo   Butuh internet. Bisa 10-30 menit karena PyTorch GPU besar.
echo ============================================================
echo.
echo === [1/5] Cek Python ===
python --version
if errorlevel 1 (
  echo.
  echo [GAGAL] Python belum terpasang atau belum masuk PATH.
  echo Install Python 3.11 atau 3.12 dan centang "Add python.exe to PATH".
  pause
  exit /b 1
)
echo.
echo === [2/5] Membuat lingkungan venv ===
if not exist venv python -m venv venv
if not exist venv\Scripts\activate.bat (
  echo [GAGAL] venv tidak berhasil dibuat.
  pause
  exit /b 1
)
call venv\Scripts\activate
python -m pip install --upgrade pip
echo.
echo === [3/5] Deteksi GPU NVIDIA dan pasang PyTorch yang sesuai ===
python setup_gpu.py
set GPU_RC=%errorlevel%
echo.
echo === [4/5] Install library lain ===
pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo [GAGAL] Ada library yang gagal di-install. Foto layar ini dan kirim ke Claude.
  pause
  exit /b 1
)
echo.
echo === [5/5] Verifikasi akhir ===
python setup_gpu.py --cek
set FINAL_RC=%errorlevel%
echo.
if "%FINAL_RC%"=="0" goto GPU_OK
if "%FINAL_RC%"=="2" goto CPU_ONLY
goto GPU_FAIL

:GPU_OK
echo ===== SELESAI. GPU siap dipakai. =====
echo Selanjutnya: salin model ke folder models, lalu klik dua kali jalankan.bat
goto END

:CPU_ONLY
echo ===== SELESAI. Tidak ada GPU NVIDIA, aplikasi berjalan di CPU. =====
echo Bila laptop punya GPU NVIDIA, pasang driver terbaru lalu jalankan setup ini lagi.
goto END

:GPU_FAIL
echo ===== SETUP SELESAI, TETAPI GPU BELUM BISA DIPAKAI. =====
echo Aplikasi tetap jalan di CPU. Perbarui driver NVIDIA lalu jalankan setup ini lagi.
echo Foto layar ini dan kirim ke Claude bila masih gagal.

:END
echo.
pause
