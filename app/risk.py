def position_size(equity: float, risk_fraction: float, entry: float, stop: float) -> float:
    """Units sized from cash risk; leverage does not increase allowed loss."""
    if equity <= 0 or not 0 < risk_fraction <= 0.01:
        raise ValueError("Equity must be positive and risk_fraction must be in (0, 1%].")
    distance = abs(entry - stop)
    if entry <= 0 or distance <= 0:
        raise ValueError("Entry and stop must be positive and different.")
    return equity * risk_fraction / distance

def daily_loss_limit_hit(start_equity: float, current_equity: float, limit: float = 0.02) -> bool:
    if start_equity <= 0 or not 0 < limit < 1:
        raise ValueError("Invalid equity or loss limit.")
    return (start_equity - current_equity) / start_equity >= limit
