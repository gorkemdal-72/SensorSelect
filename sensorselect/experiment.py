import argparse
import sqlite3
from contextlib import closing

from sensorselect.data import LOADERS
from sensorselect.db import connect
from sensorselect.evaluation import METRICS, run_experiment, summarize
from sensorselect.registry import CLASSIFIERS, METHODS


def save_experiment(
    conn: sqlite3.Connection, dataset: str, method: str, k: int | None, classifier: str, folds: list[dict]
) -> int:
    row = conn.execute("SELECT id FROM datasets WHERE name = ?", (dataset,)).fetchone()
    if row is None:
        raise ValueError(f"Veri seti veritabanında yok: {dataset}. Önce python -m sensorselect.ingest çalıştır.")
    dataset_id = row["id"]
    # Aynı ayarla yapılmış eski deney varsa yenisi onun yerine geçer.
    conn.execute(
        "DELETE FROM experiments WHERE dataset_id = ? AND method = ? AND k IS ? AND classifier = ?",
        (dataset_id, method, k, classifier),
    )
    experiment_id = conn.execute(
        "INSERT INTO experiments (dataset_id, method, k, classifier, status, finished_at) "
        "VALUES (?, ?, ?, ?, 'done', CURRENT_TIMESTAMP)",
        (dataset_id, method, k, classifier),
    ).lastrowid

    columns = ", ".join(METRICS)
    placeholders = ", ".join("?" for _ in METRICS)
    conn.executemany(
        f"INSERT INTO experiment_results (experiment_id, fold, {columns}) VALUES (?, ?, {placeholders})",
        [(experiment_id, i, *(fold[m] for m in METRICS)) for i, fold in enumerate(folds)],
    )

    sensor_ids = {
        r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM sensors WHERE dataset_id = ?", (dataset_id,))
    }
    conn.executemany(
        "INSERT INTO selected_sensors (experiment_id, fold, sensor_id) VALUES (?, ?, ?)",
        [(experiment_id, i, sensor_ids[name]) for i, fold in enumerate(folds) for name in fold["sensors"]],
    )
    return experiment_id


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Deneyleri çalıştırır ve sonuçları veritabanına yazar.")
    parser.add_argument("--dataset", nargs="+", choices=list(LOADERS), default=list(LOADERS))
    parser.add_argument("--method", nargs="+", choices=list(METHODS), default=["all"])
    parser.add_argument("--k", type=int, default=None, help="Seçilecek sensör sayısı. Boşsa tüm sensörler.")
    parser.add_argument("--classifier", nargs="+", choices=list(CLASSIFIERS), default=list(CLASSIFIERS))
    parser.add_argument("--quick", action="store_true", help="Az katlama, küçük model. Sonuç kaydedilmez.")
    args = parser.parse_args(argv)

    for dataset in args.dataset:
        for method in args.method:
            for classifier in args.classifier:
                folds = run_experiment(dataset, method, args.k, classifier, args.quick)
                s = summarize(folds)
                print(
                    f"{dataset} | {method} | k={args.k or 'tümü'} | {classifier}: "
                    f"PR-AUC {s['pr_auc']['mean']:.3f} ± {s['pr_auc']['std']:.3f}, "
                    f"ROC-AUC {s['roc_auc']['mean']:.3f}, F1 {s['f1']['mean']:.3f}, "
                    f"katlama başına {s['fit_seconds']['mean']:.1f} sn"
                )
                if not args.quick:
                    with closing(connect()) as conn:
                        with conn:
                            save_experiment(conn, dataset, method, args.k, classifier, folds)


if __name__ == "__main__":
    main()
