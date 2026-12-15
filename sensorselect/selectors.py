from collections.abc import Callable

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import RFE, SelectorMixin, f_classif, mutual_info_classif
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split

from sensorselect.config import SEED

PREFILTER_SIZE = 50
WRAPPER_MAX_K = 30
REDUNDANCY_LIMIT = 0.9

Ranking = Callable[[pd.DataFrame, pd.Series], list[str]]


def _by_score(X: pd.DataFrame, scores) -> list[str]:
    order = np.argsort(-np.nan_to_num(np.asarray(scores, dtype=float)), kind="stable")
    return list(X.columns[order])


def _logreg() -> LogisticRegression:
    return LogisticRegression(class_weight="balanced", max_iter=2000)


def rank_anova(X: pd.DataFrame, y: pd.Series) -> list[str]:
    return _by_score(X, f_classif(X, y)[0])


def rank_mutual_info(X: pd.DataFrame, y: pd.Series) -> list[str]:
    return _by_score(X, mutual_info_classif(X, y, random_state=SEED))


def rank_correlation(X: pd.DataFrame, y: pd.Series) -> list[str]:
    # Arızayla ilişkisi güçlüden zayıfa gezilir; seçilmiş bir sensörün neredeyse kopyası olanlar sona atılır.
    target = X.corrwith(y).abs().fillna(0).sort_values(ascending=False, kind="stable")
    pairwise = X.corr().abs()
    kept, redundant = [], []
    for name in target.index:
        is_copy = (pairwise.loc[name, kept] > REDUNDANCY_LIMIT).any()
        (redundant if is_copy else kept).append(name)
    return kept + redundant


def rank_rfe(X: pd.DataFrame, y: pd.Series) -> list[str]:
    candidates = rank_anova(X, y)
    pool = X[candidates[:PREFILTER_SIZE]]
    rfe = RFE(_logreg(), n_features_to_select=1, step=1).fit(pool, y)
    return _by_score(pool, -rfe.ranking_) + candidates[PREFILTER_SIZE:]


def rank_forward(X: pd.DataFrame, y: pd.Series) -> list[str]:
    candidates = rank_anova(X, y)
    remaining = candidates[:PREFILTER_SIZE]
    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED)
    # shortcut: iç CV motor gruplarını bilmez; C-MAPSS'te seçim biraz iyimser olabilir (test yine temiz).
    chosen = []
    while remaining and len(chosen) < WRAPPER_MAX_K:
        scores = [
            cross_val_score(_logreg(), X[chosen + [name]], y, cv=cv, scoring="average_precision").mean()
            for name in remaining
        ]
        chosen.append(remaining.pop(int(np.argmax(scores))))
    return chosen + remaining + candidates[PREFILTER_SIZE:]


def rank_l1(X: pd.DataFrame, y: pd.Series) -> list[str]:
    # l1_ratio=1 saf L1 (Lasso) cezası; alpha büyüdükçe daha çok katsayı sıfıra iner.
    model = LogisticRegression(l1_ratio=1.0, alpha=10.0, class_weight="balanced", max_iter=2000)
    return _by_score(X, np.abs(model.fit(X, y).coef_[0]))


def _forest(n_estimators: int) -> RandomForestClassifier:
    return RandomForestClassifier(n_estimators=n_estimators, class_weight="balanced", n_jobs=-1, random_state=SEED)


def rank_rf_importance(X: pd.DataFrame, y: pd.Series) -> list[str]:
    return _by_score(X, _forest(200).fit(X, y).feature_importances_)


def rank_permutation(X: pd.DataFrame, y: pd.Series) -> list[str]:
    # Önem, eğitim katlamasından ayrılan bir doğrulama parçasında ölçülür; test katlaması hiç kullanılmaz.
    X_fit, X_val, y_fit, y_val = train_test_split(X, y, test_size=0.25, stratify=y, random_state=SEED)
    model = _forest(100).fit(X_fit, y_fit)
    result = permutation_importance(
        model, X_val, y_val, scoring="average_precision", n_repeats=5, random_state=SEED, n_jobs=-1
    )
    return _by_score(X, result.importances_mean)


_RANKING_CACHE: dict[tuple, list[str]] = {}


def cached_ranking(rank: Ranking, X: pd.DataFrame, y: pd.Series) -> list[str]:
    # Aynı eğitim katlaması farklı k değerleri ve sınıflandırıcılar için tekrar gelir; sıralama bir kez hesaplanır.
    key = (rank.__name__, joblib.hash(X), joblib.hash(y))
    if key not in _RANKING_CACHE:
        _RANKING_CACHE[key] = rank(X, y)
    return _RANKING_CACHE[key]


class RankSelector(SelectorMixin, BaseEstimator):
    def __init__(self, rank: Ranking, k: int):
        self.rank = rank
        self.k = k

    def fit(self, X: pd.DataFrame, y: pd.Series):
        self.feature_names_in_ = np.asarray(X.columns, dtype=object)
        self.n_features_in_ = X.shape[1]
        self.ranking_ = cached_ranking(self.rank, X, y)
        top = set(self.ranking_[: self.k])
        self.support_ = np.array([name in top for name in X.columns])
        return self

    def _get_support_mask(self):
        return self.support_
