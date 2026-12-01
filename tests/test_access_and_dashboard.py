"""Login, access control, thresholds and the dashboard service (R5, R8, R10).

"Try the doors": every way a user might reach data that is not theirs must be refused.
"""
import pytest
from fastapi.testclient import TestClient

from app.security import hash_password, verify_password
from conftest import CALM, DANGER, DEVICE, login, reading
from dashboard.server import create_dashboard


# ----- passwords and login (R5) -------------------------------------------------------------
def test_passwords_are_hashed_not_stored():
    stored = hash_password("correct horse")
    assert "correct horse" not in stored and stored.startswith("pbkdf2_sha256$")
    assert verify_password("correct horse", stored) and not verify_password("wrong", stored)
    assert hash_password("same") != hash_password("same")      # a new random salt every time


def test_wrong_password_refused_and_lockout(system):
    client, _ = system
    for _ in range(5):
        assert client.post("/auth/login", json={"username": "clin_a", "password": "nope"}).status_code == 401
    assert client.post("/auth/login", json={"username": "clin_a", "password": "nope"}).status_code == 429


def test_no_token_no_data(system):
    client, _ = system
    assert client.get("/patients").status_code == 401
    assert client.get("/patients/P001/readings", headers={"Authorization": "Bearer made-up"}).status_code == 401


def test_logout_ends_the_session(system):
    client, logins = system
    headers = login(client, logins, "clin_a")
    client.post("/auth/logout", headers=headers)
    assert client.get("/me", headers=headers).status_code == 401


# ----- try the doors (R5) -------------------------------------------------------------------
@pytest.mark.parametrize("path", ["/patients/P002", "/patients/P002/readings", "/patients/P002/alerts",
                                  "/patients/P002/thresholds"])
def test_clinician_cannot_open_another_clinicians_patient(system, path):
    client, logins = system
    assert client.get(path, headers=login(client, logins, "clin_a")).status_code == 403   # P002 belongs to clin_b


def test_clinician_sees_only_own_patients(system):
    client, logins = system
    ids = {p["patient_id"] for p in client.get("/patients", headers=login(client, logins, "clin_a")).json()}
    assert ids == {f"P{i:03d}" for i in range(1, 21, 3)}


def test_patient_sees_only_themself(system):
    client, logins = system
    headers = login(client, logins, "p005")
    assert [p["patient_id"] for p in client.get("/patients", headers=headers).json()] == ["P005"]
    assert client.get("/patients/P005/readings", headers=headers).status_code == 200
    assert client.get("/patients/P006/readings", headers=headers).status_code == 403
    assert client.get("/alerts", headers=headers).status_code == 403


def test_cannot_acknowledge_someone_elses_alert(system):
    client, logins = system
    alert_id = client.post("/readings", json=reading("P001", **DANGER), headers=DEVICE).json()["alert_id"]
    assert client.post(f"/alerts/{alert_id}/acknowledge", headers=login(client, logins, "clin_b")).status_code == 403
    assert client.post(f"/alerts/{alert_id}/acknowledge", headers=login(client, logins, "clin_a")).status_code == 200


def test_data_views_are_audited(system):
    client, logins = system
    client.get("/patients/P001/readings", headers=login(client, logins, "clin_a"))
    client.get("/patients/P002/readings", headers=login(client, logins, "clin_a"))
    conn = __import__("sqlite3").connect(client.app.state.db_path)
    actions = [r[0] for r in conn.execute("SELECT action FROM audit_log WHERE username = 'clin_a'")]
    assert "VIEW readings" in actions and "DENIED view" in actions


# ----- per-patient thresholds (R10) -----------------------------------------------------------
def test_clinician_sets_threshold_and_it_raises_an_alert(system):
    client, logins = system
    headers = login(client, logins, "clin_a")
    calm = {**CALM, "spo2": 93}
    assert client.post("/readings", json=reading("P001", **calm), headers=DEVICE).json()["alert_id"] is None
    r = client.put("/patients/P001/thresholds", json={"spo2": {"low": 94, "high": None}}, headers=headers)
    assert r.status_code == 200 and next(t for t in r.json() if t["vital"] == "spo2")["low"] == 94
    after = client.post("/readings", json=reading("P001", **calm), headers=DEVICE).json()
    assert after["status"] == "Critical" and after["alert_id"]
    assert any(x["source"] == "threshold" and x["vital"] == "spo2" for x in after["reasons"])


def test_unchanged_threshold_is_not_rewritten_or_audited(system):
    import sqlite3
    client, logins = system
    headers = login(client, logins, "clin_a")
    r = client.put("/patients/P001/thresholds", json={"spo2": {"low": 94, "high": None},
                                                       "heart_rate": {"low": 40, "high": 130}}, headers=headers)
    rows = {t["vital"]: t for t in r.json()}
    assert rows["spo2"]["updated_by"] == "clin_a" and rows["heart_rate"]["updated_by"] == "default"
    conn = sqlite3.connect(client.app.state.db_path)
    audited = [a for (a,) in conn.execute("SELECT action FROM audit_log WHERE action LIKE 'SET threshold%'")]
    assert audited == ["SET threshold spo2 94.0-None"]


@pytest.mark.parametrize("body", [{"spo2": {"low": 99, "high": 90}}, {"spo2": {"low": 10}}, {"weight": {"low": 1}},
                                  {"glucose": {"low": 60}}])   # P001 is not diabetic
def test_bad_thresholds_rejected(system, body):
    client, logins = system
    assert client.put("/patients/P001/thresholds", json=body, headers=login(client, logins, "clin_a")).status_code == 422


def test_only_the_assigned_clinician_changes_thresholds(system):
    client, logins = system
    body = {"spo2": {"low": 80}}
    assert client.put("/patients/P001/thresholds", json=body, headers=login(client, logins, "clin_b")).status_code == 403
    assert client.put("/patients/P001/thresholds", json=body, headers=login(client, logins, "p001")).status_code == 403


def test_incomplete_reading_past_a_limit_still_alerts(system):     # R9: no missed alert
    client, _ = system
    r = client.post("/readings", json=reading("P001", spo2=82), headers=DEVICE).json()
    assert r["status"] == "Critical" and r["model_status"] is None and r["alert_id"]


# ----- the dashboard service talks to the API only over HTTP (R8, R11) ----------------------
@pytest.fixture()
def dash(system):
    api, logins = system
    with TestClient(create_dashboard(client=api)) as browser:
        yield browser, logins


def test_dashboard_page_and_security_headers(dash):
    browser, _ = dash
    page = browser.get("/")
    assert page.status_code == 200 and "Smart Vitals" in page.text
    assert "default-src 'self'" in page.headers["content-security-policy"]
    assert page.headers["x-frame-options"] == "DENY"


def test_dashboard_login_sets_httponly_cookie_and_forwards(dash):
    browser, logins = dash
    r = browser.post("/login", json={"username": "clin_a", "password": logins["clin_a"]})
    assert r.status_code == 200 and "httponly" in r.headers["set-cookie"].lower()
    assert "token" not in r.json()                                # the page script never sees the token
    assert len(browser.get("/api/patients").json()) == 7
    assert browser.get("/api/patients/P002/readings").status_code == 403


def test_dashboard_without_login_gets_nothing(dash):
    browser, _ = dash
    assert browser.get("/api/patients").status_code == 401
    assert browser.get("/api/devices").status_code == 404            # not on the allow-list
