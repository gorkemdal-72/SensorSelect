import pytest
from fastapi.testclient import TestClient

from app.main import app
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
