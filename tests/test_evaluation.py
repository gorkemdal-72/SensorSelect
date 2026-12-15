from sensorselect.evaluation import METRICS, load_dataset, make_splits, run_experiment, summarize
from tests.test_data import requires_raw

pytestmark = requires_raw


def test_cmapss_splits_never_share_engines():
    _, y, groups = load_dataset("cmapss_fd001")
    splits = make_splits(y, groups)
    tested_engines = []
    for train_idx, test_idx in splits:
        train_engines = set(groups.iloc[train_idx])
        test_engines = set(groups.iloc[test_idx])
        assert train_engines.isdisjoint(test_engines)
        tested_engines += test_engines
    assert sorted(tested_engines) == sorted(groups.unique())


def test_secom_splits_are_stratified_and_repeated():
    _, y, groups = load_dataset("secom")
    assert len(make_splits(y, groups, quick=True)) == 3
    splits = make_splits(y, groups)
    assert len(splits) == 15
    for _, test_idx in splits:
        assert abs(y.iloc[test_idx].mean() - y.mean()) < 0.01


def test_run_experiment_quick_baseline():
    folds = run_experiment("secom", "all", None, "logreg", quick=True)
    assert len(folds) == 3
    for fold in folds:
        assert all(0 <= fold[m] <= 1 for m in METRICS if m != "fit_seconds")
        assert len(fold["sensors"]) > 400
    summary = summarize(folds)
    assert set(summary) == set(METRICS)
