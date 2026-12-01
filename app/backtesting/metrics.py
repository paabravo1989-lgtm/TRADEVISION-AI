import numpy as np

def performance_metrics(trade_returns: list[float], equity_curve: list[float],
                        periods_per_year: int = 365) -> dict:
    """Metrics from realized net trade returns (fractions) and marked equity."""
    returns = np.asarray(trade_returns, dtype=float)
    equity = np.asarray(equity_curve, dtype=float)
    if equity.size == 0 or np.any(~np.isfinite(equity)) or np.any(equity <= 0):
        raise ValueError("Equity curve must contain finite positive values")
    wins = returns[returns > 0]
    losses = returns[returns < 0]
    gross_profit = float(wins.sum())
    gross_loss = float(abs(losses.sum()))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)
    peak = np.maximum.accumulate(equity)
    drawdown = equity / peak - 1
    win_rate = float((returns > 0).mean()) if returns.size else 0.0
    return {
        "trades": int(returns.size), "win_rate_pct": win_rate * 100,
        "profit_factor": profit_factor, "net_trade_return_pct": float(returns.sum() * 100),
        "max_drawdown_pct": float(abs(drawdown.min()) * 100),
        "avg_trade_return_pct": float(returns.mean() * 100) if returns.size else 0.0,
        "gross_profit": gross_profit, "gross_loss": gross_loss,
        "note": "Profit Factor and win rate are calculated from supplied net trade returns."
    }
