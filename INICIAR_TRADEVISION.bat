@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo       TRADEVISION AI - WINDOWS
echo ==========================================
echo.
if /I not "%CD%"=="C:\TVAI" (
  echo AVISO: Se recomienda instalar en C:\TVAI para evitar rutas largas.
  echo Copia esta carpeta completa a C:\TVAI y ejecuta el BAT desde alli.
  echo.
)
where py >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python Launcher no esta instalado.
  echo Instala Python 3.12 x64 desde https://www.python.org/downloads/release/python-31210/
  pause
  exit /b 1
)
py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo ERROR: Se requiere Python 3.12 x64.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creando entorno virtual...
  py -3.12 -m venv .venv
  if errorlevel 1 goto error
)
echo [2/3] Instalando dependencias compatibles...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto error
".venv\Scripts\python.exe" -m pip install --no-cache-dir --only-binary=:all: -r requirements-local.txt
if errorlevel 1 goto error
echo [3/3] Iniciando TRADEVISION AI...
".venv\Scripts\python.exe" -m streamlit run app\dashboard\Home.py
if errorlevel 1 goto error
exit /b 0
:error
echo.
echo No se pudo iniciar TRADEVISION AI.
echo Si la instalacion fallo, elimina .venv y vuelve a ejecutar desde C:\TVAI.
pause
exit /b 1
