from pathlib import Path
import joblib
import pandas as pd
from sklearn.metrics import classification_report
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier
from app.ml.features import build_features, make_labels

def train_xgboost(frame: pd.DataFrame, output: str = "models/xgb_signal.joblib") -> dict:
    """Chronological holdout baseline. Requires sufficient labeled history.
    For serious evaluation, add rolling walk-forward folds before deployment.
    """
    x = build_features(frame)
    y = make_labels(frame)
    dataset = x.join(y.rename("label")).dropna()
    if len(dataset) < 500:
        raise ValueError("At least 500 labeled observations are required")
    split = int(len(dataset) * 0.8)
    train, test = dataset.iloc[:split], dataset.iloc[split:]
    model = Pipeline([
        ("scale", StandardScaler()),
        ("classifier", XGBClassifier(
            n_estimators=300, max_depth=3, learning_rate=0.03,
            subsample=0.8, colsample_bytree=0.8, objective="multi:softprob",
            num_class=3, eval_metric="mlogloss", random_state=42
        ))
    ])
    model.fit(train[x.columns], train["label"])
    predictions = model.predict(test[x.columns])
    report = classification_report(test["label"], predictions, output_dict=True, zero_division=0)
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": list(x.columns), "classes": ["SHORT","WAIT","LONG"]}, output)
    return {"observations": len(dataset), "train_observations": len(train),
            "test_observations": len(test), "classification_report": report,
            "warning": "Holdout classification metrics are not trading profitability metrics."}
