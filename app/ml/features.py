import pandas as pd
from app.engine.indicators import add_indicators

FEATURE_COLUMNS = ["ema50", "ema200", "rsi", "macd", "macd_signal",
                   "relative_volume", "adx", "atr"]

def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    enriched = add_indicators(frame)
    return enriched[FEATURE_COLUMNS].replace([float("inf"), float("-inf")], pd.NA)

def make_labels(frame: pd.DataFrame, horizon: int = 5, round_trip_cost: float = 0.002,
                edge_threshold: float = 0.003) -> pd.Series:
    """Labels: 0 SHORT, 1 WAIT, 2 LONG using future close return net of assumed costs.
    This is a research label, not an executable trading rule.
    """
    if horizon < 1 or round_trip_cost < 0 or edge_threshold < 0:
        raise ValueError("Invalid label parameters")
    future_return = frame["close"].shift(-horizon) / frame["close"] - 1
    labels = pd.Series(1, index=frame.index, dtype="int64")
    labels[future_return > round_trip_cost + edge_threshold] = 2
    labels[future_return < -(round_trip_cost + edge_threshold)] = 0
    labels[future_return.isna()] = pd.NA
    return labels
