import numpy as np

def performance_metrics(trade_returns: list[float], equity_curve: list[float],
                        periods_per_year: int = 365) -> dict:
    """Compute net-trade and marked-equity metrics; returns are decimal fractions."""
    returns = np.asarray(trade_returns, dtype=float)
    equity = np.asarray(equity_curve, dtype=float)
    if returns.ndim != 1 or np.any(~np.isfinite(returns)):
        raise ValueError("Trade returns must be finite decimal fractions")
    if equity.size == 0 or np.any(~np.isfinite(equity)) or np.any(equity <= 0):
        raise ValueError("Equity curve must contain finite positive values")
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive")
    wins, losses = returns[returns > 0], returns[returns < 0]
    gross_profit, gross_loss = float(wins.sum()), float(abs(losses.sum()))
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else (float("inf") if gross_profit > 0 else 0.0)
    peak = np.maximum.accumulate(equity)
    drawdown = equity / peak - 1
    win_rate = float((returns > 0).mean()) if returns.size else 0.0
    equity_returns = np.diff(equity) / equity[:-1] if equity.size > 1 else np.array([])
    std = float(equity_returns.std(ddof=1)) if equity_returns.size > 1 else 0.0
    downside = equity_returns[equity_returns < 0]
    downside_std = float(np.sqrt(np.mean(np.square(downside)))) if downside.size else 0.0
    mean_period = float(equity_returns.mean()) if equity_returns.size else 0.0
    sharpe = (mean_period / std * np.sqrt(periods_per_year)) if std > 0 else 0.0
    sortino = (mean_period / downside_std * np.sqrt(periods_per_year)) if downside_std > 0 else 0.0
    return {
        "trades": int(returns.size),
        "win_rate_pct": win_rate * 100,
        "profit_factor": profit_factor,
        "net_trade_return_pct": float(returns.sum() * 100),
        "expectancy_pct": float(returns.mean() * 100) if returns.size else 0.0,
        "avg_win_pct": float(wins.mean() * 100) if wins.size else 0.0,
        "avg_loss_pct": float(losses.mean() * 100) if losses.size else 0.0,
        "max_drawdown_pct": float(abs(drawdown.min()) * 100),
        "sharpe_ratio": float(sharpe),
        "sortino_ratio": float(sortino),
        "gross_profit": gross_profit,
        "gross_loss": gross_loss,
        "note": "Trade statistics use supplied net trade returns; Sharpe/Sortino use equity-curve period returns."
    }
