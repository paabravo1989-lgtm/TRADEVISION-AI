from collections.abc import Callable
import numpy as np
import pandas as pd
from app.ml.features import build_features
from app.ml.labels import make_forward_labels

def purged_walk_forward(frame: pd.DataFrame, trainer: Callable, horizon: int = 5,
                        train_size: int = 1000, test_size: int = 200,
                        step_size: int | None = None, cost: float = 0.002,
                        edge_threshold: float = 0.003) -> list[dict]:
    """Expanding-window walk-forward. A horizon-sized purge prevents training labels
    from reaching into the following test segment. trainer(X_train, y_train) returns
    a fitted estimator supporting predict_proba.
    """
    if horizon < 1 or train_size < 100 or test_size < 1:
        raise ValueError("Invalid walk-forward sizes")
    step_size = test_size if step_size is None else step_size
    if step_size < 1:
        raise ValueError("step_size must be positive")
    x = build_features(frame)
    y = make_forward_labels(frame, horizon, cost, edge_threshold)
    data = x.join(y.rename("target")).replace([np.inf, -np.inf], np.nan).dropna()
    results = []
    first_test = train_size + horizon
    for test_start in range(first_test, len(data), step_size):
        train_end = test_start - horizon
        test_end = min(test_start + test_size, len(data))
        train = data.iloc[:train_end]
        test = data.iloc[test_start:test_end]
        if len(train) < train_size or test.empty or train["target"].nunique() < 2:
            continue
        model = trainer(train[x.columns], train["target"].astype(int))
        probabilities = model.predict_proba(test[x.columns])
        classes = list(model.classes_)
        pred = np.asarray(classes)[np.argmax(probabilities, axis=1)]
        results.append({
            "train_start": str(train.index[0]), "train_end": str(train.index[-1]),
            "test_start": str(test.index[0]), "test_end": str(test.index[-1]),
            "train_rows": len(train), "test_rows": len(test),
            "y_true": test["target"].astype(int).tolist(),
            "y_pred": pred.astype(int).tolist(),
            "probabilities": np.asarray(probabilities, dtype=float).tolist(), "classes": classes
        })
    return results
