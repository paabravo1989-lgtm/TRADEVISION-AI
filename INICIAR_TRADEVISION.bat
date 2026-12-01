@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python Launcher no esta instalado.
  echo Instala Python 3.12 x64 desde https://www.python.org/downloads/release/python-31210/
  pause
  exit /b 1
)
py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo ERROR: Se requiere Python 3.12 x64 para este entorno.
  echo Puedes instalarlo junto con otras versiones de Python.
  echo Descarga: https://www.python.org/downloads/release/python-31210/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creando entorno virtual con Python 3.12...
  py -3.12 -m venv .venv
  if errorlevel 1 goto error
)
echo [2/3] Instalando dependencias del dashboard...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m pip install -r requirements-local.txt
if errorlevel 1 goto error
echo [3/3] Iniciando TRADEVISION AI...
".venv\Scripts\python.exe" -m streamlit run app\dashboard\Home.py
if errorlevel 1 goto error
exit /b 0
:error
echo.
echo No se pudo iniciar TRADEVISION AI. Revisa el error anterior.
pause
exit /b 1
