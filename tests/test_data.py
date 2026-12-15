import pytest

from sensorselect import data

requires_raw = pytest.mark.skipif(
    not (data.SECOM_DATA_PATH.exists() and data.CMAPSS_TRAIN_PATH.exists()),
    reason="Ham veri data/raw/ altında yok",
)


@requires_raw
def test_load_secom_shape_and_labels():
    X, y = data.load_secom()
    assert X.shape == (1567, 590)
    assert set(y.unique()) == {0, 1}
    assert y.sum() == 104


@requires_raw
def test_load_cmapss_failure_window():
    df = data.load_cmapss()
    assert len(df) == 20631
    assert df["unit"].nunique() == 100
    per_unit = df.groupby("unit")
    assert (per_unit["rul"].min() == 0).all()
    assert (per_unit["failure"].sum() == data.FAILURE_WINDOW + 1).all()


@requires_raw
def test_loaders_return_groups_only_for_cmapss():
    _, _, secom_groups = data.LOADERS["secom"]()
    X, y, groups = data.LOADERS["cmapss_fd001"]()
    assert secom_groups is None
    assert len(X) == len(y) == len(groups)
    assert groups.nunique() == 100


def test_missing_raw_file_gives_turkish_message(monkeypatch, tmp_path):
    monkeypatch.setattr(data, "SECOM_DATA_PATH", tmp_path / "yok.data")
    with pytest.raises(FileNotFoundError, match="bulunamadı"):
        data.load_secom()
