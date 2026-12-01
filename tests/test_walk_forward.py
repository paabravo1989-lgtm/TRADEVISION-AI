import pandas as pd
from app.ml.walk_forward import purged_walk_forward

class DummyModel:
    classes_ = [0, 1, 2]
    def predict_proba(self, X):
        return [[0.2, 0.6, 0.2] for _ in range(len(X))]

def trainer(X, y):
    assert X.index.max() < y.index.max() if hasattr(y, "index") else True
    return DummyModel()

def test_walk_forward_runs_on_sufficient_data():
    n = 1500
    idx = pd.date_range("2020-01-01", periods=n, freq="h")
    close = pd.Series([100 + i*0.02 + (i%13)*0.1 for i in range(n)], index=idx)
    frame = pd.DataFrame({"open":close,"high":close+1,"low":close-1,"close":close,"volume":1000+(close%7)*100}, index=idx)
    folds = purged_walk_forward(frame, trainer, horizon=5, train_size=500, test_size=100)
    assert len(folds) > 0
    assert folds[0]["train_end"] < folds[0]["test_start"]
