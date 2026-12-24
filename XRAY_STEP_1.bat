@echo off
rem Reads file names and settings, then rehearses on the panel that was already opened.
rem It never scores the test panels.
cd /d "%~dp0"
set /p FOLDER=Paste the full path of the folder with the .tar files, then press Enter: 
if not exist .xrayenv py -3.12 -m venv .xrayenv
if not exist .xrayenv python -m venv .xrayenv
.xrayenv\Scripts\python -m pip install -q numpy==2.5.5 scipy==1.18.1 Pillow==13.0.0 h5py==3.16.0
.xrayenv\Scripts\python src\xray_blind.py inventory "%FOLDER%"
.xrayenv\Scripts\python src\xray_blind.py rehearse "%FOLDER%"
echo.
echo Send back results\xray_inventory.json and results\xray_rehearsal.json
pause
