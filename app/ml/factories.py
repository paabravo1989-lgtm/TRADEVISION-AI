def xgboost_trainer(random_state: int = 42):
    """Return a walk-forward trainer compatible with purged_walk_forward."""
    from xgboost import XGBClassifier
    def train(X, y):
        classes = sorted(y.astype(int).unique().tolist())
        if len(classes) < 2:
            raise ValueError("Training fold contains fewer than two classes")
        mapping = {label: idx for idx, label in enumerate(classes)}
        encoded = y.astype(int).map(mapping)
        model = XGBClassifier(
            n_estimators=250, max_depth=3, learning_rate=0.03,
            subsample=0.8, colsample_bytree=0.8,
            objective="multi:softprob" if len(classes) > 2 else "binary:logistic",
            num_class=len(classes) if len(classes) > 2 else None,
            eval_metric="mlogloss", random_state=random_state
        )
        model.fit(X, encoded)
        model.classes_ = model.classes_.astype(int)
        model.original_classes_ = classes
        return _ClassMappedEstimator(model, classes)
    return train

def lightgbm_trainer(random_state: int = 42):
    """Return an optional LightGBM trainer compatible with walk-forward."""
    from lightgbm import LGBMClassifier
    def train(X, y):
        classes = sorted(y.astype(int).unique().tolist())
        if len(classes) < 2:
            raise ValueError("Training fold contains fewer than two classes")
        mapping = {label: idx for idx, label in enumerate(classes)}
        model = LGBMClassifier(
            objective="multiclass" if len(classes) > 2 else "binary",
            n_estimators=250, learning_rate=0.03, num_leaves=15,
            max_depth=4, subsample=0.8, colsample_bytree=0.8,
            random_state=random_state, verbosity=-1
        )
        model.fit(X, y.astype(int).map(mapping))
        return _ClassMappedEstimator(model, classes)
    return train

class _ClassMappedEstimator:
    def __init__(self, estimator, original_classes):
        self.estimator = estimator
        self.classes_ = list(original_classes)
    def predict_proba(self, X):
        return self.estimator.predict_proba(X)
