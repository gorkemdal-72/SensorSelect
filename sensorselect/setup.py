import sys
from contextlib import closing

from sensorselect.data import CMAPSS_TRAIN_PATH, SECOM_DATA_PATH, SECOM_LABELS_PATH
from sensorselect.db import connect, init_db
from sensorselect.ingest import ingest
from sensorselect.models import train_model

RAW_FILES = [SECOM_DATA_PATH, SECOM_LABELS_PATH, CMAPSS_TRAIN_PATH]
DEMO_MODELS = [("cmapss_fd001", "anova", 5, "logreg"), ("cmapss_fd001", "all", None, "logreg")]


def loaded_datasets() -> set[str]:
    init_db()
    with closing(connect()) as conn:
        return {row["name"] for row in conn.execute("SELECT name FROM datasets")}


def main() -> None:
    missing = [path for path in RAW_FILES if not path.exists()]
    if missing:
        print("Eksik ham veri dosyaları:")
        for path in missing:
            print(f"  {path}")
        print("README'deki 'Veriyi indir' bölümüne göre data/raw/ altına koy, sonra komutu tekrar çalıştır.")
        sys.exit(1)

    # ingest eski veri setini silip yeniden yükler, kayıtlı deney sonuçları da CASCADE ile gider.
    if loaded_datasets() >= {"secom", "cmapss_fd001"}:
        print("Veri setleri zaten yüklü, yükleme atlandı (deney sonuçları korunur).")
    else:
        ingest()

    for config in DEMO_MODELS:
        model = train_model(*config)
        print(f"Demo modeli kaydedildi: #{model['id']} {model['label']}, k={model['k'] or 'tümü'}")

    print("Hazır. Sunucuyu başlat: python -m uvicorn app.main:app")
    print("Laboratuvar ve önem haritası için tam deneyi çalıştır: python -m sensorselect.experiment --resume")


if __name__ == "__main__":
    main()
