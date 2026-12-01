import pandas as pd
import pytest
from app.backtesting.futures import backtest_futures_signals

def test_futures_simulator_executes_next_open_and_closes():
    idx = pd.date_range("2024-01-01", periods=4, freq="h")
    frame = pd.DataFrame({
        "open":[100,100,103,104], "high":[101,104,105,105],
        "low":[99,99,102,103], "close":[100,103,104,104],
        "atr":[1,1,1,1], "signal":["LONG","WAIT","WAIT","WAIT"],
        "funding_rate":[0,0,0,0]
    }, index=idx)
    result = backtest_futures_signals(frame, fee_rate=0, slippage=0, stop_atr=2, target_atr=10)
    assert result["trade_count"] == 1
    assert result["trades"][0]["entry_time"] == str(idx[1])
    assert result["trades"][0]["exit_reason"] == "END_OF_TEST"

def test_futures_simulator_caps_risk_and_leverage():
    idx = pd.date_range("2024-01-01", periods=3, freq="h")
    frame = pd.DataFrame({
        "open":[100,100,100], "high":[101,101,101],
        "low":[99,99,99], "close":[100,100,100],
        "atr":[1,1,1], "signal":["LONG","WAIT","WAIT"]
    }, index=idx)
    with pytest.raises(ValueError):
        backtest_futures_signals(frame, leverage=6)
