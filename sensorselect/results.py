from contextlib import closing

import pandas as pd

from sensorselect.db import connect
from sensorselect.evaluation import METRICS
from sensorselect.experiment import k_values
from sensorselect.registry import METHODS


def _json_records(df: pd.DataFrame) -> list[dict]:
    return [
        {key: None if pd.isna(value) else getattr(value, "item", lambda: value)() for key, value in row.items()}
        for row in df.to_dict("records")
    ]


def list_methods() -> list[dict]:
    return [{"name": name, "label": m.label, "family": m.family} for name, m in METHODS.items()]


def dataset_results(dataset: str, classifier: str) -> dict:
    with closing(connect()) as conn:
        row = conn.execute("SELECT id, failure_rate FROM datasets WHERE name = ?", (dataset,)).fetchone()
        if row is None:
            raise KeyError(dataset)
        folds = pd.read_sql(
            f"SELECT e.id, e.method, e.k, e.classifier, {', '.join('r.' + m for m in METRICS)} "
            "FROM experiments e JOIN experiment_results r ON r.experiment_id = e.id "
            "WHERE e.dataset_id = ? AND e.status = 'done'",
            conn,
            params=(row["id"],),
        )
        running = [
            dict(r)
            for r in conn.execute(
                "SELECT id, method, k FROM experiments WHERE dataset_id = ? AND classifier = ? AND status = 'running'",
                (row["id"], classifier),
            )
        ]
        failed = [
            dict(r)
            for r in conn.execute(
                "SELECT method, k, error FROM experiments WHERE dataset_id = ? AND classifier = ? AND status = 'failed'",
                (row["id"], classifier),
            )
        ]
    summary = folds.groupby(["id", "method", "k", "classifier"], dropna=False)[METRICS].agg(["mean", "std"])
    summary.columns = [f"{metric}_{stat}" for metric, stat in summary.columns]
    summary = summary.reset_index()
    summary["k"] = summary["k"].astype("Int64")
    selected = summary[summary["classifier"] == classifier]
    return {
        "failure_rate": row["failure_rate"],
        "results": _json_records(selected),
        "running": running,
        "failed": failed,
        "methods_summary": method_summary(selected, summary),
        "k_options": {name: k_values(dataset, name) for name in METHODS},
    }


def method_summary(selected: pd.DataFrame, all_classifiers: pd.DataFrame) -> list[dict]:
    baseline = selected[selected["method"] == "all"]
    # "Yeterli k": PR-AUC'u baseline ortalamasının bir standart sapma altına kadar inen en küçük k.
    target = (baseline["pr_auc_mean"] - baseline["pr_auc_std"]).iloc[0] if len(baseline) else None
    rows = []
    for name, spec in METHODS.items():
        group = selected[selected["method"] == name]
        if group.empty:
            continue
        best = group.loc[group["pr_auc_mean"].idxmax()]
        sufficient = group.loc[group["pr_auc_mean"] >= target, "k"].min() if target is not None else None
        # shortcut: sıralamalar katlama başına önbelleğe alındığı için yalnızca ilk çalışan ayar seçim süresini öder.
        # En uzun süre, seçim + eğitimin gerçek maliyetine en yakın değerdir.
        seconds = all_classifiers.loc[all_classifiers["method"] == name, "fit_seconds_mean"].max()
        rows.append({
            "method": name,
            "label": spec.label,
            "family": spec.family,
            "best_k": best["k"],
            "best_pr_auc": best["pr_auc_mean"],
            "best_pr_auc_std": best["pr_auc_std"],
            "sufficient_k": sufficient,
            "fit_seconds": seconds,
        })
    return _json_records(pd.DataFrame(rows))


def experiment_detail(experiment_id: int) -> dict:
    with closing(connect()) as conn:
        experiment = conn.execute(
            "SELECT e.id, d.name AS dataset, e.method, e.k, e.classifier, e.status, e.error "
            "FROM experiments e JOIN datasets d ON d.id = e.dataset_id WHERE e.id = ?",
            (experiment_id,),
        ).fetchone()
        if experiment is None:
            raise KeyError(experiment_id)
        n_folds = conn.execute(
            "SELECT COUNT(*) FROM experiment_results WHERE experiment_id = ?", (experiment_id,)
        ).fetchone()[0]
        sensors = [
            dict(r)
            for r in conn.execute(
                "SELECT s.name, COUNT(*) AS folds FROM selected_sensors ss JOIN sensors s ON s.id = ss.sensor_id "
                "WHERE ss.experiment_id = ? GROUP BY s.id ORDER BY folds DESC, s.id",
                (experiment_id,),
            )
        ]
    return {**dict(experiment), "n_folds": n_folds, "sensors": sensors}
