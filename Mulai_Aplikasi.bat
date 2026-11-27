@echo off
cd /d "%~dp0"
python run_app.py
if %errorlevel% neq 0 (
    echo.
    echo Gagal membuka aplikasi. Pastikan Python 3 sudah terinstal di sistem Anda.
    pause
)
