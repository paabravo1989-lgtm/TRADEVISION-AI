def train_lightgbm(X_train, y_train, random_state: int = 42):
    """Optional LightGBM baseline. Install lightgbm from requirements first."""
    from lightgbm import LGBMClassifier
    model = LGBMClassifier(
        objective="multiclass", n_estimators=300, learning_rate=0.03,
        num_leaves=15, max_depth=4, subsample=0.8, colsample_bytree=0.8,
        random_state=random_state, verbosity=-1
    )
    return model.fit(X_train, y_train)
