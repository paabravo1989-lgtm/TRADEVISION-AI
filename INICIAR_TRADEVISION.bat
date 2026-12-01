@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python no esta instalado o no esta disponible en PATH.
  echo Instala Python 3.11 o superior desde https://www.python.org/downloads/windows/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creando entorno virtual...
  py -3 -m venv .venv
  if errorlevel 1 goto error
)
echo [2/3] Instalando dependencias...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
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
