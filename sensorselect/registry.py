from collections.abc import Callable
from dataclasses import dataclass

from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import TunedThresholdClassifierCV
from sklearn.pipeline import Pipeline

from sensorselect import selectors
from sensorselect.config import SEED
from sensorselect.preprocessing import build_preprocessor

CLASSIFIERS = {
    "logreg": lambda quick: LogisticRegression(class_weight="balanced", max_iter=2000),
    "rf": lambda quick: RandomForestClassifier(
        n_estimators=50 if quick else 200, class_weight="balanced", n_jobs=-1, random_state=SEED
    ),
}

@dataclass(frozen=True)
class Method:
    label: str
    family: str
    build: Callable[[int | None], object]
    max_k: int | None = None


def ranked(rank: selectors.Ranking) -> Callable[[int | None], selectors.RankSelector]:
    return lambda k: selectors.RankSelector(rank, k)


METHODS = {
    "all": Method("Tüm sensörler (baseline)", "baseline", lambda k: "passthrough"),
    "anova": Method("ANOVA F-testi", "filter", ranked(selectors.rank_anova)),
    "mutual_info": Method("Mutual information", "filter", ranked(selectors.rank_mutual_info)),
    "correlation": Method("Korelasyonla gereksiz eleme", "filter", ranked(selectors.rank_correlation)),
    "rfe": Method("RFE", "wrapper", ranked(selectors.rank_rfe), selectors.WRAPPER_MAX_K),
    "sfs": Method("Sequential Forward Selection", "wrapper", ranked(selectors.rank_forward), selectors.WRAPPER_MAX_K),
    "l1": Method("L1 (Lasso) lojistik regresyon", "embedded", ranked(selectors.rank_l1)),
    "rf_importance": Method("Random Forest önemi", "embedded", ranked(selectors.rank_rf_importance)),
    "permutation": Method("Permütasyon önemi", "embedded", ranked(selectors.rank_permutation)),
    "pca": Method("PCA (çıkarım, seçim değil)", "extraction", lambda k: PCA(n_components=k, random_state=SEED)),
}


def build_pipeline(method: str, k: int | None, classifier: str, quick: bool = False) -> Pipeline:
    return Pipeline([
        ("preprocess", build_preprocessor()),
        ("select", METHODS[method].build(k)),
        # Karar eşiği, eğitim katlamasının içinde 3 katlamalı iç CV ile F1'i en yükseltecek şekilde seçilir.
        # shortcut: iç CV motor gruplarını bilmez, C-MAPSS'te eşik biraz iyimser seçilebilir (test yine temiz).
        ("classify", TunedThresholdClassifierCV(
            CLASSIFIERS[classifier](quick), scoring="f1", cv=3, random_state=SEED
        )),
    ]).set_output(transform="pandas")
