import argparse
import sqlite3
import time
from contextlib import closing
from functools import lru_cache

from sensorselect.data import LOADERS
from sensorselect.db import connect
from sensorselect.evaluation import METRICS, load_dataset, run_experiment, summarize
from sensorselect.preprocessing import build_preprocessor
from sensorselect.registry import CLASSIFIERS, METHODS

K_GRID = (3, 5, 10, 20, 30, 50, 100)
QUICK_K_GRID = (5, 20)
ABANDONED_AFTER_HOURS = 1


@lru_cache
def usable_sensor_count(dataset: str) -> int:
    X, _, _ = load_dataset(dataset)
    return len(build_preprocessor().fit(X).get_feature_names_out())


def k_values(dataset: str, method: str, quick: bool = False, k: int | None = None) -> list[int | None]:
    spec = METHODS[method]
    if spec.family == "baseline":
        return [None]
    if k is not None:
        return [k]
    n_sensors = usable_sensor_count(dataset)
    limit = spec.max_k or n_sensors
    return [k for k in (QUICK_K_GRID if quick else K_GRID) if k < n_sensors and k <= limit]


def experiment_exists(conn: sqlite3.Connection, dataset: str, method: str, k: int | None, classifier: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM experiments e JOIN datasets d ON d.id = e.dataset_id "
        "WHERE d.name = ? AND e.method = ? AND e.k IS ? AND e.classifier = ? AND e.status = 'done'",
        (dataset, method, k, classifier),
    ).fetchone() is not None


def validate(dataset: str, method: str, k: int | None, classifier: str) -> None:
    if dataset not in LOADERS:
        raise ValueError(f"Bilinmeyen veri seti: {dataset}")
    if method not in METHODS:
        raise ValueError(f"Bilinmeyen yöntem: {method}")
    if classifier not in CLASSIFIERS:
        raise ValueError(f"Bilinmeyen sınıflandırıcı: {classifier}")
    allowed = k_values(dataset, method)
    if k not in allowed:
        raise ValueError(f"Bu yöntem için geçersiz k: {k}. Geçerli değerler: {allowed}")


def create_experiment(conn: sqlite3.Connection, dataset: str, method: str, k: int | None, classifier: str) -> int:
    row = conn.execute("SELECT id FROM datasets WHERE name = ?", (dataset,)).fetchone()
    if row is None:
        raise ValueError(f"Veri seti veritabanında yok: {dataset}. Önce python -m sensorselect.setup çalıştır.")
    return conn.execute(
        "INSERT INTO experiments (dataset_id, method, k, classifier, status) VALUES (?, ?, ?, ?, 'running')",
        (row["id"], method, k, classifier),
    ).lastrowid


def save_results(conn: sqlite3.Connection, experiment_id: int, folds: list[dict]) -> None:
    experiment = conn.execute(
        "SELECT dataset_id, method, k, classifier FROM experiments WHERE id = ?", (experiment_id,)
    ).fetchone()
    dataset_id = experiment["dataset_id"]
    # Aynı ayarla yapılmış eski deney varsa yenisi onun yerine geçer.
    conn.execute(
        "DELETE FROM experiments WHERE dataset_id = ? AND method = ? AND k IS ? AND classifier = ? AND id != ?",
        (*experiment, experiment_id),
    )

    columns = ", ".join(METRICS)
    placeholders = ", ".join("?" for _ in METRICS)
    conn.executemany(
        f"INSERT INTO experiment_results (experiment_id, fold, {columns}) VALUES (?, ?, {placeholders})",
        [(experiment_id, i, *(fold[m] for m in METRICS)) for i, fold in enumerate(folds)],
    )

    sensor_ids = {
        r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM sensors WHERE dataset_id = ?", (dataset_id,))
    }
    # PCA bileşenleri (pca0, pca1, ...) sensör olmadığı için kaydedilmez.
    conn.executemany(
        "INSERT INTO selected_sensors (experiment_id, fold, sensor_id) VALUES (?, ?, ?)",
        [
            (experiment_id, i, sensor_ids[name])
            for i, fold in enumerate(folds)
            for name in fold["sensors"]
            if name in sensor_ids
        ],
    )
    conn.execute(
        "UPDATE experiments SET status = 'done', finished_at = CURRENT_TIMESTAMP WHERE id = ?", (experiment_id,)
    )


def start_experiment(dataset: str, method: str, k: int | None, classifier: str) -> int:
    with closing(connect()) as conn:
        with conn:
            return create_experiment(conn, dataset, method, k, classifier)


def fail_abandoned(hours: int = ABANDONED_AFTER_HOURS) -> int:
    # Sunucu bir deneyin ortasında kapanırsa kayıt sonsuza kadar "running" kalır ve laboratuvar onu bekler.
    with closing(connect()) as conn:
        with conn:
            return conn.execute(
                "UPDATE experiments SET status = 'failed', error = ?, finished_at = CURRENT_TIMESTAMP "
                "WHERE status = 'running' AND created_at < datetime('now', ?)",
                ("Deney yarıda kaldı, sunucu kapanmış olabilir. Yeniden çalıştır.", f"-{hours} hours"),
            ).rowcount


def complete_experiment(experiment_id: int, dataset: str, method: str, k: int | None, classifier: str) -> list[dict] | None:
    try:
        folds = run_experiment(dataset, method, k, classifier)
    except Exception as error:
        with closing(connect()) as conn:
            with conn:
                conn.execute(
                    "UPDATE experiments SET status = 'failed', error = ?, finished_at = CURRENT_TIMESTAMP WHERE id = ?",
                    (str(error), experiment_id),
                )
        print(f"Deney {experiment_id} başarısız: {error}")
        return None
    with closing(connect()) as conn:
        with conn:
            save_results(conn, experiment_id, folds)
    return folds


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Deneyleri çalıştırır ve sonuçları veritabanına yazar.")
    parser.add_argument("--dataset", nargs="+", choices=list(LOADERS), default=list(LOADERS))
    parser.add_argument("--method", nargs="+", choices=list(METHODS), default=list(METHODS))
    parser.add_argument("--k", type=int, default=None, help="Tek bir k. Boşsa k ızgarasının tamamı.")
    parser.add_argument("--classifier", nargs="+", choices=list(CLASSIFIERS), default=list(CLASSIFIERS))
    parser.add_argument("--quick", action="store_true", help="Az katlama, küçük k ızgarası. Sonuç kaydedilmez.")
    parser.add_argument("--resume", action="store_true", help="Veritabanında sonucu olan deneyleri atla.")
    args = parser.parse_args(argv)

    for dataset in args.dataset:
        for method in args.method:
            for k in k_values(dataset, method, args.quick, args.k):
                for classifier in args.classifier:
                    title = f"{dataset} | {method} | k={k or 'tümü'} | {classifier}"
                    if args.resume and not args.quick:
                        with closing(connect()) as conn:
                            if experiment_exists(conn, dataset, method, k, classifier):
                                print(f"{title}: zaten var, atlandı")
                                continue
                    start = time.perf_counter()
                    if args.quick:
                        folds = run_experiment(dataset, method, k, classifier, quick=True)
                    else:
                        experiment_id = start_experiment(dataset, method, k, classifier)
                        folds = complete_experiment(experiment_id, dataset, method, k, classifier)
                    if folds is None:
                        continue
                    s = summarize(folds)
                    print(
                        f"{title}: PR-AUC {s['pr_auc']['mean']:.3f} ± {s['pr_auc']['std']:.3f}, "
                        f"F1 {s['f1']['mean']:.3f}, toplam {time.perf_counter() - start:.0f} sn",
                        flush=True,
                    )


if __name__ == "__main__":
    main()
