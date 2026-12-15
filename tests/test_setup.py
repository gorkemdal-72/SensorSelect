from contextlib import closing

import pytest

from sensorselect import experiment, models, setup
from sensorselect.db import connect
from tests.test_data import requires_raw

pytestmark = [requires_raw, pytest.mark.usefixtures("ingested_db", "models_dir")]


def test_setup_keeps_results_and_trains_demo_models():
    with closing(connect()) as conn:
        with conn:
            experiment_id = experiment.create_experiment(conn, "secom", "l1", 5, "rf")
    setup.main()
    with closing(connect()) as conn:
        assert conn.execute("SELECT 1 FROM experiments WHERE id = ?", (experiment_id,)).fetchone() is not None
    trained = {(m["method"], m["k"]) for m in models.list_models()}
    assert {("anova", 5), ("all", None)} <= trained


def test_setup_stops_when_raw_data_is_missing(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(setup, "RAW_FILES", [tmp_path / "yok.data"])
    with pytest.raises(SystemExit):
        setup.main()
    assert "yok.data" in capsys.readouterr().out
