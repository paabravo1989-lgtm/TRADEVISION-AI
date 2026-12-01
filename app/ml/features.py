import pandas as pd
from app.engine.indicators import add_indicators
from app.ml.labels import make_forward_labels

FEATURE_COLUMNS = ["ema50", "ema200", "rsi", "macd", "macd_signal",
                   "relative_volume", "adx", "atr"]

def build_features(frame: pd.DataFrame) -> pd.DataFrame:
    enriched = add_indicators(frame)
    return enriched[FEATURE_COLUMNS].replace([float("inf"), float("-inf")], float("nan"))

def make_labels(frame: pd.DataFrame, horizon: int = 5, round_trip_cost: float = 0.002,
                edge_threshold: float = 0.003) -> pd.Series:
    return make_forward_labels(frame, horizon, round_trip_cost, edge_threshold)
