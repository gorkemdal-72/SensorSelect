import io
from contextlib import closing
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from sensorselect.config import MODELS_DIR, SEED
from sensorselect.db import connect
from sensorselect.evaluation import load_dataset
from sensorselect.experiment import validate
from sensorselect.registry import METHODS, build_pipeline

DEMO_ENGINES = 20
MAX_CSV_ROWS = 10_000


@lru_cache
def demo_units(dataset: str) -> tuple[int, ...]:
    _, _, groups = load_dataset(dataset)
    if groups is None:
        return ()
    chosen = np.random.default_rng(SEED).choice(groups.unique(), DEMO_ENGINES, replace=False)
    return tuple(sorted(int(unit) for unit in chosen))


def training_data(dataset: str) -> tuple[pd.DataFrame, pd.Series]:
    X, y, groups = load_dataset(dataset)
    if groups is None:
        return X, y
    # Demo motorları canlı izlemede oynatılacak, model onları eğitimde görmemeli.
    seen = ~groups.isin(demo_units(dataset))
    return X[seen], y[seen]


@lru_cache
def load_pipeline(file_name: str):
    return joblib.load(MODELS_DIR / file_name)


def _describe(row) -> dict:
    pipeline = load_pipeline(row["file_path"])
    return {
        "id": row["id"],
        "dataset": row["dataset"],
        "method": row["method"],
        "label": METHODS[row["method"]].label,
        "k": row["k"],
        "classifier": row["classifier"],
        "created_at": row["created_at"],
        "threshold": float(pipeline.named_steps["classify"].best_threshold_),
        "inputs": list(pipeline.feature_names_in_),
        "sensors": list(pipeline[:-1].get_feature_names_out()),
    }


MODEL_QUERY = (
    "SELECT m.id, d.name AS dataset, m.method, m.k, m.classifier, m.file_path, m.created_at "
    "FROM trained_models m JOIN datasets d ON d.id = m.dataset_id"
)


def list_models() -> list[dict]:
    with closing(connect()) as conn:
        rows = conn.execute(f"{MODEL_QUERY} ORDER BY m.id DESC").fetchall()
    return [_describe(row) for row in rows]


def get_model(model_id: int) -> dict:
    with closing(connect()) as conn:
        row = conn.execute(f"{MODEL_QUERY} WHERE m.id = ?", (model_id,)).fetchone()
    if row is None:
        raise KeyError(model_id)
    return _describe(row)


def train_model(dataset: str, method: str, k: int | None, classifier: str) -> dict:
    validate(dataset, method, k, classifier)
    X, y = training_data(dataset)
    pipeline = build_pipeline(method, k, classifier).fit(X, y)

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    with closing(connect()) as conn:
        with conn:
            dataset_row = conn.execute("SELECT id FROM datasets WHERE name = ?", (dataset,)).fetchone()
            if dataset_row is None:
                raise ValueError(f"Veri seti veritabanında yok: {dataset}. Önce python -m sensorselect.ingest çalıştır.")
            # Aynı ayarla eğitilmiş eski model varsa yenisi onun yerine geçer.
            old = conn.execute(
                "SELECT id, file_path FROM trained_models WHERE dataset_id = ? AND method = ? AND k IS ? AND classifier = ?",
                (dataset_row["id"], method, k, classifier),
            ).fetchall()
            conn.executemany("DELETE FROM trained_models WHERE id = ?", [(r["id"],) for r in old])
            model_id = conn.execute(
                "INSERT INTO trained_models (dataset_id, method, k, classifier, file_path) VALUES (?, ?, ?, ?, '')",
                (dataset_row["id"], method, k, classifier),
            ).lastrowid
            file_name = f"model_{model_id}.joblib"
            joblib.dump(pipeline, MODELS_DIR / file_name)
            conn.execute("UPDATE trained_models SET file_path = ? WHERE id = ?", (file_name, model_id))
    _remove_files([r["file_path"] for r in old if r["file_path"] != file_name])
    return get_model(model_id)


def delete_model(model_id: int) -> None:
    with closing(connect()) as conn:
        with conn:
            row = conn.execute("SELECT file_path FROM trained_models WHERE id = ?", (model_id,)).fetchone()
            if row is None:
                raise KeyError(model_id)
            conn.execute("DELETE FROM trained_models WHERE id = ?", (model_id,))
    _remove_files([row["file_path"]])


def _remove_files(file_names: list[str]) -> None:
    for name in file_names:
        (MODELS_DIR / name).unlink(missing_ok=True)
    # SQLite silinen id'yi yeniden verebilir, eski dosya önbellekte kalmasın.
    load_pipeline.cache_clear()


def predict_risk(model: dict, X: pd.DataFrame):
    return load_pipeline(f"model_{model['id']}.joblib").predict_proba(X[model["inputs"]])[:, 1]


def predict_csv(model_id: int, text: str) -> dict:
    model = get_model(model_id)
    try:
        table = pd.read_csv(io.StringIO(text))
    except (pd.errors.ParserError, pd.errors.EmptyDataError) as error:
        raise ValueError(f"CSV okunamadı: {error}")
    if table.empty:
        raise ValueError("CSV'de veri satırı yok.")
    if len(table) > MAX_CSV_ROWS:
        raise ValueError(f"CSV en fazla {MAX_CSV_ROWS} satır olabilir, bu dosyada {len(table)} satır var.")
    missing = [name for name in model["inputs"] if name not in table.columns]
    if missing:
        shown = ", ".join(missing[:10]) + (" …" if len(missing) > 10 else "")
        raise ValueError(f"CSV'de {len(missing)} sütun eksik: {shown}")

    # Sayı olmayan hücreler eksik değer sayılır, ön işlemedeki imputer onları doldurur.
    X = table[model["inputs"]].apply(pd.to_numeric, errors="coerce")
    risk = predict_risk(model, X)
    alarm = risk >= model["threshold"]
    return {
        "model": model,
        "n_rows": len(table),
        "n_alarms": int(alarm.sum()),
        "rows": [{"row": i + 1, "risk": float(r), "alarm": bool(a)} for i, (r, a) in enumerate(zip(risk, alarm))],
    }
