@echo off
cd /d "%~dp0.."
echo Menginstal PyInstaller...
pip install pyinstaller customtkinter pillow openpyxl
echo Membangun aplikasi mandiri .exe...
pyinstaller --noconfirm --onefile --windowed --collect-all customtkinter --name "TollOps_Studio" run_app.py
echo.
echo Selesai! File aplikasi .exe berada di folder dist\TollOps_Studio.exe
pause
