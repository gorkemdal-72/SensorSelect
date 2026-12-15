import pytest

from sensorselect.evaluation import load_dataset
from sensorselect.experiment import k_values
from sensorselect.preprocessing import build_preprocessor
from sensorselect.registry import METHODS, build_pipeline
from tests.test_data import requires_raw

pytestmark = requires_raw
RANKED = [name for name, m in METHODS.items() if m.family not in ("baseline", "extraction")]


@pytest.fixture(scope="module")
def small_cmapss():
    X, y, _ = load_dataset("cmapss_fd001")
    return X.iloc[:3000], y.iloc[:3000]


@pytest.mark.parametrize("method", RANKED)
def test_ranking_is_a_full_order_of_sensors(method, small_cmapss):
    X, y = small_cmapss
    Xp = build_preprocessor().fit_transform(X)
    ranking = METHODS[method].build(5).rank(Xp, y)
    assert sorted(ranking) == sorted(Xp.columns)


@pytest.mark.parametrize("method", RANKED + ["pca"])
def test_pipeline_keeps_exactly_k_features(method, small_cmapss):
    X, y = small_cmapss
    pipeline = build_pipeline(method, 5, "logreg", quick=True).fit(X, y)
    names = list(pipeline[:-1].get_feature_names_out())
    assert len(names) == 5
    if METHODS[method].family != "extraction":
        assert set(names) <= set(X.columns)


def test_k_grid_respects_sensor_count_and_wrapper_limit():
    assert k_values("cmapss_fd001", "anova") == [3, 5, 10]
    assert k_values("secom", "sfs") == [3, 5, 10, 20, 30]
    assert k_values("secom", "all") == [None]
