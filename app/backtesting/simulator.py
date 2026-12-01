import pandas as pd
from app.engine.indicators import add_indicators

def backtest_ema(frame: pd.DataFrame, initial_cash: float = 10000,
                 fee_rate: float = 0.001, slippage: float = 0.0005) -> dict:
    """Simple long-only EMA trend baseline; signals execute on next bar open."""
    if initial_cash <= 0 or fee_rate < 0 or slippage < 0:
        raise ValueError("Invalid backtest parameters")
    df = add_indicators(frame).dropna().copy()
    if len(df) < 3:
        return {"trades": 0, "return_pct": 0.0, "final_equity": initial_cash, "max_drawdown_pct": 0.0}
    cash, units, entry = initial_cash, 0.0, None
    equity_curve, trades = [], 0
    for i in range(len(df) - 1):
        row, nxt = df.iloc[i], df.iloc[i + 1]
        desired = row.ema50 > row.ema200
        if desired and units == 0:
            price = float(nxt.open) * (1 + slippage)
            units = cash * (1 - fee_rate) / price
            cash = 0.0
            entry = price
        elif not desired and units > 0:
            price = float(nxt.open) * (1 - slippage)
            cash = units * price * (1 - fee_rate)
            units, entry, trades = 0.0, None, trades + 1
        equity_curve.append(cash + units * float(nxt.close))
    final_equity = cash + units * float(df.close.iloc[-1])
    curve = pd.Series([initial_cash] + equity_curve + [final_equity], dtype=float)
    drawdown = curve / curve.cummax() - 1
    return {"trades": trades, "return_pct": (final_equity / initial_cash - 1) * 100,
            "final_equity": final_equity, "max_drawdown_pct": abs(float(drawdown.min())) * 100}
