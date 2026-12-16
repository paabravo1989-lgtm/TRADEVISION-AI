@echo off
setlocal
cd /d "%~dp0"
title TradeVision AI - Servidor local
echo ========================================
echo          TRADEVISION AI
echo       PAPER TRADING - LOCAL
echo ========================================
echo.
if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Creando entorno Python 3.12...
  py -3.12 -m venv .venv
  if errorlevel 1 goto error
)
echo [2/4] Instalando/verificando dependencias...
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error
echo [3/4] Iniciando servidor solo en este equipo (127.0.0.1)...
start "TradeVision AI" http://127.0.0.1:8765
echo [4/4] Servidor activo. Esta ventana muestra los registros.
echo Para detenerlo, presiona CTRL+C.
.venv\Scripts\python.exe -m uvicorn tradevision_app:app --host 127.0.0.1 --port 8765
goto end
:error
echo.
echo ERROR: No se pudo iniciar TradeVision. Revisa el mensaje anterior.
pause
:end
endlocal
