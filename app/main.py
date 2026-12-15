from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from sensorselect import experiment, importance, models, monitor, overview, results
from sensorselect.db import init_db

STATIC_DIR = Path(__file__).with_name("static")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Boş kurulumda tablolar yoksa ekranlar "tablo yok" hatası yerine "önce ingest çalıştır" der.
    init_db()
    experiment.fail_abandoned()
    yield


app = FastAPI(title="SensorSelect", lifespan=lifespan)


@app.exception_handler(FileNotFoundError)
async def missing_file(request, error: FileNotFoundError) -> JSONResponse:
    # Ham veri ya da model dosyası eksikse kullanıcı Türkçe ve yol gösteren bir mesaj görür.
    return JSONResponse(status_code=503, content={"detail": str(error)})


@app.exception_handler(Exception)
async def unexpected_error(request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"detail": f"Beklenmeyen sunucu hatası: {error}"})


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


@app.get("/api/models")
def list_models() -> list[dict]:
    return models.list_models()


# shortcut: eğitim istek içinde, eşzamanlı çalışır; SECOM + SFS gibi yavaş ayarlarda yanıt dakikalar sürebilir,
# o zaman deneylerdeki gibi arka plan görevine taşınmalı.
@app.post("/api/models", status_code=201)
def train_model(request: ExperimentRequest) -> dict:
    try:
        return models.train_model(request.dataset, request.method, request.k, request.classifier)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.delete("/api/models/{model_id}", status_code=204)
def delete_model(model_id: int) -> None:
    try:
        models.delete_model(model_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Model bulunamadı: {model_id}")


@app.get("/api/monitor")
def monitor_options() -> dict:
    return monitor.monitor_options()


@app.get("/api/monitor/engines/{unit}")
def engine_trace(unit: int, models: list[int] = Query(default=[])) -> dict:
    try:
        return monitor.engine_trace(unit, models)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=f"Model bulunamadı: {error.args[0]}")
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


class CsvRequest(BaseModel):
    csv: str


@app.post("/api/models/{model_id}/predict")
def predict_csv(model_id: int, request: CsvRequest) -> dict:
    try:
        return models.predict_csv(model_id, request.csv)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Model bulunamadı: {model_id}")
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


# "/" her adresi yakalar, bu yüzden API uçlarından sonra eklenmeli.
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
