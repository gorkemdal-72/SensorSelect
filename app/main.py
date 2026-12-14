from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from sensorselect import overview

STATIC_DIR = Path(__file__).with_name("static")

app = FastAPI(title="SensorSelect")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/datasets")
def list_datasets() -> list[dict]:
    return overview.list_datasets()


@app.get("/api/datasets/{name}/overview")
def dataset_overview(name: str) -> dict:
    try:
        return overview.dataset_overview(name)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Veri seti bulunamadı: {name}")


# "/" her adresi yakalar, bu yüzden API uçlarından sonra eklenmeli.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
