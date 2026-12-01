"""Extra feature: every alert explains which vitals caused it."""
from conftest import CALM, DANGER, DEVICE, login, reading


def send(client, body):
    return client.post("/readings", json=body, headers=DEVICE).json()


def test_critical_alert_names_the_vitals_that_caused_it(system):
    client, logins = system
    r = send(client, reading("P001", **{**CALM, "spo2": 84, "heart_rate": 140}))
    assert r["status"] == "Critical"
    explained = [x for x in r["reasons"] if x["source"] == "explain"]
    assert explained, r["reasons"]
    assert {x["vital"] for x in explained} & {"spo2", "heart_rate"}
    top = explained[0]
    assert top["score"] > top["score_without"] and top["toward"] == "Critical"
    alert = client.get("/alerts", headers=login(client, logins, "clin_a")).json()[0]
    assert any(x["source"] == "explain" for x in alert["reasons"])        # stored with the alert


def test_a_calm_vital_is_not_blamed(system):
    client, _ = system
    r = send(client, reading("P001", **{**CALM, "spo2": 84}))
    blamed = {x["vital"] for x in r["reasons"] if x["source"] == "explain"}
    assert "temperature" not in blamed and "diastolic_bp" not in blamed


def test_normal_reading_has_no_explanation(system):
    client, _ = system
    assert send(client, reading("P001", **CALM))["reasons"] == []


def test_usual_values_come_from_the_patients_own_normal_readings(system):
    from app import db
    from app.explain import TYPICAL, usual_values
    client, _ = system
    conn = db.connect(client.app.state.db_path)
    assert usual_values(conn, "P001") == TYPICAL                      # no history yet: typical values
    for _ in range(6):
        send(client, reading("P001", **{**CALM, "heart_rate": 58}))
    assert usual_values(conn, "P001")["heart_rate"] == 58             # now this patient's own baseline
    r = send(client, reading("P001", **{**CALM, "heart_rate": 140, "spo2": 84}))
    hr = [x for x in r["reasons"] if x["source"] == "explain" and x["vital"] == "heart_rate"]
    assert hr and hr[0]["usual"] == 58
