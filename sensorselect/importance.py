import math
from contextlib import closing
from itertools import combinations

import numpy as np
import pandas as pd

from sensorselect.db import connect
from sensorselect.registry import METHODS

# Sıralamalar sınıflandırıcıdan bağımsız: aynı katlamada logreg ve rf aynı sensörleri alır.
SELECTION_CLASSIFIER = "logreg"
DEFAULT_K = 10
TOP_SENSORS = 30


def jaccard(a: set, b: set) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 1.0


def stability(fold_sets: list[set]) -> float:
    return float(np.mean([jaccard(a, b) for a, b in combinations(fold_sets, 2)]))


def sensor_importance(dataset: str, k: int | None = None) -> dict:
    with closing(connect()) as conn:
        if conn.execute("SELECT 1 FROM datasets WHERE name = ?", (dataset,)).fetchone() is None:
            raise KeyError(dataset)
        available_k = [
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT e.k FROM experiments e JOIN datasets d ON d.id = e.dataset_id "
                "JOIN selected_sensors ss ON ss.experiment_id = e.id "
                "WHERE d.name = ? AND e.classifier = ? AND e.k IS NOT NULL AND e.status = 'done' ORDER BY e.k",
                (dataset, SELECTION_CLASSIFIER),
            )
        ]
        if k is None and available_k:
            k = DEFAULT_K if DEFAULT_K in available_k else available_k[-1]
        rows = pd.read_sql(
            "SELECT e.method, ss.fold, s.name FROM experiments e JOIN datasets d ON d.id = e.dataset_id "
            "JOIN selected_sensors ss ON ss.experiment_id = e.id JOIN sensors s ON s.id = ss.sensor_id "
            "WHERE d.name = ? AND e.k = ? AND e.classifier = ? AND e.status = 'done'",
            conn,
            params=(dataset, k, SELECTION_CLASSIFIER),
        )

    methods = [name for name in METHODS if name in set(rows["method"])]
    n_folds = rows.groupby("method")["fold"].nunique()
    frequency = (rows.groupby(["name", "method"]).size().unstack(fill_value=0) / n_folds).reindex(
        columns=methods, fill_value=0
    )
    # Bir yöntem bir sensörü katlamaların en az yarısında seçtiyse o sensöre "oy" vermiş sayılır.
    votes = (frequency >= 0.5).sum(axis=1)
    ranked = frequency.assign(votes=votes, mean=frequency.mean(axis=1)).sort_values(
        ["votes", "mean"], ascending=False
    )
    core_limit = math.ceil(len(methods) / 2)
    return {
        "k": k,
        "available_k": available_k,
        "methods": [
            {
                "name": name,
                "label": METHODS[name].label,
                "family": METHODS[name].family,
                "stability": stability([set(g["name"]) for _, g in rows[rows["method"] == name].groupby("fold")]),
                "n_folds": int(n_folds[name]),
            }
            for name in methods
        ],
        "sensors": [
            {"name": name, "votes": int(row["votes"]), "frequency": [round(row[m], 3) for m in methods]}
            for name, row in ranked.head(TOP_SENSORS).iterrows()
        ],
        "core": [name for name, v in ranked["votes"].items() if methods and v >= core_limit],
        "core_limit": core_limit,
    }
