import pandas as pd
from app.ml.labels import make_forward_labels, SHORT, WAIT, LONG

def test_forward_labels_and_tail_are_missing():
    idx = pd.date_range("2024-01-01", periods=8, freq="h")
    frame = pd.DataFrame({"close":[100,100,100,110,120,120,120,120]}, index=idx)
    labels = make_forward_labels(frame, horizon=2, round_trip_cost=0, edge_threshold=0.01)
    assert labels.iloc[0] == LONG
    assert labels.iloc[3] == WAIT
    assert labels.iloc[-1] is pd.NA or pd.isna(labels.iloc[-1])
