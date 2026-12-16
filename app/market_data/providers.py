from __future__ import annotations

from datetime import datetime, timedelta, timezone
import time
import pandas as pd
import requests

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"
YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
INTERVAL_MAP = {"15m": "15m", "1h": "1h", "4h": "4h", "1d": "1d", "1w": "1w"}
YAHOO_PERIOD_SECONDS = {"60d": 60 * 86400, "1y": 365 * 86400, "2y": 2 * 365 * 86400, "5y": 5 * 365 * 86400}

def normalize_ohlcv(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize provider output to lowercase OHLCV columns."""
    df = frame.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(c[0]).lower() for c in df.columns]
    else:
        df.columns = [str(c).lower() for c in df.columns]
    required = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Provider data missing columns: {missing}")
    return df[required].dropna().sort_index()

def fetch_stock_data(
    symbol: str, period: str = "2y", interval: str = "1d",
    start_time: datetime | str | None = None,
    allow_empty: bool = False,
) -> pd.DataFrame:
    """Fetch Yahoo Finance OHLCV candles; 15m history is limited to 60 days."""
    if interval not in {"15m", "1d", "1h"}:
        raise ValueError(f"Unsupported Yahoo Finance interval: {interval}")
    if period not in YAHOO_PERIOD_SECONDS:
        raise ValueError(f"Unsupported Yahoo Finance period: {period}")
    if interval == "15m" and period != "60d":
        raise ValueError("Yahoo Finance 15m data requires period=60d.")
    now = int(time.time())
    start = now - YAHOO_PERIOD_SECONDS[period]
    if start_time is not None:
        start_ts = pd.Timestamp(start_time)
        if start_ts.tzinfo is None:
            start_ts = start_ts.tz_localize("UTC")
        start = max(start, int(start_ts.timestamp()))
    response = requests.get(
        YAHOO_CHART_URL.format(symbol=symbol),
        params={"period1": start, "period2": now, "interval": interval, "events": "div,splits"},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=25,
    )
    response.raise_for_status()
    payload = response.json()
    chart = payload.get("chart", {})
    if chart.get("error"):
        raise ValueError(f"Yahoo Finance error: {chart['error']}")
    results = chart.get("result") or []
    if not results:
        if allow_empty:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"],
                                index=pd.DatetimeIndex([], tz="UTC"))
        raise ValueError(f"No market data returned for {symbol}")
    result = results[0]
    quote = result.get("indicators", {}).get("quote", [{}])[0]
    frame = pd.DataFrame({
        "open": quote.get("open", []),
        "high": quote.get("high", []),
        "low": quote.get("low", []),
        "close": quote.get("close", []),
        "volume": quote.get("volume", []),
    }, index=pd.to_datetime(result.get("timestamp", []), unit="s", utc=True))
    if frame.empty:
        raise ValueError(f"No OHLCV candles returned for {symbol}")
    frame = normalize_ohlcv(frame)
    # Exclude the in-progress hourly candle. For daily candles, Yahoo publishes
    # the exchange's regular-session end; exclude today's bar until that close.
    now_utc = pd.Timestamp.now(tz="UTC")
    if interval == "15m":
        frame = frame.loc[frame.index + pd.Timedelta(minutes=15) <= now_utc]
    elif interval == "1h":
        frame = frame.loc[frame.index + pd.Timedelta(hours=1) <= now_utc]
    elif interval == "1d":
        regular = result.get("meta", {}).get("currentTradingPeriod", {}).get("regular", {})
        regular_start = regular.get("start")
        regular_end = regular.get("end")
        if regular_start and regular_end and now < int(regular_end):
            session_date = pd.to_datetime(int(regular_start), unit="s", utc=True).date()
            frame = frame.loc[frame.index.date < session_date]
    if frame.empty:
        if allow_empty:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"],
                                index=pd.DatetimeIndex([], tz="UTC"))
        raise ValueError(f"No completed OHLCV candles returned for {symbol} ({interval})")
    return frame

def fetch_crypto_data(
    symbol: str = "BTC/USDT", timeframe: str = "1h", limit: int = 1000,
    start_time: datetime | str | int | float | None = None,
    allow_empty: bool = False,
) -> pd.DataFrame:
    """Fetch public Binance candles using REST; avoids installing CCXT on Windows."""
    interval = INTERVAL_MAP.get(timeframe)
    if interval is None:
        raise ValueError(f"Unsupported Binance timeframe: {timeframe}")
    pair = symbol.replace("/", "").upper()
    if not pair.isalnum():
        raise ValueError(f"Invalid Binance symbol: {symbol}")
    params = {"symbol": pair, "interval": interval, "limit": min(max(int(limit), 1), 1000)}
    if start_time is not None:
        if isinstance(start_time, (int, float)):
            start_ms = int(start_time)
        else:
            start_ts = pd.Timestamp(start_time)
            if start_ts.tzinfo is None:
                start_ts = start_ts.tz_localize("UTC")
            start_ms = int(start_ts.timestamp() * 1000)
        params["startTime"] = start_ms
    response = requests.get(
        BINANCE_KLINES_URL,
        params=params,
        timeout=20,
    )
    response.raise_for_status()
    rows = response.json()
    if not isinstance(rows, list) or not rows:
        if allow_empty:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"],
                                index=pd.DatetimeIndex([], tz="UTC", name="timestamp"))
        raise ValueError(f"No crypto market data returned for {symbol}")
    frame = pd.DataFrame(
        rows,
        columns=["open_time", "open", "high", "low", "close", "volume",
                 "close_time", "quote_volume", "trades", "taker_buy_base",
                 "taker_buy_quote", "ignore"],
    )
    frame["timestamp"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True)
    frame["close_time"] = pd.to_numeric(frame["close_time"], errors="coerce")
    for column in ["open", "high", "low", "close", "volume"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    # Exclude the in-progress candle so 15m paper decisions use completed OHLC data.
    now_ms = int(time.time() * 1000)
    frame = frame.loc[frame["close_time"] < now_ms]
    if frame.empty:
        if allow_empty:
            return pd.DataFrame(columns=["open", "high", "low", "close", "volume"],
                                index=pd.DatetimeIndex([], tz="UTC", name="timestamp"))
        raise ValueError(f"No completed Binance candles returned for {symbol} ({timeframe})")
    return frame.set_index("timestamp")[["open", "high", "low", "close", "volume"]].dropna().sort_index()
