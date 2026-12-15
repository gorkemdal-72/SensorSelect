from contextlib import closing

import numpy as np
import pandas as pd

from sensorselect.data import FAILURE_WINDOW
from sensorselect.db import connect
from sensorselect.models import demo_units, get_model, list_models, predict_risk

DATASET = "cmapss_fd001"
HEALTHY_CYCLES = 30


def monitor_options() -> dict:
    units = demo_units(DATASET)
    with closing(connect()) as conn:
        rows = conn.execute(
            f"SELECT unit, MAX(cycle) AS cycles FROM engine_readings WHERE unit IN ({', '.join('?' for _ in units)}) "
            "GROUP BY unit ORDER BY unit",
            units,
        ).fetchall()
    return {
        "engines": [{"unit": row["unit"], "cycles": row["cycles"]} for row in rows],
        "models": [m for m in list_models() if m["dataset"] == DATASET],
    }


def engine_readings(unit: int) -> pd.DataFrame:
    with closing(connect()) as conn:
        long = pd.read_sql_query(
            "SELECT r.cycle, s.name AS sensor, r.value FROM engine_readings r "
            "JOIN sensors s ON s.id = r.sensor_id WHERE r.unit = ?",
            conn,
            params=(unit,),
        )
    return long.pivot(index="cycle", columns="sensor", values="value").sort_index()


def deviations(readings: pd.DataFrame) -> dict[str, list[float]]:
    # Her sensör, motorun ilk 30 sağlıklı döngüsüne göre kaç standart sapma uzaklaştı.
    healthy = readings.iloc[:HEALTHY_CYCLES]
    std = healthy.std()
    varying = std[std > 0].index
    z = (readings[varying] - healthy[varying].mean()) / std[varying]
    return {name: z[name].round(3).tolist() for name in varying}


def engine_trace(unit: int, model_ids: list[int]) -> dict:
    if unit not in demo_units(DATASET):
        raise ValueError(f"Motor {unit} eğitimde kullanıldı. Canlı izlemede yalnızca demo motorları oynatılır.")
    readings = engine_readings(unit)
    cycles = readings.index.tolist()
    failure_cycle = cycles[-1]
    window_start = failure_cycle - FAILURE_WINDOW

    traces = []
    for model_id in model_ids:
        model = get_model(model_id)
        if model["dataset"] != DATASET:
            raise ValueError(f"Model #{model_id} C-MAPSS için eğitilmemiş.")
        risk = predict_risk(model, readings)
        alarm_cycles = np.asarray(cycles)[risk >= model["threshold"]]
        first_alarm = int(alarm_cycles[0]) if len(alarm_cycles) else None
        traces.append({
            **model,
            "risk": risk.round(4).tolist(),
            "first_alarm": first_alarm,
            "lead_cycles": failure_cycle - first_alarm if first_alarm is not None else None,
            "early_alarms": int((alarm_cycles < window_start).sum()),
        })
    return {
        "unit": unit,
        "cycles": cycles,
        "failure_cycle": failure_cycle,
        "window_start": window_start,
        "deviations": deviations(readings),
        "models": traces,
    }
