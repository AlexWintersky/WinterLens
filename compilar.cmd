@echo off
cd /d "%~dp0"
python -m PyInstaller --noconfirm --windowed --onefile --noupx --name WinterLens --icon lens.ico --add-data "lens.ico;." --distpath . winterlens.py
if errorlevel 1 pause
