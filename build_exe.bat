@echo off
setlocal
cd /d "%~dp0"
title Build HutanKampusVisitor.exe
echo ============================================================
echo   BUILD .EXE - Hutan Kampus Visitor Counter
echo   Log lengkap tersimpan di: build_log.txt
echo ============================================================

REM --- aktifkan venv bila ada
if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
) else (
    echo [PERINGATAN] Folder venv tidak ditemukan. Jalankan setup_pertama_kali.bat dulu.
)

echo.
echo Python yang dipakai:
python --version
python -c "import sys; print(sys.executable)"
if errorlevel 1 goto gagal_python

echo.
echo === [1/3] Memasang PyInstaller ===
python -m pip install --upgrade pyinstaller yt-dlp
if errorlevel 1 goto gagal_pip

set ICON=
if exist assets\icon.ico set ICON=--icon assets\icon.ico

if exist dist\HutanKampusVisitor rmdir /s /q dist\HutanKampusVisitor

echo.
echo === [2/3] Menjalankan PyInstaller (bisa 5-20 menit, mohon tunggu) ===
python -m PyInstaller --noconfirm --clean --onedir --windowed --name HutanKampusVisitor %ICON% ^
  --collect-all ultralytics --collect-all pyqtgraph --collect-all yt_dlp main.py 2>&1 | powershell -NoProfile -Command "$input | Tee-Object -FilePath build_log.txt"

REM --- cek hasil: .exe harus benar-benar ada
if not exist dist\HutanKampusVisitor\HutanKampusVisitor.exe goto gagal_build

echo.
echo === [3/3] Menyalin models, assets, config ===
xcopy /E /I /Y models dist\HutanKampusVisitor\models
xcopy /E /I /Y assets dist\HutanKampusVisitor\assets
copy /Y config.json dist\HutanKampusVisitor\config.json

echo.
echo ============================================================
echo   BERHASIL. Jalankan:
echo   dist\HutanKampusVisitor\HutanKampusVisitor.exe
echo ============================================================
pause
exit /b 0

:gagal_python
echo.
echo [GAGAL] Python tidak bisa dijalankan. Pastikan setup_pertama_kali.bat sudah selesai.
pause
exit /b 1

:gagal_pip
echo.
echo [GAGAL] Tidak bisa memasang PyInstaller. Cek koneksi internet lalu coba lagi.
pause
exit /b 1

:gagal_build
echo.
echo ============================================================
echo   [GAGAL] PyInstaller tidak menghasilkan HutanKampusVisitor.exe
echo   Lihat 20 baris terakhir di atas, atau buka build_log.txt,
echo   lalu kirim teks error-nya.
echo ============================================================
pause
exit /b 1
