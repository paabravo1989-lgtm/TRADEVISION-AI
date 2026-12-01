from pathlib import Path
import joblib
import pandas as pd
from sklearn.metrics import classification_report
from xgboost import XGBClassifier
from app.ml.features import build_features, make_labels

def train_xgboost(frame: pd.DataFrame, output: str = "models/xgb_signal.joblib") -> dict:
    """Chronological holdout baseline; not a profitability test."""
    x = build_features(frame)
    y = make_labels(frame)
    dataset = x.join(y.rename("label")).replace([float("inf"), float("-inf")], float("nan")).dropna()
    if len(dataset) < 500:
        raise ValueError("At least 500 labeled observations are required")
    split = int(len(dataset) * 0.8)
    train, test = dataset.iloc[:split], dataset.iloc[split:]
    classes = sorted(train["label"].astype(int).unique().tolist())
    if len(classes) < 2:
        raise ValueError("Training window contains fewer than two classes")
    # Map observed classes to contiguous indices for XGBoost; persist mapping.
    mapping = {original: encoded for encoded, original in enumerate(classes)}
    y_train = train["label"].astype(int).map(mapping)
    model = XGBClassifier(
        n_estimators=300, max_depth=3, learning_rate=0.03,
        subsample=0.8, colsample_bytree=0.8,
        objective="multi:softprob" if len(classes) > 2 else "binary:logistic",
        num_class=len(classes) if len(classes) > 2 else None,
        eval_metric="mlogloss", random_state=42
    )
    model.fit(train[x.columns], y_train)
    predictions_encoded = model.predict(test[x.columns]).astype(int)
    inverse = {v:k for k,v in mapping.items()}
    predictions = [inverse.get(int(v), classes[0]) for v in predictions_encoded]
    report = classification_report(test["label"].astype(int), predictions,
                                   labels=sorted(set(classes) | set(test["label"].astype(int))),
                                   output_dict=True, zero_division=0)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": list(x.columns),
                 "class_mapping": mapping}, output)
    return {"observations": len(dataset), "train_observations": len(train),
            "test_observations": len(test), "classification_report": report,
            "warning": "Holdout classification metrics are not trading profitability metrics."}
