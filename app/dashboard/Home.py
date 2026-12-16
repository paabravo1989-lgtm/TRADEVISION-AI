from __future__ import annotations

import os
from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from app.backtesting.simulator import backtest_ema
from app.engine.indicators import add_indicators
from app.engine.signals import generate_signal
from app.market_data.providers import fetch_crypto_data, fetch_stock_data
from app.paper.ledger import PaperLedger
from app.paper.tradebook import PaperTradeBook

st.set_page_config(page_title="TRADEVISION AI", page_icon="📈", layout="wide")

# Visual system
st.markdown("""
<style>
:root { color-scheme: dark; }
[data-testid="stAppViewContainer"] { background: #080e19; color: #edf4ff; }
[data-testid="stSidebar"] { background: #0c1524; }
.block-container { padding-top: 1.3rem; max-width: 1600px; }
[data-testid="stMetric"] { background: #101a2b; border: 1px solid #23344d; padding: 14px; border-radius: 10px; }
[data-testid="stVerticalBlockBorderWrapper"] { border-color: #23344d; }
h1, h2, h3 { letter-spacing: -.02em; }
.tv-muted { color: #91a4c0; font-size: .86rem; }
.tv-pill { display: inline-block; padding: 5px 10px; border: 1px solid #23664f; border-radius: 20px; color: #32d49a; font-size: .72rem; letter-spacing: .06em; }
div[data-testid="stDataFrame"] { border: 1px solid #23344d; border-radius: 9px; }
</style>
""", unsafe_allow_html=True)

STOCKS = ["SPY", "QQQ", "DIA", "IWM", "AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META", "AMD"]
CRYPTOS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "XRP/USDT", "BNB/USDT", "ADA/USDT", "DOGE/USDT"]
INITIAL_EQUITY = float(os.getenv("TV_PAPER_INITIAL_EQUITY", "10000"))
PAPER_BOOK = PaperTradeBook(initial_equity=INITIAL_EQUITY)

@st.cache_data(ttl=20, show_spinner=False)
def load_market_data(market: str, symbol: str, timeframe: str) -> pd.DataFrame:
    if market == "Criptomonedas":
        return fetch_crypto_data(symbol=symbol, timeframe=timeframe, limit=1000)
    if timeframe == "15m":
        return fetch_stock_data(symbol=symbol, period="60d", interval="15m")
    if timeframe == "1h":
        return fetch_stock_data(symbol=symbol, period="1y", interval="1h")
    return fetch_stock_data(symbol=symbol, period="2y", interval="1d")

@st.cache_data(ttl=300, show_spinner=False)
def scan_watchlist(market: str) -> list[dict]:
    symbols = STOCKS if market == "Acciones / ETF" else CRYPTOS
    rows = []
    for symbol in symbols:
        try:
            if market == "Criptomonedas":
                bars = load_market_data("Criptomonedas", symbol, "1h")
                timeframe = "1h"
            else:
                bars = load_market_data("Acciones / ETF", symbol, "1d")
                timeframe = "1d"
            enriched = add_indicators(bars).dropna()
            if len(enriched) < 2:
                raise ValueError("Histórico insuficiente para calcular indicadores.")
            sig = generate_signal(bars, symbol, timeframe)
            last = enriched.iloc[-1]
            previous = float(enriched["close"].iloc[-2])
            rows.append({
                "Activo": symbol,
                "Precio": float(last["close"]),
                "Cambio %": (float(last["close"]) / previous - 1) * 100 if previous else 0.0,
                "Tendencia": "ALCISTA" if last["ema50"] > last["ema200"] else "BAJISTA",
                "RSI": float(last["rsi"]),
                "ADX": float(last["adx"]),
                "Señal": sig.side.value,
                "Confianza %": sig.confidence * 100,
                "Estado": "OK",
            })
        except Exception as exc:
            rows.append({"Activo": symbol, "Precio": None, "Cambio %": None,
                         "Tendencia": "—", "RSI": None, "ADX": None,
                         "Señal": "SIN DATOS", "Confianza %": None,
                         "Estado": str(exc)[:180]})
    return rows

def safe_float(value, default=0.0):
    try:
        parsed = float(value)
        return parsed if pd.notna(parsed) else default
    except (TypeError, ValueError):
        return default


@st.fragment(run_every="30s")
def monitor_paper_positions():
    """Check every open simulated trade while the dashboard stays open."""
    open_positions = PAPER_BOOK.list_trades("OPEN")
    if not open_positions:
        st.caption("Monitor paper activo · Sin posiciones abiertas.")
        return

    closed_trades = []
    issues = []
    for position in open_positions:
        timeframe = str(position["timeframe"]).lower()
        try:
            last_seen = position.get("last_checked_bar") or position["opened_at"]
            start_ts = pd.Timestamp(last_seen)
            if start_ts.tzinfo is None:
                start_ts = start_ts.tz_localize("UTC")
            if position.get("last_checked_bar"):
                start_ts += pd.Timedelta(milliseconds=1)

            if position["asset_class"] == "CRYPTO":
                bars = fetch_crypto_data(
                    position["symbol"], timeframe, limit=1000,
                    start_time=start_ts, allow_empty=True,
                )
            else:
                if timeframe not in {"15m", "1h", "1d"}:
                    raise ValueError(f"Temporalidad no compatible con acciones/ETF: {timeframe}")
                period = "60d" if timeframe == "15m" else ("1y" if timeframe == "1h" else "2y")
                bars = fetch_stock_data(
                    position["symbol"], period=period, interval=timeframe,
                    start_time=start_ts, allow_empty=True,
                )
            if bars is None or bars.empty:
                continue
            # Replay each completed candle chronologically, so a missed stop
            # during a refresh gap is not hidden by a later price reversal.
            for bar_time, candle in bars.sort_index().iterrows():
                results = PAPER_BOOK.evaluate_bar(
                    symbol=position["symbol"],
                    timeframe=timeframe,
                    open_price=float(candle["open"]),
                    high_price=float(candle["high"]),
                    low_price=float(candle["low"]),
                    close_price=float(candle["close"]),
                    bar_timestamp=bar_time,
                )
                closed_trades.extend(results)
                if results:
                    break
        except Exception as exc:
            issues.append({
                "Activo": position["symbol"],
                "Temporalidad": timeframe,
                "Incidencia": str(exc),
            })

    st.caption(
        f"Monitor automático activo · revisión cada 30 segundos · "
        f"{len(open_positions)} posición(es) comprobadas."
    )
    if closed_trades:
        st.success(f"Se cerraron automáticamente {len(closed_trades)} operación(es).")
        st.dataframe(
            pd.DataFrame(closed_trades)[
                ["id", "symbol", "side", "exit_price", "exit_reason", "pnl", "closed_at"]
            ],
            use_container_width=True,
            hide_index=True,
        )
    remaining = PAPER_BOOK.list_trades("OPEN")
    if remaining:
        st.dataframe(
            pd.DataFrame(remaining)[
                ["id", "symbol", "asset_class", "timeframe", "side", "entry", "stop", "target"]
            ],
            use_container_width=True,
            hide_index=True,
        )
    if issues:
        with st.expander(f"Incidencias del monitor ({len(issues)})"):
            st.dataframe(pd.DataFrame(issues), use_container_width=True, hide_index=True)

# Sidebar
with st.sidebar:
    st.markdown("## 📈 TRADEVISION AI")
    st.caption("INVESTMENT INTELLIGENCE TERMINAL")
    st.markdown('<span class="tv-pill">PAPER TRADING · SIN BROKER</span>', unsafe_allow_html=True)
    st.divider()
    market = st.selectbox("Clase de activo", ["Acciones / ETF", "Criptomonedas"])
    symbol_options = STOCKS if market == "Acciones / ETF" else CRYPTOS
    symbol = st.selectbox("Instrumento", symbol_options, index=STOCKS.index("NVDA") if market == "Acciones / ETF" else 0)
    timeframe_options = ["15m", "1h", "1d"] if market == "Acciones / ETF" else ["15m", "1h", "4h", "1d"]
    timeframe = st.selectbox("Temporalidad", timeframe_options, index=2 if market == "Acciones / ETF" else 1)
    if st.button("↻ Actualizar datos", use_container_width=True):
        load_market_data.clear()
        scan_watchlist.clear()
        st.rerun()
    st.divider()
    st.caption("Acciones/ETF: Yahoo Finance. Cripto: API pública de Binance.")
    st.caption("La app no envía órdenes reales ni necesita claves de broker.")

st.title("Panel de inteligencia de mercado")
st.caption("Datos verificables · análisis técnico explicable · backtesting · operaciones simuladas")
st.markdown('<span class="tv-pill">ENTORNO EXPERIMENTAL · PAPER ONLY</span>', unsafe_allow_html=True)
monitor_paper_positions()

# Load selected market
try:
    with st.spinner(f"Consultando datos de {symbol}..."):
        candles = load_market_data(market, symbol, timeframe)
    if candles is None or candles.empty:
        raise ValueError("El proveedor devolvió un conjunto vacío.")
    enriched = add_indicators(candles).dropna()
    if len(enriched) < 2:
        raise ValueError("No hay suficientes velas válidas después de calcular indicadores.")
    signal = generate_signal(candles, symbol, timeframe)
    latest = enriched.iloc[-1]
    current_price = float(latest["close"])
    previous_price = float(enriched["close"].iloc[-2])
    change_pct = (current_price / previous_price - 1) * 100 if previous_price else 0.0
    auto_closed = []
except Exception as exc:
    st.error(f"No fue posible cargar o analizar {symbol}: {exc}")
    st.info("Comprueba la conexión y la disponibilidad del proveedor. El resto de módulos permanece accesible.")
    candles = None
    enriched = None
    signal = None
    latest = None
    current_price = None
    change_pct = None
    auto_closed = []

# Market overview
st.subheader("Resumen del activo")
if signal is not None and latest is not None:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Último precio", f"{current_price:,.4f}", f"{change_pct:+.2f}%")
    c2.metric("Señal", signal.side.value)
    c3.metric("Confianza de reglas", f"{signal.confidence * 100:.0f}%")
    c4.metric("RSI (14)", f"{safe_float(latest['rsi']):.1f}")
    c5.metric("ADX (14)", f"{safe_float(latest['adx']):.1f}")
else:
    st.warning("El resumen se mostrará cuando el proveedor entregue datos válidos.")

tab_market, tab_radar, tab_backtest, tab_paper, tab_derivatives, tab_ai = st.tabs([
    "📊 Análisis", "⌁ Radar multi-activo", "🧪 Backtesting",
    "▣ Paper trading", "◈ Derivados", "✦ Asistente IA"
])

with tab_market:
    if signal is not None and enriched is not None:
        left, right = st.columns([1.7, 1])
        with left:
            st.markdown(f"### {symbol} · {timeframe}")
            chart = enriched[["close", "ema50", "ema200"]].tail(300).rename(
                columns={"close": "Precio", "ema50": "EMA 50", "ema200": "EMA 200"}
            )
            st.line_chart(chart, height=390)
            st.caption(f"Última vela recibida: {enriched.index[-1]} · {len(enriched):,} velas válidas.")
        with right:
            st.markdown("### Lectura de señal")
            if signal.side.value == "LONG":
                st.success("LONG · Cumple todos los filtros de la estrategia base.")
            elif signal.side.value == "SHORT":
                st.error("SHORT · Cumple todos los filtros de la estrategia base.")
            else:
                st.info("WAIT · No existe confirmación completa; no abrir operación.")
            st.write(f"**Confianza de reglas:** {signal.confidence * 100:.0f}%")
            for reason in signal.reasons:
                st.write(f"• {reason}")
            st.divider()
            st.markdown("### Indicadores")
            indicator_rows = [
                ("EMA 50", latest["ema50"]), ("EMA 200", latest["ema200"]),
                ("RSI", latest["rsi"]), ("MACD", latest["macd"]),
                ("MACD señal", latest["macd_signal"]), ("ADX", latest["adx"]),
                ("ATR", latest["atr"]), ("Volumen relativo", latest["relative_volume"]),
            ]
            for label, value in indicator_rows:
                st.write(f"**{label}:** {safe_float(value):,.4f}")
        st.caption("La señal es una lectura basada en reglas técnicas; no predice el precio ni garantiza resultados.")
    else:
        st.info("Selecciona un activo y una temporalidad con datos disponibles para ver el análisis.")

with tab_radar:
    st.markdown("### Radar de oportunidades")
    st.write("Escaneo bajo demanda para evitar saturar Yahoo Finance o Binance. Los resultados fallidos se muestran como incidencias, no como señales.")
    radar_market = st.radio("Universo", ["Acciones / ETF", "Criptomonedas"], horizontal=True, key="radar_market")
    radar_col, _ = st.columns([1, 3])
    with radar_col:
        run_radar = st.button("Ejecutar escaneo del universo", type="primary", use_container_width=True)
    if run_radar:
        with st.spinner("Analizando activos y calculando indicadores..."):
            scan_rows = scan_watchlist(radar_market)
        st.session_state["radar_rows"] = scan_rows
        st.session_state["radar_timestamp"] = datetime.now(timezone.utc).isoformat()
    if "radar_rows" in st.session_state:
        st.caption(f"Último escaneo: {st.session_state.get('radar_timestamp', '—')}")
        radar = pd.DataFrame(st.session_state["radar_rows"])
        if not radar.empty:
            st.dataframe(radar, use_container_width=True, hide_index=True)
            valid = radar[radar["Estado"] == "OK"]
            long_count = int((valid["Señal"] == "LONG").sum())
            short_count = int((valid["Señal"] == "SHORT").sum())
            wait_count = int((valid["Señal"] == "WAIT").sum())
            a, b, c, d = st.columns(4)
            a.metric("Activos válidos", len(valid))
            b.metric("Señales LONG", long_count)
            c.metric("Señales SHORT", short_count)
            d.metric("WAIT", wait_count)
            failures = radar[radar["Estado"] != "OK"]
            if not failures.empty:
                with st.expander(f"Incidencias de proveedor ({len(failures)})"):
                    st.dataframe(failures[["Activo", "Estado"]], use_container_width=True, hide_index=True)
    else:
        st.info("Pulsa «Ejecutar escaneo» para analizar el universo elegido.")

with tab_backtest:
    st.markdown("### Backtesting de referencia")
    st.write("Estrategia base EMA 50/200, long-only, con ejecución en la apertura de la vela siguiente y costos configurables.")
    if candles is not None:
        b1, b2, b3 = st.columns(3)
        initial_cash = b1.number_input("Capital inicial", min_value=100.0, value=10_000.0, step=500.0, key="bt_cash")
        fee_pct = b2.number_input("Comisión por lado (%)", min_value=0.0, max_value=2.0, value=0.10, step=0.01, key="bt_fee")
        slippage_pct = b3.number_input("Slippage por lado (%)", min_value=0.0, max_value=2.0, value=0.05, step=0.01, key="bt_slip")
        if st.button("Ejecutar backtest", type="primary", key="run_backtest"):
            try:
                result = backtest_ema(candles, initial_cash=initial_cash,
                                      fee_rate=fee_pct / 100, slippage=slippage_pct / 100)
                st.session_state["backtest_result"] = result
                st.session_state["backtest_symbol"] = f"{symbol} · {timeframe}"
            except Exception as exc:
                st.error(f"El backtest falló: {exc}")
        result = st.session_state.get("backtest_result")
        if result:
            st.caption(f"Última ejecución: {st.session_state.get('backtest_symbol', '—')}")
            x1, x2, x3, x4 = st.columns(4)
            x1.metric("Operaciones cerradas", f"{result['trades']:,}")
            x2.metric("Rendimiento", f"{result['return_pct']:+.2f}%")
            x3.metric("Capital final", f"{result['final_equity']:,.2f}")
            x4.metric("Drawdown máximo", f"{result['max_drawdown_pct']:.2f}%")
            st.caption("Backtest histórico simplificado. No incluye impuestos, dividendos, funding ni costos específicos de cada exchange.")
    else:
        st.warning("El backtesting necesita velas válidas del proveedor.")

with tab_paper:
    st.markdown("### Libro de operaciones simuladas")
    st.write("Las posiciones se guardan en SQLite local. No se envían órdenes a exchanges ni brokers.")
    try:
        metrics = PAPER_BOOK.metrics()
        p1, p2, p3, p4, p5 = st.columns(5)
        p1.metric("Equity simulado", f"{metrics['equity']:,.2f}")
        p2.metric("P&L neto", f"{metrics['net_pnl']:,.2f}")
        p3.metric("Win rate", "—" if metrics["win_rate_pct"] is None else f"{metrics['win_rate_pct']:.1f}%")
        p4.metric("Profit factor", "—" if metrics["profit_factor"] is None else f"{metrics['profit_factor']:.2f}")
        p5.metric("Drawdown realizado", f"{metrics['max_drawdown_cash']:,.2f}")
        st.caption(f"Capital de referencia: {metrics['initial_equity']:,.2f} · Riesgo máximo permitido por entrada: 1%.")
        with st.expander("Registrar nueva operación paper", expanded=signal is not None and signal.side.value != "WAIT"):
            default_side = signal.side.value if signal is not None and signal.side.value in {"LONG", "SHORT"} else "LONG"
            default_entry = current_price if current_price else 1.0
            default_atr = safe_float(latest["atr"]) if latest is not None else default_entry * 0.02
            if default_atr <= 0:
                default_atr = default_entry * 0.02
            default_stop = default_entry - 1.5 * default_atr if default_side == "LONG" else default_entry + 1.5 * default_atr
            default_target = default_entry + 2.5 * default_atr if default_side == "LONG" else default_entry - 2.5 * default_atr
            with st.form("paper_open_form"):
                f1, f2, f3 = st.columns(3)
                paper_symbol = f1.text_input("Símbolo", value=symbol.replace("/", "").upper())
                paper_class = f2.selectbox("Clase", ["STOCK", "ETF", "CRYPTO"], index=2 if market == "Criptomonedas" else (1 if symbol in ["SPY", "QQQ", "DIA", "IWM"] else 0))
                paper_side = f3.selectbox("Dirección", ["LONG", "SHORT"], index=0 if default_side == "LONG" else 1)
                f4, f5, f6 = st.columns(3)
                paper_entry = f4.number_input("Entrada", min_value=0.00000001, value=float(default_entry), format="%.8f")
                paper_stop = f5.number_input("Stop loss", min_value=0.00000001, value=float(max(default_stop, 0.00000001)), format="%.8f")
                paper_target = f6.number_input("Take profit", min_value=0.00000001, value=float(max(default_target, 0.00000001)), format="%.8f")
                f7, f8 = st.columns(2)
                risk_pct = f7.number_input("Riesgo sobre equity (%)", min_value=0.1, max_value=1.0, value=1.0, step=0.1)
                entry_fees = f8.number_input("Comisiones estimadas (moneda cotizada)", min_value=0.0, value=0.0, step=0.1)
                paper_notes = st.text_input("Tesis / notas")
                submitted = st.form_submit_button("Registrar operación simulada", type="primary", use_container_width=True)
            if submitted:
                try:
                    created = PAPER_BOOK.open_trade(
                        symbol=paper_symbol, asset_class=paper_class, timeframe=timeframe,
                        side=paper_side, entry=paper_entry, stop=paper_stop, target=paper_target,
                        risk_fraction=risk_pct / 100, fees=entry_fees, notes=paper_notes,
                    )
                    st.success(f"Operación paper #{created['id']} registrada. Cantidad calculada: {created['quantity']:.8f}.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"No se pudo registrar: {exc}")
        open_rows = PAPER_BOOK.list_trades("OPEN")
        if open_rows:
            st.markdown("#### Posiciones abiertas")
            st.dataframe(pd.DataFrame(open_rows), use_container_width=True, hide_index=True)
            choices = {f"#{row['id']} · {row['symbol']} · {row['side']}": row["id"] for row in open_rows}
            with st.form("paper_close_form"):
                selected = st.selectbox("Posición a cerrar", list(choices))
                exit_price = st.number_input("Precio de salida", min_value=0.00000001, value=float(current_price or open_rows[0]["entry"]), format="%.8f")
                exit_fees = st.number_input("Comisiones de salida", min_value=0.0, value=0.0, step=0.1)
                close_submitted = st.form_submit_button("Cerrar operación paper")
            if close_submitted:
                try:
                    closed = PAPER_BOOK.close_trade(choices[selected], exit_price, exit_fees, exit_reason="MANUAL")
                    st.success(f"Operación #{closed['id']} cerrada manualmente. P&L neto: {closed['pnl']:,.2f}")
                    st.rerun()
                except Exception as exc:
                    st.error(f"No se pudo cerrar: {exc}")
        else:
            st.info("No hay posiciones abiertas.")
        closed_rows = PAPER_BOOK.list_trades("CLOSED")
        st.markdown("#### Historial de operaciones")
        if closed_rows:
            st.dataframe(pd.DataFrame(closed_rows), use_container_width=True, hide_index=True)
        else:
            st.info("Todavía no hay operaciones cerradas.")
    except Exception as exc:
        st.error(f"No fue posible abrir el libro paper: {exc}")

with tab_derivatives:
    st.markdown("### Inteligencia de derivados")
    st.write("Snapshots de mercado, open interest y funding publicados por CoinMarketCap Pro. Este módulo es independiente del análisis técnico; no inventa señales a partir de una lectura aislada.")
    cmc_key_configured = bool(os.getenv("CMC_PRO_API_KEY"))
    if not cmc_key_configured:
        st.warning("Falta configurar CMC_PRO_API_KEY en el entorno del servidor. El resto de TradeVision AI funciona sin esa clave.")
        st.code('$env:CMC_PRO_API_KEY="TU_CLAVE_DE_COINMARKETCAP"', language="powershell")
    else:
        from tradevision_derivatives.config import Settings
        from tradevision_derivatives.service import DerivativesService
        from tradevision_derivatives.storage import SnapshotStore
        settings = Settings()
        symbols = list(settings.symbols)
        selected_derivative_symbol = st.selectbox("Activo derivado", symbols, key="derivatives_symbol")
        if st.button("Actualizar snapshot de derivados", type="primary"):
            try:
                with st.spinner(f"Consultando CoinMarketCap Pro para {selected_derivative_symbol}..."):
                    result = DerivativesService(settings).refresh_symbol(selected_derivative_symbol)
                st.success(f"Registros recibidos: {result['received']} · Guardados: {result['saved']}")
            except Exception as exc:
                st.error(f"CoinMarketCap no respondió correctamente: {exc}")
        try:
            snapshots = SnapshotStore(settings.database).latest(selected_derivative_symbol, limit=100)
            if snapshots:
                frame = pd.DataFrame(snapshots)
                display_columns = [c for c in ["captured_at", "source_updated_at", "exchange", "market_pair", "category", "price", "volume_24h_usd", "open_interest_usd", "funding_rate", "funding_interval_hours"] if c in frame.columns]
                st.dataframe(frame[display_columns], use_container_width=True, hide_index=True)
                st.caption("Los datos se muestran por contrato/exchange. No se suman valores heterogéneos ni se promedian tasas con intervalos distintos.")
            else:
                st.info("No hay snapshots guardados para este activo. Pulsa «Actualizar snapshot».")
        except Exception as exc:
            st.error(f"No fue posible leer el histórico local de derivados: {exc}")

with tab_ai:
    st.markdown("### Explicación asistida con Ollama")
    st.write("La IA local explica una señal ya calculada. No genera precios, no decide el tamaño de la posición y no puede ejecutar operaciones.")
    if signal is not None:
        st.json({
            "symbol": symbol, "timeframe": timeframe, "side": signal.side.value,
            "confidence": signal.confidence, "reasons": signal.reasons,
            "features": signal.features,
        })
        if st.button("Explicar señal con Qwen3 4B", type="primary"):
            try:
                from app.ai.ollama import explain_with_ollama
                with st.spinner("Consultando Ollama local..."):
                    explanation = explain_with_ollama({
                        "symbol": symbol, "timeframe": timeframe, "side": signal.side.value,
                        "confidence": signal.confidence, "reasons": signal.reasons,
                        "features": signal.features,
                    })
                st.write(explanation)
            except Exception as exc:
                st.error(f"Ollama no está disponible: {exc}")
    else:
        st.info("Carga datos de mercado para habilitar la explicación.")

with st.expander("Diario de observaciones"):
    st.write("El diario conserva observaciones de señales; el libro de posiciones y sus resultados están en la pestaña Paper trading.")
    if signal is not None and st.button("Guardar observación de la señal actual"):
        event = PaperLedger().record({
            "event_type": "signal_observation", "market": market, "symbol": symbol,
            "timeframe": timeframe, "side": signal.side.value,
            "observed_price": current_price, "confidence": signal.confidence,
            "reasons": signal.reasons,
        })
        st.success(f"Observación guardada: {event['recorded_at']}")
    events = PaperLedger().all()
    if events:
        st.dataframe(pd.DataFrame(events[::-1]), use_container_width=True, hide_index=True)
    else:
        st.caption("Sin observaciones registradas.")

st.divider()
st.caption("TRADEVISION AI · Investigación y simulación · Los datos pueden retrasarse o ser limitados por los proveedores. No es una plataforma de ejecución real ni garantiza rentabilidad.")
