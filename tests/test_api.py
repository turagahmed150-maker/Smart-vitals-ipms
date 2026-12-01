"""API tests: classification, alerts, history and bad-data handling (R1, R3, R4, R6, R9)."""
from conftest import CALM, DANGER, DEVICE, login, reading


def send(client, body):
    return client.post("/readings", json=body, headers=DEVICE)


def test_health(system):
    client, _ = system
    assert client.get("/health").json()["status"] == "ok"


def test_patients_have_risk_levels(system):                         # R1
    client, logins = system
    patients = client.get("/patients", headers=login(client, logins, "clin_a")).json()
    assert patients and {p["risk"] for p in patients} <= {"Low", "Medium", "High"}


def test_calm_reading_is_normal_and_no_alert(system):              # R3
    client, _ = system
    r = send(client, reading(**CALM)).json()
    assert r["status"] == "Normal" and r["alert_id"] is None


def test_critical_reading_alerts_the_assigned_clinician(system):   # R4
    client, logins = system
    body = reading("P001", **DANGER)
    r = send(client, body).json()
    assert r["status"] == "Critical" and r["alert_id"]
    alerts = client.get("/alerts", headers=login(client, logins, "clin_a")).json()   # P001 belongs to clin_a
    assert alerts[0]["patient_id"] == "P001"
    assert alerts[0]["vitals"]["spo2"] == 84 and alerts[0]["measured_at"] and alerts[0]["created_at"]
    assert client.get("/alerts", headers=login(client, logins, "clin_b")).json() == []  # not someone else's


def test_history_is_kept_per_patient(system):                      # R6
    client, logins = system
    for _ in range(3):
        send(client, reading("P001", **CALM))
    send(client, reading("P004", **CALM))
    history = client.get("/patients/P001/readings", headers=login(client, logins, "clin_a")).json()
    assert len(history) == 3 and all(h["patient_id"] == "P001" for h in history)


def test_duplicate_reading_is_ignored(system):                     # R9
    client, logins = system
    body = reading("P001", **DANGER)
    first, second = send(client, body).json(), send(client, body).json()
    assert first["alert_id"] and second["duplicate"] and second["alert_id"] is None
    assert len(client.get("/alerts", headers=login(client, logins, "clin_a")).json()) == 1


def test_impossible_value_is_rejected(system):                     # R9
    client, _ = system
    assert send(client, reading(**{**CALM, "spo2": 150})).status_code == 422
    assert send(client, reading(**{**CALM, "heart_rate": 0})).status_code == 422


def test_one_missing_vital_still_classified(system):               # R9: sensor dropout
    client, _ = system
    r = send(client, reading(**{**DANGER, "temperature": None}))
    assert r.status_code == 200 and r.json()["status"] == "Critical"


def test_mostly_missing_reading_is_incomplete_not_alerted(system): # R9: no false alert
    client, _ = system
    r = send(client, reading(heart_rate=88)).json()                # one vital, inside the limits
    assert r["status"] == "Incomplete" and r["alert_id"] is None


def test_late_reading_still_alerts_and_is_flagged(system):         # R9: delayed
    client, _ = system
    r = send(client, reading(minutes_ago=30, **DANGER)).json()
    assert r["late"] is True and r["alert_id"]


def test_future_reading_rejected(system):
    client, _ = system
    assert send(client, reading(minutes_ago=-30, **CALM)).status_code == 422


def test_unknown_patient_and_unknown_device_rejected(system):
    client, _ = system
    assert send(client, reading("P999", **CALM)).status_code == 404
    assert client.post("/readings", json=reading(**CALM), headers={"X-Device-Key": "wrong"}).status_code == 401


def test_glucose_ignored_for_non_diabetic(system):
    client, logins = system
    send(client, reading("P001", glucose=400, **CALM))             # P001: hypertension only
    history = client.get("/patients/P001/readings", headers=login(client, logins, "clin_a")).json()
    assert history[0]["glucose"] is None
