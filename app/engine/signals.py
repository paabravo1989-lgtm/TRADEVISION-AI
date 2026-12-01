import pandas as pd
from app.engine.indicators import add_indicators
from app.models import Signal, SignalSide

def generate_signal(frame: pd.DataFrame, symbol: str, timeframe: str = "1h",
                    min_adx: float = 25.0, min_relative_volume: float = 1.5) -> Signal:
    df = add_indicators(frame).dropna()
    if len(df) < 2:
        return Signal(symbol=symbol, timeframe=timeframe, side=SignalSide.WAIT,
                      confidence=0, reasons=["Insufficient indicator history"])
    row = df.iloc[-1]
    long_checks = {
        "EMA50 above EMA200": row.ema50 > row.ema200,
        "RSI bullish": 50 < row.rsi < 70,
        "MACD bullish": row.macd > row.macd_signal,
        "Relative volume above threshold": row.relative_volume > min_relative_volume,
        "ADX trend strength": row.adx > min_adx,
    }
    short_checks = {
        "EMA50 below EMA200": row.ema50 < row.ema200,
        "RSI bearish": 30 < row.rsi < 50,
        "MACD bearish": row.macd < row.macd_signal,
        "Relative volume above threshold": row.relative_volume > min_relative_volume,
        "ADX trend strength": row.adx > min_adx,
    }
    long_score, short_score = sum(long_checks.values()), sum(short_checks.values())
    if long_score == 5:
        side, score, checks = SignalSide.LONG, long_score, long_checks
    elif short_score == 5:
        side, score, checks = SignalSide.SHORT, short_score, short_checks
    else:
        side, score, checks = SignalSide.WAIT, max(long_score, short_score), long_checks if long_score >= short_score else short_checks
    reasons = [name for name, passed in checks.items() if passed]
    if side == SignalSide.WAIT:
        reasons.append("No hay confirmación completa; no operar")
    features = {k: float(row[k]) for k in ["ema50","ema200","rsi","macd","macd_signal","relative_volume","adx","atr"]}
    return Signal(symbol=symbol, timeframe=timeframe, side=side, confidence=score/5, reasons=reasons, features=features)
