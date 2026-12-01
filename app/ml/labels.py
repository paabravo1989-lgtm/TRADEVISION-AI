import pandas as pd

SHORT, WAIT, LONG = 0, 1, 2

def make_forward_labels(frame: pd.DataFrame, horizon: int = 5,
                        round_trip_cost: float = 0.002,
                        edge_threshold: float = 0.003) -> pd.Series:
    """Research labels based on close-to-future-close return net of assumed costs.
    0=SHORT, 1=WAIT, 2=LONG. Last horizon rows remain missing.
    """
    if horizon < 1 or round_trip_cost < 0 or edge_threshold < 0:
        raise ValueError("Invalid label parameters")
    future_return = frame["close"].shift(-horizon) / frame["close"] - 1
    threshold = round_trip_cost + edge_threshold
    labels = pd.Series(WAIT, index=frame.index, dtype="Int64")
    labels.loc[future_return > threshold] = LONG
    labels.loc[future_return < -threshold] = SHORT
    labels.loc[future_return.isna()] = pd.NA
    return labels
