import pytest
from fastapi.testclient import TestClient

from app.main import app
from sensorselect.importance import jaccard, stability
from tests.test_data import requires_raw

client = TestClient(app)


def test_jaccard_and_stability():
    assert jaccard({"s1", "s2"}, {"s2", "s3"}) == pytest.approx(1 / 3)
    assert stability([{"s1"}, {"s1"}, {"s1"}]) == 1.0
    assert stability([{"s1"}, {"s2"}]) == 0.0


@requires_raw
@pytest.mark.usefixtures("ingested_db", "quick_runs")
def test_importance_endpoint():
    for method in ["anova", "rf_importance"]:
        payload = {"dataset": "secom", "method": method, "k": 5, "classifier": "logreg"}
        assert client.post("/api/experiments", json=payload).status_code == 202

    data = client.get("/api/datasets/secom/importance?k=5").json()
    assert data["k"] == 5
    assert {"anova", "rf_importance"} <= {m["name"] for m in data["methods"]}
    assert all(0 <= m["stability"] <= 1 for m in data["methods"])
    votes = [s["votes"] for s in data["sensors"]]
    assert votes == sorted(votes, reverse=True)
    assert all(len(s["frequency"]) == len(data["methods"]) for s in data["sensors"])
    by_name = {s["name"]: s["votes"] for s in data["sensors"]}
    assert all(by_name[name] >= data["core_limit"] for name in data["core"] if name in by_name)


@requires_raw
@pytest.mark.usefixtures("ingested_db")
def test_importance_without_results_is_empty():
    data = client.get("/api/datasets/cmapss_fd001/importance?k=3").json()
    assert data["sensors"] == [] and data["core"] == []
