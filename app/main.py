from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).with_name("static")

app = FastAPI(title="SensorSelect")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


# "/" her adresi yakalar, bu yüzden API uçlarından sonra eklenmeli.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
