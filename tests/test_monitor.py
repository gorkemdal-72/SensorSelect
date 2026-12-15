import pytest
from fastapi.testclient import TestClient

from app.main import app
from sensorselect import models
from tests.test_data import requires_raw

pytestmark = [requires_raw, pytest.mark.usefixtures("ingested_db", "models_dir")]
client = TestClient(app)


def test_demo_engine_trace():
    few = client.post("/api/models", json={"dataset": "cmapss_fd001", "method": "anova", "k": 3, "classifier": "logreg"}).json()
    options = client.get("/api/monitor").json()
    assert [e["unit"] for e in options["engines"]] == list(models.demo_units("cmapss_fd001"))
    assert few["id"] in [m["id"] for m in options["models"]]

    unit = options["engines"][0]["unit"]
    trace = client.get(f"/api/monitor/engines/{unit}?models={few['id']}").json()
    assert trace["failure_cycle"] == trace["cycles"][-1] == options["engines"][0]["cycles"]
    risk = trace["models"][0]["risk"]
    assert len(risk) == len(trace["cycles"])
    assert trace["models"][0]["first_alarm"] is not None
    assert all(len(values) == len(trace["cycles"]) for values in trace["deviations"].values())


def test_trained_engines_are_refused():
    seen_unit = next(u for u in range(1, 101) if u not in models.demo_units("cmapss_fd001"))
    response = client.get(f"/api/monitor/engines/{seen_unit}")
    assert response.status_code == 400 and "eğitimde" in response.json()["detail"]
    assert client.get(f"/api/monitor/engines/{models.demo_units('cmapss_fd001')[0]}?models=9999").status_code == 404
