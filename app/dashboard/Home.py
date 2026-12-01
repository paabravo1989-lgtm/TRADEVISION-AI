from __future__ import annotations

import streamlit as st

from app.backtesting.simulator import backtest_ema
from app.engine.indicators import add_indicators
from app.engine.signals import generate_signal
from app.market_data.providers import fetch_crypto_data, fetch_stock_data
from app.paper.ledger import PaperLedger

st.set_page_config(page_title="TRADEVISION AI", page_icon="📈", layout="wide")
st.title("TRADEVISION AI")
st.caption("Investment Intelligence · Acciones · ETF · Cripto · Paper trading")
st.warning("MVP experimental. Solo investigación y simulación; no conecta brokers ni envía órdenes reales. Los datos pueden tener retraso y las señales no garantizan resultados.")

STOCKS = ["SPY", "QQQ", "DIA", "IWM", "AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META"]
CRYPTOS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "XRP/USDT", "BNB/USDT", "ADA/USDT", "DOGE/USDT"]

@st.cache_data(ttl=300, show_spinner=False)
def load_market_data(market: str, symbol: str, timeframe: str):
    if market == "Criptomonedas":
        return fetch_crypto_data(symbol=symbol, timeframe=timeframe, limit=1000)
    if timeframe == "1h":
        return fetch_stock_data(symbol=symbol, period="1y", interval="1h")
    return fetch_stock_data(symbol=symbol, period="2y", interval="1d")

with st.sidebar:
    st.header("Mercado")
    market = st.selectbox("Clase de activo", ["Acciones / ETF", "Criptomonedas"])
    symbol = st.selectbox("Instrumento", STOCKS if market == "Acciones / ETF" else CRYPTOS)
    timeframe = st.selectbox("Temporalidad", ["1d", "1h"] if market == "Acciones / ETF" else ["1h", "4h", "1d"])
    if st.button("Actualizar datos", use_container_width=True):
        st.cache_data.clear()
    st.divider()
    st.caption("Yahoo Finance para acciones/ETF. Binance público vía CCXT para cripto. No se requieren claves API para precios públicos.")

try:
    with st.spinner(f"Descargando datos de {symbol}..."):
        candles = load_market_data(market, symbol, timeframe)
    if candles is None or candles.empty:
        st.error("El proveedor no devolvió datos para este instrumento.")
        st.stop()
    enriched = add_indicators(candles)
    latest = enriched.iloc[-1]
    signal = generate_signal(candles, symbol, timeframe)
except Exception as exc:
    st.error(f"No fue posible cargar o analizar los datos: {exc}")
    st.info("Comprueba tu conexión a internet y vuelve a intentarlo. Yahoo Finance y Binance pueden limitar temporalmente las consultas.")
    st.stop()

price = float(latest["close"])
previous = float(enriched["close"].iloc[-2]) if len(enriched) > 1 else price
change_pct = ((price / previous) - 1) * 100 if previous else 0.0
c1, c2, c3, c4 = st.columns(4)
c1.metric("Último precio", f"{price:,.4f}", f"{change_pct:+.2f}%")
c2.metric("Señal", signal.side.value)
c3.metric("Confianza de reglas", f"{signal.confidence * 100:.0f}%")
c4.metric("Velas cargadas", f"{len(enriched):,}")

tab_market, tab_backtest, tab_journal = st.tabs(["📊 Análisis de mercado", "🧪 Backtesting", "🗂️ Diario paper"])
with tab_market:
    st.subheader(f"{symbol} · {timeframe}")
    chart = enriched[["close", "ema50", "ema200"]].tail(300).rename(columns={"close":"Precio", "ema50":"EMA 50", "ema200":"EMA 200"})
    st.line_chart(chart, height=420)
    left, right = st.columns(2)
    with left:
        st.markdown("**Lectura de la señal**")
        if signal.side.value == "LONG":
            st.success("LONG · Condiciones alcistas completas")
        elif signal.side.value == "SHORT":
            st.error("SHORT · Condiciones bajistas completas")
        else:
            st.info("WAIT · No hay confirmación completa")
        for reason in signal.reasons:
            st.write(f"• {reason}")
    with right:
        st.markdown("**Indicadores**")
        for name, value in {
            "RSI (14)": f"{float(latest['rsi']):.2f}",
            "MACD": f"{float(latest['macd']):.4f}",
            "ADX (14)": f"{float(latest['adx']):.2f}",
            "ATR (14)": f"{float(latest['atr']):.4f}",
            "Volumen relativo": f"{float(latest['relative_volume']):.2f}x",
            "EMA 50": f"{float(latest['ema50']):,.4f}",
            "EMA 200": f"{float(latest['ema200']):,.4f}",
        }.items():
            st.write(f"**{name}:** {value}")
    st.caption(f"Última vela disponible: {enriched.index[-1]} · Señal experimental, no predicción.")
    st.markdown("**Explicación local con Ollama (opcional)**")
    if st.button("Explicar señal con Qwen3 4B"):
        try:
            from app.ai.ollama import explain_with_ollama
            with st.spinner("Consultando Ollama local..."):
                explanation = explain_with_ollama({"symbol":symbol,"timeframe":timeframe,"side":signal.side.value,"confidence":signal.confidence,"reasons":signal.reasons,"features":signal.features})
            st.write(explanation)
        except Exception as exc:
            st.error(f"Ollama no está disponible. Comprueba que esté iniciado y que exista qwen3:4b. Detalle: {exc}")

with tab_backtest:
    st.subheader("Estrategia base EMA 50 / EMA 200")
    st.write("Simulación long-only; ejecución en la apertura de la vela siguiente.")
    initial_cash = st.number_input("Capital inicial (moneda de cotización)", min_value=100.0, value=10000.0, step=500.0)
    fee_pct = st.number_input("Comisión por operación (%)", min_value=0.0, max_value=2.0, value=0.10, step=0.01)
    slippage_pct = st.number_input("Deslizamiento (%)", min_value=0.0, max_value=2.0, value=0.05, step=0.01)
    if st.button("Ejecutar backtest", type="primary"):
        try:
            result = backtest_ema(candles, initial_cash=initial_cash, fee_rate=fee_pct/100, slippage=slippage_pct/100)
            b1,b2,b3,b4 = st.columns(4)
            b1.metric("Operaciones cerradas", result["trades"])
            b2.metric("Rendimiento", f"{result['return_pct']:+.2f}%")
            b3.metric("Capital final", f"{result['final_equity']:,.2f}")
            b4.metric("Drawdown máximo", f"{result['max_drawdown_pct']:.2f}%")
            st.caption("Backtest histórico simplificado, long-only. No incluye impuestos, dividendos ni costos específicos. No implica rentabilidad futura.")
        except Exception as exc:
            st.error(f"Falló el backtest: {exc}")

with tab_journal:
    st.subheader("Diario de ideas simuladas")
    st.write("Registra observaciones de mercado en un ledger local. No envía órdenes ni calcula posiciones abiertas.")
    if st.button("Registrar señal actual en diario paper"):
        PaperLedger().record({"event_type":"signal_observation","market":market,"symbol":symbol,"timeframe":timeframe,"side":signal.side.value,"observed_price":price,"confidence":signal.confidence,"reasons":signal.reasons})
        st.success("Observación guardada en data/paper_ledger.json")
    events = PaperLedger().all()
    if events:
        st.dataframe(events[::-1], use_container_width=True, hide_index=True)
    else:
        st.info("Todavía no hay observaciones registradas.")

st.divider()
st.caption("TRADEVISION AI · Entorno local · Paper only · No es asesoría financiera.")
