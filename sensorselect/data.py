from pathlib import Path

import pandas as pd

from sensorselect.config import RAW_DIR

SECOM_DATA_PATH = RAW_DIR / "secom" / "secom.data"
SECOM_LABELS_PATH = RAW_DIR / "secom" / "secom_labels.data"
CMAPSS_TRAIN_PATH = RAW_DIR / "cmapss" / "CMaps" / "train_FD001.txt"

FAILURE_WINDOW = 30
CMAPSS_COLUMNS = (
    ["unit", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"s{i}" for i in range(1, 22)]
)
CMAPSS_FEATURES = CMAPSS_COLUMNS[2:]


def _require(path: Path) -> Path:
    if not path.exists():
        raise FileNotFoundError(
            f"Ham veri dosyası bulunamadı: {path}. Dosyayı README'deki talimatla data/raw/ altına koy."
        )
    return path


def load_secom() -> tuple[pd.DataFrame, pd.Series]:
    X = pd.read_csv(_require(SECOM_DATA_PATH), sep=r"\s+", header=None)
    X.columns = [f"s{i}" for i in range(1, X.shape[1] + 1)]
    labels = pd.read_csv(_require(SECOM_LABELS_PATH), sep=r"\s+", header=None, usecols=[0])
    y = (labels[0] == 1).astype(int).rename("failure")
    return X, y


def load_cmapss() -> pd.DataFrame:
    df = pd.read_csv(_require(CMAPSS_TRAIN_PATH), sep=r"\s+", header=None, names=CMAPSS_COLUMNS)
    df["rul"] = df.groupby("unit")["cycle"].transform("max") - df["cycle"]
    df["failure"] = (df["rul"] <= FAILURE_WINDOW).astype(int)
    return df


def load_cmapss_xy() -> tuple[pd.DataFrame, pd.Series]:
    df = load_cmapss()
    return df[CMAPSS_FEATURES], df["failure"]


LOADERS = {
    "secom": load_secom,
    "cmapss_fd001": load_cmapss_xy,
}
