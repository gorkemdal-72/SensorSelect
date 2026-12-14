CREATE TABLE IF NOT EXISTS datasets (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL UNIQUE,
    n_samples     INTEGER NOT NULL,
    n_sensors     INTEGER NOT NULL,
    failure_rate  REAL NOT NULL,
    loaded_at     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sensors (
    id            INTEGER PRIMARY KEY,
    dataset_id    INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    name          TEXT NOT NULL,
    missing_rate  REAL NOT NULL,
    is_constant   INTEGER NOT NULL,
    UNIQUE (dataset_id, name)
);

CREATE TABLE IF NOT EXISTS experiments (
    id           INTEGER PRIMARY KEY,
    dataset_id   INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    method       TEXT NOT NULL,
    k            INTEGER, -- NULL: tüm sensörler
    classifier   TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'running', 'done', 'failed')),
    error        TEXT,
    created_at   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at  TEXT
);

CREATE TABLE IF NOT EXISTS experiment_results (
    experiment_id      INTEGER NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
    fold               INTEGER NOT NULL,
    pr_auc             REAL NOT NULL,
    roc_auc            REAL NOT NULL,
    f1                 REAL NOT NULL,
    balanced_accuracy  REAL NOT NULL,
    fit_seconds        REAL NOT NULL,
    PRIMARY KEY (experiment_id, fold)
);

CREATE TABLE IF NOT EXISTS selected_sensors (
    experiment_id  INTEGER NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
    fold           INTEGER NOT NULL,
    sensor_id      INTEGER NOT NULL REFERENCES sensors(id) ON DELETE CASCADE,
    PRIMARY KEY (experiment_id, fold, sensor_id)
);

CREATE INDEX IF NOT EXISTS idx_selected_sensors_sensor ON selected_sensors (sensor_id);

CREATE TABLE IF NOT EXISTS trained_models (
    id          INTEGER PRIMARY KEY,
    dataset_id  INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    method      TEXT NOT NULL,
    k           INTEGER,
    classifier  TEXT NOT NULL,
    file_path   TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS engine_readings (
    unit       INTEGER NOT NULL,
    cycle      INTEGER NOT NULL,
    sensor_id  INTEGER NOT NULL REFERENCES sensors(id) ON DELETE CASCADE,
    value      REAL NOT NULL,
    PRIMARY KEY (unit, cycle, sensor_id)
);

-- Sensör silinirken CASCADE bu sütunla arar. İndeks yoksa her sensör için tüm tablo taranır.
CREATE INDEX IF NOT EXISTS idx_engine_readings_sensor ON engine_readings (sensor_id);

CREATE TABLE IF NOT EXISTS predictions (
    id          INTEGER PRIMARY KEY,
    model_id    INTEGER NOT NULL REFERENCES trained_models(id) ON DELETE CASCADE,
    unit        INTEGER NOT NULL,
    cycle       INTEGER NOT NULL,
    risk        REAL NOT NULL,
    created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
