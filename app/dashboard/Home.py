from __future__ import annotations

import math
import os
import pandas as pd
import streamlit as st

from app.backtesting.simulator import backtest_ema
from app.backtesting.futures import backtest_futures_signals
from app.engine.indicators import add_indicators
from app.engine.signals import generate_signal
from app.market_data.providers import fetch_crypto_data, fetch_stock_data
from app.paper.ledger import PaperLedger
from app.paper.trades import PaperTradeBook, PaperTradeError

st.set_page_config(page_title="TRADEVISION AI", page_icon="📈", layout="wide")
st.title("TRADEVISION AI")
st.caption("Investment Intelligence · Acciones · ETF · Cripto · Derivados · Backtesting · Paper trading")
st.warning("Entorno experimental de investigación. Solo simulación: no conecta brokers ni envía órdenes reales. Los datos pueden tener retraso.")

STOCKS = ["SPY", "QQQ", "DIA", "IWM", "AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META", "AMD"]
CRYPTOS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "XRP/USDT", "BNB/USDT", "ADA/USDT", "DOGE/USDT", "LINK/USDT"]
PAPER = PaperTradeBook()


@st.cache_data(ttl=180, show_spinner=False)
def load_market_data(market: str, symbol: str, timeframe: str):
    if market == "Criptomonedas":
        return fetch_crypto_data(symbol=symbol, timeframe=timeframe, limit=1000)
    if timeframe == "1h":
        return fetch_stock_data(symbol=symbol, period="1y", interval="1h")
    return fetch_stock_data(symbol=symbol, period="2y", interval="1d")


def money(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if not math.isfinite(number) else f"{number:,.2f}"


with st.sidebar:
    st.header("Mercado")
    market = st.selectbox("Clase de activo", ["Acciones / ETF", "Criptomonedas"])
    symbol = st.selectbox("Instrumento", STOCKS if market == "Acciones / ETF" else CRYPTOS)
    timeframes = ["1h", "1d"] if market == "Acciones / ETF" else ["1h", "4h", "1d"]
    timeframe = st.selectbox("Temporalidad", timeframes)
    if st.button("Actualizar datos", use_container_width=True):
        load_market_data.clear()
        st.rerun()
    st.divider()
    st.caption("Yahoo Finance: acciones/ETF. Binance público: cripto. No se requieren claves para precios públicos.")

try:
    with st.spinner(f"Descargando y analizando {symbol} · {timeframe}…"):
        candles = load_market_data(market, symbol, timeframe)
        if candles is None or candles.empty:
            raise ValueError("El proveedor no devolvió velas.")
        enriched = add_indicators(candles).dropna()
        if len(enriched) < 3:
            raise ValueError("Histórico insuficiente para calcular indicadores.")
        latest = enriched.iloc[-1]
        signal = generate_signal(candles, symbol, timeframe)
except Exception as exc:
    st.error(f"No fue posible obtener o analizar los datos: {exc}")
    st.info("No se inventaron precios ni señales. Comprueba la conexión, el instrumento y la disponibilidad del proveedor; después vuelve a actualizar.")
    st.stop()

price = float(latest["close"])
previous = float(enriched["close"].iloc[-2])
change_pct = ((price / previous) - 1) * 100 if previous else 0.0

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Último precio", f"{price:,.4f}", f"{change_pct:+.2f}%")
m2.metric("Señal técnica", signal.side.value)
m3.metric("Reglas confirmadas", f"{signal.confidence * 100:.0f}%")
m4.metric("RSI (14)", f"{float(latest['rsi']):.1f}")
m5.metric("Velas disponibles", f"{len(enriched):,}")

tabs = st.tabs(["📊 Mercado e inteligencia", "🧪 Backtesting", "🧾 Paper trading", "📚 Derivados", "🗂️ Diario"])

with tabs[0]:
    left, right = st.columns([1.6, 1])
    with left:
        st.subheader(f"{symbol} · {timeframe}")
        chart = enriched[["close", "ema50", "ema200"]].tail(300).rename(
            columns={"close": "Precio", "ema50": "EMA 50", "ema200": "EMA 200"}
        )
        st.line_chart(chart, height=390)
    with right:
        st.subheader("Lectura del mercado")
        if signal.side.value == "LONG":
            st.success("LONG · Se cumplieron todas las condiciones de la regla.")
        elif signal.side.value == "SHORT":
            st.error("SHORT · Se cumplieron todas las condiciones de la regla.")
        else:
            st.info("WAIT · No hay confirmación completa. No abrir una operación.")
        st.write(f"**Tendencia:** {'Alcista' if latest['ema50'] > latest['ema200'] else 'Bajista'}")
        for reason in signal.reasons:
            st.write(f"• {reason}")
        st.caption(f"Última vela recibida: {enriched.index[-1]}")
    st.subheader("Indicadores técnicos")
    cols = st.columns(7)
    fields = [
        ("EMA 50", latest["ema50"]), ("EMA 200", latest["ema200"]),
        ("RSI", latest["rsi"]), ("MACD", latest["macd"]),
        ("ADX", latest["adx"]), ("ATR", latest["atr"]),
        ("Volumen relativo", latest["relative_volume"]),
    ]
    for col, (label, value) in zip(cols, fields):
        col.metric(label, f"{float(value):,.4f}" if pd.notna(value) else "—")
    st.caption("Las reglas son deterministas y explicables. La confianza es proporción de reglas cumplidas, no una probabilidad calibrada.")
    with st.expander("Explicación local con Ollama (opcional)"):
        if st.button("Explicar esta lectura con Qwen3 4B"):
            try:
                from app.ai.ollama import explain_with_ollama
                payload = {
                    "symbol": symbol, "timeframe": timeframe, "side": signal.side.value,
                    "confidence": signal.confidence, "reasons": signal.reasons, "features": signal.features,
                }
                st.write(explain_with_ollama(payload))
            except Exception as exc:
                st.error(f"Ollama no está disponible: {exc}")

with tabs[1]:
    st.subheader("Backtesting histórico")
    st.write("La estrategia EMA 50/200 es una referencia long-only; las decisiones se ejecutan en la apertura de la vela siguiente.")
    a, b, c = st.columns(3)
    initial_cash = a.number_input("Capital inicial", min_value=100.0, value=10000.0, step=500.0)
    fee_pct = b.number_input("Comisión (%)", min_value=0.0, max_value=2.0, value=0.10, step=0.01)
    slip_pct = c.number_input("Slippage (%)", min_value=0.0, max_value=2.0, value=0.05, step=0.01)
    if st.button("Ejecutar backtest EMA", type="primary"):
        try:
            result = backtest_ema(candles, initial_cash=initial_cash, fee_rate=fee_pct/100, slippage=slip_pct/100)
            x, y, z, w = st.columns(4)
            x.metric("Operaciones cerradas", result["trades"])
            y.metric("Rendimiento", f"{result['return_pct']:+.2f}%")
            z.metric("Capital final", money(result["final_equity"]))
            w.metric("Drawdown máximo", f"{result['max_drawdown_pct']:.2f}%")
            st.caption("Backtest simplificado: no incluye impuestos, dividendos ni todos los costes específicos del mercado.")
        except Exception as exc:
            st.error(f"Backtest fallido: {exc}")

    st.divider()
    st.subheader("Simulación de futuros lineales")
    st.caption("Usa reglas históricas EMA/RSI/MACD/volumen/ADX. Se ejecuta en la apertura siguiente. Si stop y objetivo tocan la misma vela, se asume stop primero.")
    if market != "Criptomonedas":
        st.info("Selecciona un criptoactivo para habilitar este simulador. No se habilita futuros sobre acciones en esta versión.")
    else:
        fc1, fc2, fc3 = st.columns(3)
        fut_capital = fc1.number_input("Capital futuros", min_value=100.0, value=10000.0, step=500.0)
        fut_risk_pct = fc2.select_slider("Riesgo por operación", options=[0.25, 0.5, 0.75, 1.0], value=1.0, format_func=lambda x: f"{x:.2f}%")
        fut_leverage = fc3.select_slider("Apalancamiento", options=[1, 2, 3, 4, 5], value=2, format_func=lambda x: f"{x}x")
        if st.button("Ejecutar simulación de futuros"):
            try:
                sim = enriched.copy()
                long_rule = (
                    (sim["ema50"] > sim["ema200"]) & (sim["rsi"] > 50) & (sim["rsi"] < 70)
                    & (sim["macd"] > sim["macd_signal"])
                    & (sim["relative_volume"] > 1.5) & (sim["adx"] > 25)
                )
                short_rule = (
                    (sim["ema50"] < sim["ema200"]) & (sim["rsi"] > 30) & (sim["rsi"] < 50)
                    & (sim["macd"] < sim["macd_signal"])
                    & (sim["relative_volume"] > 1.5) & (sim["adx"] > 25)
                )
                sim["signal"] = "WAIT"
                sim.loc[long_rule, "signal"] = "LONG"
                sim.loc[short_rule, "signal"] = "SHORT"
                sim["funding_rate"] = 0.0
                fut = backtest_futures_signals(
                    sim, initial_equity=fut_capital, risk_fraction=fut_risk_pct/100,
                    leverage=float(fut_leverage), max_leverage=5.0,
                    fee_rate=0.0005, slippage=0.0003,
                )
                p, q, r, s = st.columns(4)
                p.metric("Operaciones", fut["trade_count"])
                q.metric("Rendimiento neto", f"{fut['net_return_pct']:+.2f}%")
                r.metric("Capital final", money(fut["final_equity"]))
                s.metric("Ganancia/Pérdida neta", money(fut["final_equity"]-fut_capital))
                if fut["trades"]:
                    st.dataframe(pd.DataFrame(fut["trades"]), use_container_width=True, hide_index=True)
                st.warning("Esta simulación usa funding = 0 por falta de una serie histórica sincronizada. La liquidación es un proxy; los resultados no son una estimación fiable de una cuenta real.")
            except Exception as exc:
                st.error(f"Simulación de futuros fallida: {exc}")

with tabs[2]:
    st.subheader("Libro persistente de operaciones simuladas")
    st.caption("SQLite local. Riesgo máximo 1% del capital de referencia por operación. No envía órdenes y no cierra operaciones automáticamente.")
    default_side = signal.side.value if signal.side.value in ("LONG", "SHORT") else "LONG"
    p1, p2, p3 = st.columns(3)
    p_symbol = p1.text_input("Activo para paper", value=symbol, key="paper_symbol")
    p_tf = p2.selectbox("Temporalidad paper", ["1h", "4h", "1d"], index=0 if timeframe == "1h" else (1 if timeframe == "4h" else 2))
    p_side = p3.selectbox("Dirección paper", ["LONG", "SHORT"], index=0 if default_side == "LONG" else 1)
    entry_default = price
    stop_default = max(price - 1.5*float(latest["atr"]), price*0.001) if p_side == "LONG" else price + 1.5*float(latest["atr"])
    target_default = price + 2.5*float(latest["atr"]) if p_side == "LONG" else max(price - 2.5*float(latest["atr"]), price*0.001)
    p4, p5, p6, p7 = st.columns(4)
    entry_value = p4.number_input("Precio de entrada", min_value=0.00000001, value=float(entry_default), format="%.8f")
    stop_value = p5.number_input("Stop loss", min_value=0.00000001, value=float(stop_default), format="%.8f")
    target_value = p6.number_input("Take profit", min_value=0.00000001, value=float(target_default), format="%.8f")
    equity_value = p7.number_input("Capital de referencia", min_value=100.0, value=10000.0, step=500.0)
    risk_pct = st.select_slider("Riesgo por operación (%)", options=[0.25, 0.50, 0.75, 1.00], value=1.00)
    cfee, cslip = st.columns(2)
    paper_fee = cfee.number_input("Comisión estimada por lado (%)", min_value=0.0, max_value=1.0, value=0.10, step=0.01) / 100
    paper_slippage = cslip.number_input("Slippage por lado (%)", min_value=0.0, max_value=1.0, value=0.05, step=0.01) / 100
    if st.button("Abrir operación paper", type="primary"):
        try:
            opened = PAPER.open_position(
                p_symbol, p_tf, p_side, entry_value, stop_value, target_value,
                equity=equity_value, risk_fraction=risk_pct/100,
                fee_rate=paper_fee, slippage=paper_slippage,
            )
            st.success(
                f"Operación #{opened['id']} abierta. Cantidad: {opened['quantity']:.8f} · "
                f"Riesgo aproximado: {opened['risk_cash']:.2f}"
            )
        except (PaperTradeError, ValueError) as exc:
            st.error(str(exc))

    metrics = PAPER.metrics()
    a, b, c, d, e = st.columns(5)
    a.metric("Abiertas", metrics["open"])
    b.metric("Cerradas", metrics["closed"])
    c.metric("Win rate", "—" if metrics["win_rate_pct"] is None else f"{metrics['win_rate_pct']:.1f}%")
    d.metric("P&L neto", money(metrics["net_pnl"]))
    pf = metrics["profit_factor"]
    e.metric("Profit factor", "—" if pf is None else ("∞" if math.isinf(pf) else f"{pf:.2f}"))

    st.markdown("**Posiciones abiertas**")
    open_positions = PAPER.positions("OPEN")
    if open_positions:
        st.dataframe(pd.DataFrame(open_positions), use_container_width=True, hide_index=True)
        for position in open_positions:
            with st.expander(f"Cerrar operación #{position['id']} · {position['symbol']} · {position['side']}"):
                default_close = price if position["symbol"] == symbol else float(position["entry"])
                close_price = st.number_input(
                    "Precio de cierre simulado", min_value=0.00000001, value=float(default_close),
                    format="%.8f", key=f"paper_close_price_{position['id']}"
                )
                if st.button("Confirmar cierre paper", key=f"paper_close_{position['id']}"):
                    try:
                        closed = PAPER.close_manually(position["id"], close_price,
                                                       fee_rate=paper_fee, slippage=paper_slippage)
                        st.success(f"Operación cerrada. P&L neto: {closed['pnl']:.2f}")
                        st.rerun()
                    except PaperTradeError as exc:
                        st.error(str(exc))
    else:
        st.info("No hay posiciones abiertas.")
    st.markdown("**Historial cerrado**")
    closed_positions = PAPER.positions("CLOSED")
    if closed_positions:
        st.dataframe(pd.DataFrame(closed_positions), use_container_width=True, hide_index=True)
    else:
        st.info("Todavía no hay operaciones cerradas.")

with tabs[3]:
    st.subheader("Inteligencia de derivados")
    st.caption("CoinMarketCap Pro · captura manual · snapshots SQLite. Los datos no generan señales direccionales por sí solos.")
    api_key_present = bool(os.getenv("CMC_PRO_API_KEY"))
    if not api_key_present:
        st.warning("CMC_PRO_API_KEY no está configurada. El resto del programa funciona sin esta clave; no se inventarán datos de derivados.")
    selected = st.multiselect("Activos a consultar", ["BTC", "ETH", "BNB", "SOL", "XRP"], default=["BTC", "ETH"])
    if st.button("Actualizar snapshots de derivados", disabled=(not api_key_present or not selected)):
        try:
            from tradevision_derivatives.config import Settings
            from tradevision_derivatives.service import DerivativesService
            service = DerivativesService(Settings())
            results = [service.refresh_symbol(item) for item in selected]
            st.success("Captura completada: " + ", ".join(f"{item['symbol']}: {item['saved']} contratos" for item in results))
        except Exception as exc:
            st.error(f"Falló la consulta de CoinMarketCap: {exc}")
    try:
        from tradevision_derivatives.config import Settings
        from tradevision_derivatives.storage import SnapshotStore
        snapshots = SnapshotStore(Settings().database).latest(limit=500)
        if snapshots:
            frame = pd.DataFrame(snapshots).drop(columns=["raw_json"], errors="ignore")
            st.dataframe(frame, use_container_width=True, hide_index=True)
            st.caption("Cada fila es una captura. No se comparan contratos heterogéneos ni se calcula funding promedio sin normalizar unidades e intervalos.")
        else:
            st.info("No existen snapshots. Configura CMC_PRO_API_KEY y pulsa Actualizar snapshots.")
    except Exception as exc:
        st.error(f"No se pudo abrir el almacenamiento de derivados: {exc}")

with tabs[4]:
    st.subheader("Diario de investigación")
    st.write("Este diario conserva observaciones de señales. Las posiciones reales de simulación se consultan en Paper trading.")
    if st.button("Registrar observación de señal actual"):
        PaperLedger().record({
            "event_type": "signal_observation", "market": market, "symbol": symbol,
            "timeframe": timeframe, "side": signal.side.value, "observed_price": price,
            "confidence": signal.confidence, "reasons": signal.reasons, "features": signal.features,
        })
        st.success("Observación registrada en el diario local.")
    events = PaperLedger().all()
    if events:
        st.dataframe(pd.DataFrame(events[::-1]), use_container_width=True, hide_index=True)
    else:
        st.info("Todavía no hay observaciones registradas.")

st.divider()
st.caption("TRADEVISION AI · Paper only · Datos sujetos a disponibilidad · Ningún módulo garantiza resultados.")
