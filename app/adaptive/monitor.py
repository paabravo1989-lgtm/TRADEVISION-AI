"""Detect performance degradation in a rolling window of realized paper trades."""
def detect_degradation(recent_trade_returns: list[float], *,
                       min_trades: int = 20, min_profit_factor: float = 1.0,
                       max_drawdown_pct: float = 8.0,
                       recent_drawdown_pct: float = 0.0) -> dict:
    returns=[float(x) for x in recent_trade_returns]
    if len(returns)<min_trades:
        return {"status":"INSUFFICIENT_DATA","alerts":[],"trades":len(returns)}
    gains=sum(x for x in returns if x>0)
    losses=abs(sum(x for x in returns if x<0))
    pf=gains/losses if losses else (float("inf") if gains else 0.0)
    alerts=[]
    if pf<min_profit_factor: alerts.append("ROLLING_PROFIT_FACTOR_BELOW_THRESHOLD")
    if recent_drawdown_pct>max_drawdown_pct: alerts.append("ROLLING_DRAWDOWN_ABOVE_THRESHOLD")
    if sum(returns)<=0: alerts.append("NON_POSITIVE_ROLLING_NET_RETURN")
    return {"status":"DEGRADED" if alerts else "HEALTHY","alerts":alerts,
            "trades":len(returns),"rolling_profit_factor":pf,
            "rolling_net_return_pct":sum(returns)*100,
            "recommended_action":"PAUSE_STRATEGY_FOR_REVIEW" if alerts else "CONTINUE_PAPER_MONITORING"}
