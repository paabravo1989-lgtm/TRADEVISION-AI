import pandas as pd
from app.engine.indicators import add_indicators

def test_indicators_are_added():
    idx = pd.date_range("2024-01-01", periods=260, freq="h")
    close = pd.Series(range(100, 360), index=idx, dtype=float)
    frame = pd.DataFrame({"open":close,"high":close+1,"low":close-1,"close":close,"volume":1000}, index=idx)
    result = add_indicators(frame)
    for col in ["ema50","ema200","rsi","macd","macd_signal","relative_volume","adx","atr"]:
        assert col in result
    assert result["ema50"].iloc[-1] > result["ema200"].iloc[-1]
