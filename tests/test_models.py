import pytest
from fastapi.testclient import TestClient

from app.main import app
from sensorselect import models
from sensorselect.data import load_cmapss
from tests.test_data import requires_raw

pytestmark = [requires_raw, pytest.mark.usefixtures("ingested_db", "models_dir")]
client = TestClient(app)
CONFIG = {"dataset": "cmapss_fd001", "method": "anova", "k": 3, "classifier": "logreg"}


def test_demo_engines_are_not_trained_on():
    units = models.demo_units("cmapss_fd001")
    assert len(units) == models.DEMO_ENGINES
    X, _ = models.training_data("cmapss_fd001")
    df = load_cmapss()
    assert not set(df.loc[X.index, "unit"]) & set(units)
    assert models.demo_units("secom") == ()


def test_train_replace_predict_delete(models_dir):
    first = client.post("/api/models", json=CONFIG).json()
    assert len(first["sensors"]) == 3 and 0 < first["threshold"] < 1

    second = client.post("/api/models", json=CONFIG).json()
    same_config = [m for m in client.get("/api/models").json() if m["method"] == "anova" and m["k"] == 3]
    assert [m["id"] for m in same_config] == [second["id"]]
    assert [p.name for p in models_dir.iterdir()] == [f"model_{second['id']}.joblib"]

    df = load_cmapss()
    demo = df[df["unit"] == models.demo_units("cmapss_fd001")[0]]
    result = client.post(f"/api/models/{second['id']}/predict", json={"csv": demo.to_csv(index=False)}).json()
    assert result["n_rows"] == len(demo)
    assert all(0 <= r["risk"] <= 1 for r in result["rows"])
    # Motorun son döngüsünde risk, ilk döngüsünden yüksek olmalı.
    assert result["rows"][-1]["risk"] > result["rows"][0]["risk"]

    missing = client.post(f"/api/models/{second['id']}/predict", json={"csv": "s1,s2\n1,2\n"})
    assert missing.status_code == 400 and "eksik" in missing.json()["detail"]

    assert client.delete(f"/api/models/{second['id']}").status_code == 204
    assert client.delete(f"/api/models/{second['id']}").status_code == 404
    assert list(models_dir.iterdir()) == []


def test_invalid_config_is_rejected_in_turkish():
    response = client.post("/api/models", json={**CONFIG, "k": 100})
    assert response.status_code == 400 and "geçersiz k" in response.json()["detail"]
