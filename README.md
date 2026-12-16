# TRADEVISION AI

Plataforma independiente de inteligencia de mercado, análisis cuantitativo, backtesting y paper trading para acciones, ETFs y criptoactivos.

> Estado: MVP experimental en desarrollo. Solo simulación; no conecta brokers ni envía órdenes reales.

## Arquitectura actual

- **Market data:** adaptadores iniciales Yahoo Finance y API REST pública de Binance (sin CCXT en el dashboard Windows), con normalización OHLCV.
- **Technical engine:** EMA 50/200, RSI, MACD, volumen relativo, ADX y ATR.
- **Signal engine:** LONG, SHORT, WAIT con reglas explícitas.
- **ML:** XGBoost baseline, LightGBM opcional, etiquetas futuras LONG/SHORT/WAIT y evaluación walk-forward con purga temporal.
- **Adaptive intelligence:** registro versionado de estrategias, monitor de degradación, generador acotado de challengers y evaluación Champion-vs-Challenger. La promoción requiere aprobación humana.
- **Risk engine:** tamaño de posición basado en riesgo monetario y límite de pérdida diaria.
- **Backtesting:** baseline EMA long-only y simulador experimental de futuros lineales con entrada a siguiente apertura, sizing por riesgo, apalancamiento limitado, comisiones, slippage, funding explícito, stops/targets y proxy de liquidación; métricas de win rate, Profit Factor, expectativa, Sharpe, Sortino y drawdown.
- **AI assistant:** Ollama local (Qwen3 4B) para explicación; nunca autoriza ni ejecuta operaciones.
- **Paper trading:** libro SQLite unificado, sizing con riesgo máximo del 1%, monitor OHLC, cierres STOP/TARGET/MANUAL, gaps conservadores y métricas reproducibles. No conecta a brokers ni envía órdenes reales.
- **Persistence:** RPC autenticado para guardar backtests y operaciones en una transacción; el propietario se deriva de `auth.uid()` y las políticas RLS aíslan datos por usuario.
- **Dashboard/API:** Streamlit y FastAPI iniciales.

## Inicio local en Windows

Requiere Python 3.12 x64 y conexión a internet. Descarga la rama `integration/unified-tradevision-v1` y ejecuta `INICIAR_TRADEVISION.bat` con doble clic. El lanzador crea el entorno virtual, instala las dependencias ligeras del dashboard y abre el programa en `http://localhost:8501`.

Guía completa: [docs/LOCAL_WINDOWS.md](docs/LOCAL_WINDOWS.md).

Ejecución manual:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-local.txt
python -m streamlit run app/dashboard/Home.py
```

La interfaz incluye acciones/ETF y criptomonedas, gráficas e indicadores, señales LONG/SHORT/WAIT, backtest EMA, diario de señales y libro paper SQLite. El monitor de posiciones revisa todas las operaciones cada 30 segundos mientras el dashboard permanece abierto. Binance ofrece velas completas de 15m/1h/4h/1d para cripto; Yahoo Finance ofrece 1h/1d para acciones y ETF en este adaptador.

## Paper trading y monitor

- Cada posición conserva símbolo, activo, temporalidad, dirección, entrada, stop, objetivo, cantidad, riesgo, comisiones, precio de salida, P&L neto y motivo de cierre.
- El riesgo por operación no puede superar 1% del equity simulado y se admiten hasta cinco operaciones abiertas.
- El monitor consulta todas las posiciones cada 30 segundos mientras el dashboard está abierto. No es un servicio autónomo y no monitorea cuando la aplicación está cerrada.
- En una vela que alcanza stop y objetivo, se considera primero el stop. Los gaps se ejecutan desde la apertura observada con slippage adverso.
- Binance excluye la vela todavía abierta; 15m está habilitado para cripto. Yahoo Finance permanece en 1h/1d.

## Entrenamiento y validación

Las etiquetas actuales comparan cierre actual con cierre futuro a un horizonte configurable y descuentan costos/umbral teórico. Son etiquetas de investigación, no resultados de una estrategia ejecutable. El walk-forward usa ventanas cronológicas y una purga de horizonte entre entrenamiento y prueba.

Antes de considerar cualquier resultado, falta:
- Validar la alineación entre momento de decisión y precio real de entrada (siguiente apertura).
- Sustituir el proxy de liquidación por reglas específicas del exchange/contrato, funding real por timestamp, maker/taker y slippage variable.
- Medir PnL de operaciones simuladas, expectativa, Sharpe/Sortino, drawdown y estabilidad por activo/régimen.
- Añadir pruebas de integración y ejecutar CI en GitHub Actions.
- Revisar calibración de probabilidades, desbalance de clases y umbrales de decisión.
- Integrar el módulo adaptativo al ledger/API; hoy los componentes adaptativos son módulos aislados, aún no un ciclo automático de extremo a extremo.
- Validar la persistencia con una sesión autenticada real y un resultado LEAN real; la prueba automatizada actual usa una sesión HTTP simulada.

## Principios

1. No prometer rentabilidad ni 3% diario.
2. No habilitar trading real en el MVP.
3. No permitir que el aprendizaje cambie los límites de riesgo (máximo 1% por operación y 5x de apalancamiento).
4. Ninguna estrategia challenger se promociona sin aprobación humana.
3. Medir rendimiento neto de costos y drawdown.
4. Separar entrenamiento, validación y prueba cronológicamente.
5. No utilizar datos futuros en features.
6. Mantener este repositorio independiente de SAP, CONIA y ToroBRAVO.

## Seguridad

Este proyecto es software experimental y educativo, no asesoría financiera. Los resultados históricos no garantizan resultados futuros. Los futuros y el apalancamiento pueden producir pérdidas superiores a las esperadas. Mantener paper trading hasta completar validación independiente.


## Supabase API authentication

The FastAPI service validates each bearer token against the Supabase Auth
`/auth/v1/user` endpoint before exposing `GET /auth/me` and
`POST /backtests/persist`. The persistence adapter forwards the same user JWT
to the database RPC, where RLS and `auth.uid()` enforce ownership.

Configure the API process with the values from the dedicated TRADEVISION-AI
Supabase project (Settings → API Keys):

```dotenv
SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
SUPABASE_ANON_KEY=YOUR_PUBLISHABLE_OR_ANON_KEY
SUPABASE_AUTH_TIMEOUT_SECONDS=10
SUPABASE_PERSISTENCE_TIMEOUT_SECONDS=30
```

Use a publishable key (or legacy anon key) plus the signed-in user's access
token. Never use the service-role/secret key in the browser, desktop client,
or this user-facing API. No Supabase credentials are committed to the repo.
