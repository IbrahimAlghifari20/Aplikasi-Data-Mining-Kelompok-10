@echo off
setlocal
REM Peluncur satu klik (Windows): buat venv, pasang dependensi, jalankan aplikasi.
cd /d "%~dp0"

if exist ".venv\Scripts\activate.bat" goto :activate

echo [1/3] Membuat virtual environment...
py -3.13 -m venv .venv 2>nul
if exist ".venv\Scripts\activate.bat" goto :activate
python -m venv .venv
if exist ".venv\Scripts\activate.bat" goto :activate
echo.
echo Python tidak ditemukan. Pasang Python 3.10+ dulu dari python.org
echo (centang "Add python.exe to PATH" saat instalasi).
pause
exit /b 1

:activate
call ".venv\Scripts\activate.bat"
echo [2/3] Memasang dependensi (pertama kali bisa beberapa menit)...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Pemasangan dependensi gagal. Salin pesan error di atas dan kirim ke asisten.
  pause
  exit /b 1
)

echo [3/3] Menjalankan aplikasi...
python main.py
if errorlevel 1 (
  echo.
  echo Aplikasi berhenti dengan error. Lihat pesan di atas.
)
pause
