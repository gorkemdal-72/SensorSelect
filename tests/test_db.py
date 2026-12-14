import sqlite3
from contextlib import closing

import pytest

from sensorselect.db import connect, init_db

EXPECTED_TABLES = {
    "datasets", "sensors", "experiments", "experiment_results",
    "selected_sensors", "trained_models", "engine_readings", "predictions",
}


def test_init_db_creates_all_tables(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    init_db(db_path)  # ikinci çalıştırma hata vermemeli
    with closing(connect(db_path)) as conn:
        tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert tables == EXPECTED_TABLES


def test_foreign_keys_are_enforced(tmp_path):
    db_path = tmp_path / "test.db"
    init_db(db_path)
    with closing(connect(db_path)) as conn, pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO sensors (dataset_id, name, missing_rate, is_constant) VALUES (999, 's1', 0, 0)"
        )
