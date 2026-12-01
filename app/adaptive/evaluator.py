"""Evaluate realized paper trades; never use model accuracy as a profitability proxy."""
from app.backtesting.metrics import performance_metrics

def evaluate_trades(trades: list[dict], equity_curve: list[float], periods_per_year=365) -> dict:
    net = [float(t["net_pnl"]) for t in trades]
    returns = [float(t.get("return_on_equity_pct", 0.0))/100 for t in trades]
    metrics = performance_metrics(returns, equity_curve, periods_per_year)
    metrics["net_pnl"] = sum(net)
    metrics["source"] = "realized_paper_trade_ledger"
    return metrics

def compare_challenger(champion: dict, challenger: dict, *,
                       min_trades: int = 30, max_drawdown_pct: float = 10.0,
                       min_profit_factor: float = 1.2,
                       required_improvement_pct: float = 5.0) -> dict:
    """Conservative gate. Returns recommendation only; never promotes by itself."""
    for name, report in (("champion",champion),("challenger",challenger)):
        required = {"trades","profit_factor","max_drawdown_pct","expectancy_pct"}
        if not required.issubset(report):
            raise ValueError(f"{name} report missing metrics")
    reasons=[]
    if challenger["trades"] < min_trades:
        reasons.append("Insufficient realized paper trades")
    if challenger["profit_factor"] < min_profit_factor:
        reasons.append("Profit Factor below minimum")
    if challenger["max_drawdown_pct"] > max_drawdown_pct:
        reasons.append("Maximum drawdown exceeds limit")
    baseline=max(abs(float(champion["expectancy_pct"])),0.000001)
    improvement=(float(challenger["expectancy_pct"])-float(champion["expectancy_pct"]))/baseline*100
    if improvement < required_improvement_pct:
        reasons.append("Expectancy improvement below promotion threshold")
    if challenger["max_drawdown_pct"] > champion["max_drawdown_pct"]:
        reasons.append("Challenger has worse drawdown than champion")
    eligible=not reasons
    return {"eligible_for_human_review":eligible,"automatic_promotion":False,
            "expectancy_improvement_pct":improvement,"reasons":reasons,
            "decision":"REVIEW" if eligible else "REJECT"}
