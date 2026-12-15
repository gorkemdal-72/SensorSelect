from contextlib import closing

import numpy as np
import pandas as pd
import pytest

from sensorselect import db
from sensorselect.config import SEED
from sensorselect.evaluation import evaluate_fold, load_dataset, make_splits, run_experiment
from sensorselect.experiment import save_experiment
from sensorselect.registry import build_pipeline
from tests.test_data import requires_raw

pytestmark = requires_raw


@pytest.mark.usefixtures("ingested_db")
def test_save_experiment_replaces_same_config():
    folds = run_experiment("secom", "all", None, "logreg", quick=True)
    with closing(db.connect()) as conn:
        with conn:
            save_experiment(conn, "secom", "all", None, "logreg", folds)
            save_experiment(conn, "secom", "all", None, "logreg", folds)
        count = lambda table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        assert count("experiments") == 1
        assert count("experiment_results") == len(folds)
        assert count("selected_sensors") == sum(len(f["sensors"]) for f in folds)


def test_shuffled_labels_score_like_random():
    # Sağlama: etiketler karıştırılırsa öğrenilecek bir şey kalmaz. PR-AUC arıza oranına düşmeli.
    # Düşmezse bir yerde test bilgisi eğitime sızıyor demektir.
    X, y, groups = load_dataset("secom")
    shuffled = pd.Series(np.random.default_rng(SEED).permutation(y.to_numpy()), index=y.index)
    folds = [
        evaluate_fold(build_pipeline("all", None, "logreg", quick=True), X, shuffled, train_idx, test_idx)
        for train_idx, test_idx in make_splits(shuffled, groups, quick=True)
    ]
    assert np.mean([f["pr_auc"] for f in folds]) < y.mean() + 0.04
