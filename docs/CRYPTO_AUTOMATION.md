# Crypto Intelligence integration

## Install
Install dependencies from requirements.txt (CCXT is pinned there).

## Runtime
The existing FastAPI application mounts /api/crypto and starts the Binance USD-M public-market scanner in paper mode on application startup.

Endpoints:
- GET /api/crypto/status
- POST /api/crypto/start
- POST /api/crypto/stop
- POST /api/crypto/scan

## Current behavior
- Selects active Binance linear USD-M perpetual contracts quoted in USDT, ranked by 24h quote volume (minimum threshold configured in crypto_intelligence/config.py).
- Analyzes completed 15m, 1h and 4h candles with EMA20/50/200, RSI14, ATR14 and relative volume.
- Ranks candidate LONG/SHORT signals and estimates ATR-based stop and 2R/3R targets.
- Automatically opens simulated positions under configured risk and position limits.
- Simulates exits when a completed 15m candle close crosses stop or first target.

## Not yet production-complete
PAPER ONLY. No exchange order placement, API keys or withdrawals.
This is a polling MVP, not an intrabar execution simulator. It does not yet use WebSocket tick/order-book streams, funding/OI/liquidation data, persistent paper positions across restarts, portfolio correlation limits, or walk-forward backtesting. Because it monitors candle closes, stop/target exits may be later than an intrabar touch. If a candle close is beyond both levels, the stop is prioritized by the current paper broker. Strategy thresholds are experimental and have not been shown profitable. Verify with historical and forward paper tests before relying on performance.
