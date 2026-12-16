# TRADEVISION AI — inicio local en Windows

## Requisitos
- Windows 10/11
- Python 3.12 x64 y Python Launcher agregado al PATH
- Conexión a internet para consultar Yahoo Finance mediante REST (sin yfinance) y Binance

## Abrir el programa
1. Clona/descarga el repositorio y cambia a la rama `integration/unified-tradevision-v1`.
2. Haz doble clic en `INICIAR_TRADEVISION.bat`.
3. El primer inicio crea `.venv` con Python 3.12 e instala solo las dependencias necesarias para abrir el dashboard; puede tardar varios minutos.
4. Streamlit abrirá el navegador en `http://localhost:8501`.

## Ejecución manual
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-local.txt
python -m streamlit run app/dashboard/Home.py
```

## Funciones de esta primera interfaz
- Acciones y ETF con Yahoo Finance.
- Criptoactivos con datos públicos de API REST pública de Binance (sin CCXT).
- Gráfica de cierre, EMA 50 y EMA 200.
- Señal LONG/SHORT/WAIT basada en reglas técnicas.
- Backtest EMA 50/200 long-only con comisión y deslizamiento configurables.
- Libro paper SQLite con entrada LONG/SHORT, stop loss, take profit, riesgo máximo del 1%, registro de comisiones, P&L y motivo de salida.
- Monitor automático de todas las posiciones cada 30 segundos mientras el dashboard permanece abierto; procesa velas cerradas en orden y recupera las velas posteriores a la última revisión guardada.
- Velas cripto reales de Binance en 15m, 1h, 4h y 1d. Acciones/ETF usan Yahoo Finance en 15m (ventana móvil de 60 días), 1h y 1d.
- Explicación opcional con Ollama y Qwen3 4B.

## Ollama (opcional)
En otra terminal:
```powershell
ollama serve
ollama run qwen3:4b
```
Si Ollama no está activo, el resto del dashboard sigue funcionando.

## Limitaciones
- El monitor no funciona cuando el dashboard está cerrado; no es un servicio de ejecución permanente.
- Yahoo Finance limita el histórico intradía de 15m a una ventana móvil de 60 días; Binance proporciona 15m para cripto.
- El monitor automático funciona mientras el dashboard permanece abierto; no es un servicio de Windows independiente.
- No hay conexión a brokers ni trading real.
- Esta interfaz local no tiene todavía login ni sincroniza el diario con Supabase.
- El backtest es una estrategia de referencia simplificada, no un resultado validado para operar.
