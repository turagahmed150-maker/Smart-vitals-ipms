"""Shared test set-up: a fresh, throw-away database with the synthetic pilot in it."""
import os
import uuid
from datetime import datetime, timedelta, timezone

os.environ["SMARTVITALS_PBKDF2_ITERATIONS"] = "1000"   # fast hashing in tests only
os.environ["SMARTVITALS_DEVICE_KEY"] = "test-device-key"

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from app.seed import seed

DEVICE = {"X-Device-Key": "test-device-key"}
CALM = {"heart_rate": 72, "spo2": 97, "systolic_bp": 120, "diastolic_bp": 78, "temperature": 36.8}
DANGER = {"heart_rate": 145, "spo2": 84, "systolic_bp": 82, "diastolic_bp": 50, "temperature": 39.6}


@pytest.fixture()
def system(tmp_path):
    """Returns (client, logins). Each test gets its own empty database."""
    path = tmp_path / "test.db"
    db.init(path)
    conn = db.connect(path)
    logins = seed(conn)
    conn.close()
    with TestClient(create_app(db_path=path)) as client:
        yield client, logins


def login(client, logins, username):
    r = client.post("/auth/login", json={"username": username, "password": logins[username]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def reading(patient="P001", minutes_ago=0, **vitals):
    body = {"reading_id": uuid.uuid4().hex, "patient_id": patient,
            "measured_at": (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()}
    body.update(vitals)
    return body
