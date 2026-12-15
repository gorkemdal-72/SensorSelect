from contextlib import closing

import numpy as np
import pandas as pd
import pytest

from sensorselect import db
from sensorselect.config import SEED
from sensorselect.evaluation import evaluate_fold, load_dataset, make_splits, run_experiment
from sensorselect.experiment import create_experiment, save_results
from sensorselect.registry import build_pipeline
from tests.test_data import requires_raw

pytestmark = requires_raw


@pytest.mark.usefixtures("ingested_db")
def test_save_results_replaces_same_config():
    folds = run_experiment("secom", "all", None, "logreg", quick=True)
    with closing(db.connect()) as conn:
        for _ in range(2):
            with conn:
                experiment_id = create_experiment(conn, "secom", "all", None, "logreg")
                save_results(conn, experiment_id, folds)
        count = lambda sql: conn.execute(sql, (experiment_id,)).fetchone()[0]
        same_config = "SELECT COUNT(*) FROM experiments WHERE method = 'all' AND classifier = 'logreg' AND id <= ?"
        assert count(same_config) == 1
        assert count("SELECT COUNT(*) FROM experiment_results WHERE experiment_id = ?") == len(folds)
        assert count("SELECT COUNT(*) FROM selected_sensors WHERE experiment_id = ?") == sum(
            len(f["sensors"]) for f in folds
        )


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
