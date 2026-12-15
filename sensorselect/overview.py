from contextlib import closing
from functools import lru_cache

from sensorselect.data import LOADERS
from sensorselect.db import connect
from sensorselect.preprocessing import MISSING_THRESHOLD

HEATMAP_SIZE = 20


def list_datasets() -> list[dict]:
    with closing(connect()) as conn:
        rows = conn.execute("SELECT name, n_samples, n_sensors, failure_rate FROM datasets ORDER BY id")
        return [dict(row) for row in rows]


def dataset_overview(name: str) -> dict:
    with closing(connect()) as conn:
        dataset = conn.execute(
            "SELECT id, n_samples, n_sensors, failure_rate FROM datasets WHERE name = ?", (name,)
        ).fetchone()
        if dataset is None:
            raise KeyError(name)
        sensors = [
            dict(row)
            for row in conn.execute(
                "SELECT name, missing_rate, is_constant FROM sensors WHERE dataset_id = ? ORDER BY id",
                (dataset["id"],),
            )
        ]
    n_failure = round(dataset["n_samples"] * dataset["failure_rate"])
    return {
        "name": name,
        "n_samples": dataset["n_samples"],
        "n_sensors": dataset["n_sensors"],
        "failure_rate": dataset["failure_rate"],
        "class_counts": {"healthy": dataset["n_samples"] - n_failure, "failure": n_failure},
        "n_constant": sum(s["is_constant"] for s in sensors),
        "n_mostly_missing": sum(s["missing_rate"] > MISSING_THRESHOLD for s in sensors),
        "sensors": sensors,
        "correlation": correlation(name),
    }


@lru_cache
def correlation(name: str) -> dict:
    X, y, _ = LOADERS[name]()
    usable = X.loc[:, (X.nunique() > 1) & (X.isna().mean() <= MISSING_THRESHOLD)]
    target_corr = usable.corrwith(y)
    top = target_corr.abs().nlargest(HEATMAP_SIZE).index
    return {
        "sensors": list(top),
        "target_corr": target_corr[top].round(3).tolist(),
        "matrix": usable[top].corr().round(3).values.tolist(),
    }
