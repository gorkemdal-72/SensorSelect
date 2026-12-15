import pytest

from sensorselect import db
from sensorselect.ingest import ingest


@pytest.fixture(scope="session")
def ingested_db(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(db, "DB_PATH", tmp_path_factory.mktemp("db") / "test.db")
        ingest()
        yield
