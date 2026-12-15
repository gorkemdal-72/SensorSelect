from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from app.main import app
from sensorselect import experiment, monitor
from sensorselect.db import connect
from tests.test_data import requires_raw

pytestmark = [requires_raw, pytest.mark.usefixtures("ingested_db", "quick_runs")]
client = TestClient(app)


def run(payload):
    # TestClient arka plan görevini yanıttan hemen sonra, aynı çağrı içinde çalıştırır.
    return client.post("/api/experiments", json=payload)


def test_methods_list_has_all_families():
    families = {m["family"] for m in client.get("/api/methods").json()}
    assert families == {"baseline", "filter", "wrapper", "embedded", "extraction"}


def test_run_and_read_results():
    for method, k in [("all", None), ("anova", 5), ("pca", 5)]:
        response = run({"dataset": "secom", "method": method, "k": k, "classifier": "logreg"})
        assert response.status_code == 202

    data = client.get("/api/datasets/secom/results?classifier=logreg").json()
    assert data["running"] == []
    by_method = {r["method"]: r for r in data["results"]}
    assert {"all", "anova", "pca"} <= set(by_method)
    assert by_method["anova"]["k"] == 5
    assert data["k_options"]["sfs"] == [3, 5, 10, 20, 30]
    summary = {r["method"]: r for r in data["methods_summary"]}
    assert summary["anova"]["best_k"] == 5

    anova = client.get(f"/api/experiments/{by_method['anova']['id']}").json()
    assert anova["status"] == "done"
    assert all(s["folds"] <= anova["n_folds"] for s in anova["sensors"])
    assert client.get(f"/api/experiments/{by_method['pca']['id']}").json()["sensors"] == []


def test_invalid_k_is_rejected_in_turkish():
    response = run({"dataset": "secom", "method": "sfs", "k": 100, "classifier": "logreg"})
    assert response.status_code == 400
    assert "geçersiz k" in response.json()["detail"]


def test_abandoned_run_is_marked_failed():
    with closing(connect()) as conn:
        with conn:
            experiment_id = experiment.create_experiment(conn, "secom", "anova", 3, "logreg")
            conn.execute("UPDATE experiments SET created_at = '2000-01-01' WHERE id = ?", (experiment_id,))
    assert experiment.fail_abandoned() >= 1
    failed = client.get("/api/datasets/secom/results?classifier=logreg").json()["failed"]
    assert any(r["method"] == "anova" and r["k"] == 3 and "yarıda" in r["error"] for r in failed)


def test_missing_file_is_reported_in_turkish(monkeypatch):
    def missing():
        raise FileNotFoundError("Ham veri dosyası bulunamadı: data/raw/x")

    monkeypatch.setattr(monitor, "monitor_options", missing)
    response = client.get("/api/monitor")
    assert response.status_code == 503 and "Ham veri" in response.json()["detail"]
