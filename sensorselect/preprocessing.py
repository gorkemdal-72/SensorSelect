import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.feature_selection import VarianceThreshold
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

MISSING_THRESHOLD = 0.5


class DropMostlyMissing(TransformerMixin, BaseEstimator):
    def __init__(self, threshold: float = MISSING_THRESHOLD):
        self.threshold = threshold

    def fit(self, X: pd.DataFrame, y=None):
        self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        self.n_features_in_ = X.shape[1]
        self.keep_ = X.columns[X.isna().mean() <= self.threshold]
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        return X[self.keep_]

    def get_feature_names_out(self, input_features=None):
        return np.asarray(self.keep_, dtype=object)


def build_preprocessor() -> Pipeline:
    return Pipeline([
        ("drop_missing", DropMostlyMissing()),
        ("impute", SimpleImputer(strategy="median")),
        ("drop_constant", VarianceThreshold(0.0)),
        ("scale", StandardScaler()),
    ]).set_output(transform="pandas")
