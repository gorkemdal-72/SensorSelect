import time
from functools import lru_cache

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, balanced_accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import GroupKFold, RepeatedStratifiedKFold
from sklearn.pipeline import Pipeline

from sensorselect.config import SEED
from sensorselect.data import LOADERS
from sensorselect.registry import build_pipeline

N_SPLITS = 5
N_REPEATS = 3
QUICK_SPLITS = 3
METRICS = ["pr_auc", "roc_auc", "f1", "balanced_accuracy", "fit_seconds"]


@lru_cache
def load_dataset(name: str):
    return LOADERS[name]()


def make_splits(y: pd.Series, groups: pd.Series | None, quick: bool = False) -> list:
    n_splits = QUICK_SPLITS if quick else N_SPLITS
    placeholder = np.zeros(len(y))
    if groups is None:
        cv = RepeatedStratifiedKFold(n_splits=n_splits, n_repeats=1 if quick else N_REPEATS, random_state=SEED)
        return list(cv.split(placeholder, y))
    return list(GroupKFold(n_splits=n_splits).split(placeholder, y, groups))


def evaluate_fold(pipeline: Pipeline, X: pd.DataFrame, y: pd.Series, train_idx, test_idx) -> dict:
    start = time.perf_counter()
    pipeline.fit(X.iloc[train_idx], y.iloc[train_idx])
    fit_seconds = time.perf_counter() - start

    X_test, y_test = X.iloc[test_idx], y.iloc[test_idx]
    proba = pipeline.predict_proba(X_test)[:, 1]
    predicted = pipeline.predict(X_test)
    return {
        "pr_auc": average_precision_score(y_test, proba),
        "roc_auc": roc_auc_score(y_test, proba),
        "f1": f1_score(y_test, predicted, zero_division=0),
        "balanced_accuracy": balanced_accuracy_score(y_test, predicted),
        "fit_seconds": fit_seconds,
        "threshold": float(pipeline.named_steps["classify"].best_threshold_),
        "sensors": list(pipeline[:-1].get_feature_names_out()),
    }


def run_experiment(dataset: str, method: str, k: int | None, classifier: str, quick: bool = False) -> list[dict]:
    X, y, groups = load_dataset(dataset)
    return [
        # Her katlama için sıfırdan bir pipeline kurulur, önceki katlamadan hiçbir şey taşınmaz.
        evaluate_fold(build_pipeline(method, k, classifier, quick), X, y, train_idx, test_idx)
        for train_idx, test_idx in make_splits(y, groups, quick)
    ]


def summarize(folds: list[dict]) -> dict:
    return pd.DataFrame(folds)[METRICS].agg(["mean", "std"]).to_dict()
