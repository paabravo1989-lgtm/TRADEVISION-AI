import pandas as pd
import pytest
from app.engine.indicators import add_indicators

def test_rsi_on_monotonic_rise_is_100():
    idx = pd.date_range("2024-01-01", periods=30, freq="h")
    close = pd.Series(range(100, 130), index=idx, dtype=float)
    frame = pd.DataFrame({"open":close,"high":close+1,"low":close-1,"close":close,"volume":1000}, index=idx)
    result = add_indicators(frame)
    assert result["rsi"].iloc[-1] == pytest.approx(100)

def test_missing_ohlcv_column_is_rejected():
    with pytest.raises(ValueError):
        add_indicators(pd.DataFrame({"close":[1,2,3]}))
