@echo off
chcp 65001 >nul
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python не найден. Установите Python 3.10-3.13 с python.org и поставьте галочку "Add python.exe to PATH".
  pause
  exit /b 1
)
python -m pip install --quiet --disable-pip-version-check panda3d==1.10.16 numpy paho-mqtt
if errorlevel 1 (
  echo Не удалось установить библиотеки. Проверьте интернет.
  pause
  exit /b 1
)
python main.py
if errorlevel 1 pause
