from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.main import app
from sensorselect import db
from sensorselect.data import CMAPSS_FEATURES
from sensorselect.ingest import ingest
from tests.test_data import requires_raw

pytestmark = requires_raw
client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def ingested_db(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(db, "DB_PATH", tmp_path_factory.mktemp("db") / "test.db")
        ingest()
        yield


def test_list_datasets():
    names = [d["name"] for d in client.get("/api/datasets").json()]
    assert names == ["secom", "cmapss_fd001"]


def test_secom_overview():
    data = client.get("/api/datasets/secom/overview").json()
    assert data["class_counts"] == {"healthy": 1463, "failure": 104}
    assert data["n_constant"] == 116
    assert data["n_mostly_missing"] == 28
    corr = data["correlation"]
    assert len(corr["sensors"]) == 20
    assert all(corr["matrix"][i][i] == 1 for i in range(20))


def test_unknown_dataset_returns_404():
    response = client.get("/api/datasets/yok/overview")
    assert response.status_code == 404
    assert "bulunamadı" in response.json()["detail"]


def test_ingest_twice_does_not_duplicate():
    ingest()
    with closing(db.connect()) as conn:
        assert conn.execute("SELECT COUNT(*) FROM datasets").fetchone()[0] == 2
        readings = conn.execute("SELECT COUNT(*) FROM engine_readings").fetchone()[0]
    assert readings == 20631 * len(CMAPSS_FEATURES)
