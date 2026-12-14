import sqlite3
from contextlib import closing
from pathlib import Path

from sensorselect.config import DB_PATH

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    # Yol çağrı anında okunur, böylece testler DB_PATH'i geçici dosyaya çevirebilir.
    db_path = db_path or DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    # SQLite yabancı anahtar kontrolünü her bağlantıda ayrıca açmak gerekir.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | None = None) -> None:
    with closing(connect(db_path)) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    init_db()
    print(f"Veritabanı hazır: {DB_PATH}")
