from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from sensorselect import experiment, importance, overview, results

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


@app.get("/api/methods")
def list_methods() -> list[dict]:
    return results.list_methods()


@app.get("/api/datasets/{name}/results")
def dataset_results(name: str, classifier: str = "logreg") -> dict:
    try:
        return results.dataset_results(name, classifier)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Veri seti bulunamadı: {name}")


@app.get("/api/datasets/{name}/importance")
def sensor_importance(name: str, k: int | None = None) -> dict:
    try:
        return importance.sensor_importance(name, k)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Veri seti bulunamadı: {name}")


@app.get("/api/experiments/{experiment_id}")
def experiment_detail(experiment_id: int) -> dict:
    try:
        return results.experiment_detail(experiment_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Deney bulunamadı: {experiment_id}")


class ExperimentRequest(BaseModel):
    dataset: str
    method: str
    k: int | None = None
    classifier: str


@app.post("/api/experiments", status_code=202)
def run_experiment(request: ExperimentRequest, background: BackgroundTasks) -> dict:
    config = (request.dataset, request.method, request.k, request.classifier)
    try:
        experiment.validate(*config)
        experiment_id = experiment.start_experiment(*config)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    background.add_task(experiment.complete_experiment, experiment_id, *config)
    return {"id": experiment_id, "status": "running"}


# "/" her adresi yakalar, bu yüzden API uçlarından sonra eklenmeli.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
