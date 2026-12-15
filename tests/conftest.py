import pytest

from sensorselect import db, evaluation, experiment, models
from sensorselect.ingest import ingest


@pytest.fixture(scope="session")
def ingested_db(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(db, "DB_PATH", tmp_path_factory.mktemp("db") / "test.db")
        ingest()
        yield


@pytest.fixture
def quick_runs(monkeypatch):
    # API'den başlatılan deneyler testlerde hızlı modda (3 katlama) çalışsın.
    real = evaluation.run_experiment
    monkeypatch.setattr(experiment, "run_experiment", lambda *args, **kwargs: real(*args[:4], quick=True))


@pytest.fixture
def models_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "MODELS_DIR", tmp_path)
    return tmp_path
