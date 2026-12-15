import pytest

from sensorselect.data import LOADERS
from sensorselect.registry import CLASSIFIERS, build_pipeline
from tests.test_data import requires_raw


@requires_raw
@pytest.mark.parametrize("classifier", CLASSIFIERS)
def test_baseline_pipeline_fits_and_predicts(classifier):
    X, y, _ = LOADERS["secom"]()
    pipeline = build_pipeline("all", None, classifier, quick=True)
    pipeline.fit(X.iloc[:1000], y.iloc[:1000])

    proba = pipeline.predict_proba(X.iloc[1000:])[:, 1]
    assert proba.shape == (len(X) - 1000,)
    assert ((proba >= 0) & (proba <= 1)).all()
    tuned = pipeline.named_steps["classify"]
    assert tuned.estimator.class_weight == "balanced"
    assert 0 < tuned.best_threshold_ < 1
    assert list(pipeline[:-1].get_feature_names_out()) == list(pipeline.named_steps["preprocess"].get_feature_names_out())
