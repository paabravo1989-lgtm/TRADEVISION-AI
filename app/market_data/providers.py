from __future__ import annotations

import pandas as pd
import requests

BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"
INTERVAL_MAP = {"1h": "1h", "4h": "4h", "1d": "1d", "1w": "1w"}

def normalize_ohlcv(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize provider output to lowercase OHLCV columns."""
    df = frame.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(c[0]).lower() for c in df.columns]
    else:
        df.columns = [str(c).lower() for c in df.columns]
    df = df.rename(columns={"adj close": "adj_close"})
    required = ["open", "high", "low", "close", "volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Provider data missing columns: {missing}")
    return df[required].dropna().sort_index()

def fetch_stock_data(symbol: str, period: str = "2y", interval: str = "1d") -> pd.DataFrame:
    import yfinance as yf
    raw = yf.download(symbol, period=period, interval=interval, auto_adjust=True, progress=False)
    if raw.empty:
        raise ValueError(f"No market data returned for {symbol}")
    return normalize_ohlcv(raw)

def fetch_crypto_data(symbol: str = "BTC/USDT", timeframe: str = "1h", limit: int = 1000) -> pd.DataFrame:
    """Fetch public Binance candles using REST; avoids installing the large CCXT package on Windows."""
    interval = INTERVAL_MAP.get(timeframe)
    if interval is None:
        raise ValueError(f"Unsupported Binance timeframe: {timeframe}")
    pair = symbol.replace("/", "").upper()
    if not pair.isalnum():
        raise ValueError(f"Invalid Binance symbol: {symbol}")
    response = requests.get(
        BINANCE_KLINES_URL,
        params={"symbol": pair, "interval": interval, "limit": min(max(int(limit), 1), 1000)},
        timeout=20,
    )
    response.raise_for_status()
    rows = response.json()
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"No crypto market data returned for {symbol}")
    frame = pd.DataFrame(
        rows,
        columns=["open_time", "open", "high", "low", "close", "volume",
                 "close_time", "quote_volume", "trades", "taker_buy_base",
                 "taker_buy_quote", "ignore"],
    )
    frame["timestamp"] = pd.to_datetime(frame["open_time"], unit="ms", utc=True)
    for column in ["open", "high", "low", "close", "volume"]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.set_index("timestamp")[["open", "high", "low", "close", "volume"]].dropna().sort_index()
