"""SQLite storage: patients, users, readings, alerts, thresholds and an audit log (R6).

SQLite is one file, needs no server and is enough for a 20-patient pilot.
Every query uses ? placeholders, so input can never be run as SQL (SQL injection).
"""
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS clinicians (
    clinician_id  TEXT PRIMARY KEY,
    display_name  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS patients (
    patient_id    TEXT PRIMARY KEY,           -- a pseudonym such as P001, never a real name or NHS number
    display_name  TEXT NOT NULL,
    conditions    TEXT NOT NULL,              -- e.g. "hypertension, diabetes"
    admissions_last_year INTEGER NOT NULL DEFAULT 0,   -- clinical history used for the risk level
    risk_level    INTEGER NOT NULL CHECK (risk_level IN (1, 2, 3)),   -- R1: 1 Low, 2 Medium, 3 High
    diabetic      INTEGER NOT NULL CHECK (diabetic IN (0, 1)),
    clinician_id  TEXT NOT NULL REFERENCES clinicians(clinician_id)
);
CREATE TABLE IF NOT EXISTS users (
    username      TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,              -- PBKDF2 hash with its own salt, never the password
    role          TEXT NOT NULL CHECK (role IN ('clinician', 'patient')),
    clinician_id  TEXT REFERENCES clinicians(clinician_id),
    patient_id    TEXT REFERENCES patients(patient_id)
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash    TEXT PRIMARY KEY,           -- only a hash of the token is stored
    username      TEXT NOT NULL REFERENCES users(username),
    expires_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS readings (
    reading_id    TEXT PRIMARY KEY,           -- set by the device: a repeat of the same id is a duplicate
    patient_id    TEXT NOT NULL REFERENCES patients(patient_id),
    measured_at   TEXT NOT NULL,              -- when the sensor measured it
    received_at   TEXT NOT NULL,              -- when the API got it
    heart_rate    REAL, spo2 REAL, systolic_bp REAL, diastolic_bp REAL, temperature REAL, glucose REAL,
    edge_flags    TEXT NOT NULL DEFAULT '[]', -- what the edge check noticed (JSON list)
    status        TEXT NOT NULL,              -- Normal, Warning, Critical or Incomplete
    model_status  TEXT,                       -- what the ML model alone said
    reasons       TEXT NOT NULL DEFAULT '[]', -- why (JSON list), see app/explain.py
    late          INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS readings_by_patient ON readings(patient_id, measured_at);
CREATE TABLE IF NOT EXISTS alerts (
    alert_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    reading_id    TEXT NOT NULL UNIQUE REFERENCES readings(reading_id),
    patient_id    TEXT NOT NULL REFERENCES patients(patient_id),
    clinician_id  TEXT NOT NULL REFERENCES clinicians(clinician_id),
    created_at    TEXT NOT NULL,
    measured_at   TEXT NOT NULL,
    vitals        TEXT NOT NULL,              -- JSON copy of the vitals that triggered it
    reasons       TEXT NOT NULL DEFAULT '[]',
    late          INTEGER NOT NULL DEFAULT 0,
    acknowledged_by TEXT,
    acknowledged_at TEXT
);
CREATE INDEX IF NOT EXISTS alerts_by_clinician ON alerts(clinician_id, created_at);
CREATE TABLE IF NOT EXISTS thresholds (
    patient_id    TEXT NOT NULL REFERENCES patients(patient_id),
    vital         TEXT NOT NULL,
    low           REAL,
    high          REAL,
    updated_by    TEXT,
    updated_at    TEXT,
    PRIMARY KEY (patient_id, vital)
);
CREATE TABLE IF NOT EXISTS audit_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    at            TEXT NOT NULL,
    username      TEXT,
    action        TEXT NOT NULL,
    patient_id    TEXT
);
"""


def init(path: Path) -> None:
    """Create the database file and tables if they do not exist yet."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute("PRAGMA journal_mode = WAL")   # readers (dashboard) do not block the writer (simulator)
        conn.executescript(SCHEMA)


def connect(path: Path) -> sqlite3.Connection:
    """One connection per request: simple and safe when requests run in parallel.
    FastAPI may open and use it on different worker threads, but only one at a time, so the
    same-thread check is switched off."""
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn
