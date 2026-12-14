import sqlite3
from contextlib import closing

import pandas as pd

from sensorselect.data import CMAPSS_FEATURES, load_cmapss, load_secom
from sensorselect.db import connect, init_db


def save_dataset(conn: sqlite3.Connection, name: str, X: pd.DataFrame, y: pd.Series) -> int:
    # Eski kayıt silinince sensörleri, okumaları ve deneyleri de CASCADE ile silinir.
    conn.execute("DELETE FROM datasets WHERE name = ?", (name,))
    dataset_id = conn.execute(
        "INSERT INTO datasets (name, n_samples, n_sensors, failure_rate) VALUES (?, ?, ?, ?)",
        (name, len(X), X.shape[1], float(y.mean())),
    ).lastrowid
    missing_rate = X.isna().mean()
    is_constant = X.nunique() <= 1
    conn.executemany(
        "INSERT INTO sensors (dataset_id, name, missing_rate, is_constant) VALUES (?, ?, ?, ?)",
        [(dataset_id, col, float(missing_rate[col]), int(is_constant[col])) for col in X.columns],
    )
    return dataset_id


def save_engine_readings(conn: sqlite3.Connection, dataset_id: int, df: pd.DataFrame) -> None:
    sensor_ids = {
        row["name"]: row["id"]
        for row in conn.execute("SELECT id, name FROM sensors WHERE dataset_id = ?", (dataset_id,))
    }
    long = df.melt(id_vars=["unit", "cycle"], value_vars=CMAPSS_FEATURES, var_name="sensor")
    long["sensor_id"] = long["sensor"].map(sensor_ids)
    conn.executemany(
        "INSERT INTO engine_readings (unit, cycle, sensor_id, value) VALUES (?, ?, ?, ?)",
        long[["unit", "cycle", "sensor_id", "value"]].itertuples(index=False, name=None),
    )


def ingest() -> None:
    init_db()
    X_secom, y_secom = load_secom()
    cmapss = load_cmapss()
    with closing(connect()) as conn:
        with conn:
            save_dataset(conn, "secom", X_secom, y_secom)
            cmapss_id = save_dataset(conn, "cmapss_fd001", cmapss[CMAPSS_FEATURES], cmapss["failure"])
            save_engine_readings(conn, cmapss_id, cmapss)
        for row in conn.execute("SELECT name, n_samples, n_sensors, failure_rate FROM datasets"):
            print(
                f"{row['name']}: {row['n_samples']} örnek, {row['n_sensors']} sensör, "
                f"arıza oranı %{row['failure_rate'] * 100:.1f}"
            )


if __name__ == "__main__":
    ingest()
