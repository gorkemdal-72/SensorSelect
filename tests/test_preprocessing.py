import numpy as np

from sensorselect.data import LOADERS
from sensorselect.preprocessing import MISSING_THRESHOLD, build_preprocessor
from tests.test_data import requires_raw


@requires_raw
def test_preprocessor_learns_only_from_train():
    X, _, _ = LOADERS["secom"]()
    train, test = X.iloc[:1000], X.iloc[1000:]
    preprocessor = build_preprocessor().fit(train)
    out = preprocessor.transform(test)

    kept = preprocessor.named_steps["drop_missing"].keep_
    assert list(kept) == list(train.columns[train.isna().mean() <= MISSING_THRESHOLD])
    np.testing.assert_allclose(preprocessor.named_steps["impute"].statistics_, train[kept].median())
    assert not out.isna().any().any()
    assert set(out.columns) <= set(kept)
