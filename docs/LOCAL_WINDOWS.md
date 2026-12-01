# TRADEVISION AI — inicio local en Windows

## Requisitos
- Windows 10/11
- Python 3.12 x64 y Python Launcher agregado al PATH
- Conexión a internet para consultar Yahoo Finance mediante REST (sin yfinance) y Binance

## Abrir el programa
1. Clona/descarga el repositorio y cambia a la rama `integration/audit-six-open-source-engines`.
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
- Diario local de observaciones paper en `data/paper_ledger.json`.
- Explicación opcional con Ollama y Qwen3 4B.

## Ollama (opcional)
En otra terminal:
```powershell
ollama serve
ollama run qwen3:4b
```
Si Ollama no está activo, el resto del dashboard sigue funcionando.

## Limitaciones
- El diario registra observaciones, no una cartera con órdenes/posiciones completas.
- Esta interfaz local no tiene todavía login ni sincroniza el diario con Supabase.
- El backtest es una estrategia de referencia simplificada, no un resultado validado para operar.
- No hay conexión a brokers ni trading real.
