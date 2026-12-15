from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import TunedThresholdClassifierCV
from sklearn.pipeline import Pipeline

from sensorselect.config import SEED
from sensorselect.preprocessing import build_preprocessor

CLASSIFIERS = {
    "logreg": lambda quick: LogisticRegression(class_weight="balanced", max_iter=2000),
    "rf": lambda quick: RandomForestClassifier(
        n_estimators=50 if quick else 200, class_weight="balanced", n_jobs=-1, random_state=SEED
    ),
}

# Her yöntem k alır ve bir seçici döndürür. Aşama 3'te seçim yöntemleri buraya eklenecek.
METHODS = {
    "all": lambda k: "passthrough",
}


def build_pipeline(method: str, k: int | None, classifier: str, quick: bool = False) -> Pipeline:
    return Pipeline([
        ("preprocess", build_preprocessor()),
        ("select", METHODS[method](k)),
        # Karar eşiği, eğitim katlamasının içinde 3 katlamalı iç CV ile F1'i en yükseltecek şekilde seçilir.
        # shortcut: iç CV motor gruplarını bilmez, C-MAPSS'te eşik biraz iyimser seçilebilir (test yine temiz).
        ("classify", TunedThresholdClassifierCV(
            CLASSIFIERS[classifier](quick), scoring="f1", cv=3, random_state=SEED
        )),
    ]).set_output(transform="pandas")
