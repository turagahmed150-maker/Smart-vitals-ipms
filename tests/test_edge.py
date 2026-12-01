"""Edge/cloud split tests (R11, R9)."""
from app.vitals import POSSIBLE as CLOUD_LIMITS
from simulator.__main__ import run
from simulator.edge import POSSIBLE as EDGE_LIMITS, edge_check
from simulator.sender import Sender


def test_edge_and_cloud_agree_on_possible_values():
    assert EDGE_LIMITS == CLOUD_LIMITS


def test_edge_removes_impossible_value_and_flags_it():
    clean, flags = edge_check({"heart_rate": 72, "spo2": 150, "systolic_bp": 120, "diastolic_bp": 80,
                               "temperature": 36.8, "glucose": None}, diabetic=False)
    assert clean["spo2"] is None and flags == ["impossible:spo2=150"] and clean["edge_flags"] == flags


def test_edge_flags_missing_vitals_and_missing_glucose_only_for_diabetics():
    reading = {"heart_rate": None, "spo2": 97, "systolic_bp": 120, "diastolic_bp": 80, "temperature": 36.8,
               "glucose": None}
    assert edge_check(reading, diabetic=False)[1] == ["missing:heart_rate"]
    assert edge_check(reading, diabetic=True)[1] == ["missing:heart_rate", "missing:glucose"]


def quiet_run(client, edge):
    sender = Sender("", "test-device-key", client=client, sleep=lambda s: None)
    return run(sender, rounds=4, interval=0, seed=3, faults=True, decline=None, log=lambda *a: None,
               sleep=lambda s: None, edge=edge)


def test_with_edge_on_nothing_is_rejected_by_the_cloud(system):
    client, _ = system
    totals = quiet_run(client, edge=True)
    assert totals["rejected"] == 0 and totals["edge:impossible"] == totals["fault:impossible"] > 0


def test_with_edge_off_the_cloud_still_rejects_glitches(system):   # defence in depth
    client, _ = system
    totals = quiet_run(client, edge=False)
    assert totals["rejected"] == totals["fault:impossible"] > 0


def test_edge_flags_are_stored_with_the_reading(system):
    import sqlite3
    client, _ = system
    totals = quiet_run(client, edge=True)
    conn = sqlite3.connect(client.app.state.db_path)
    flagged = conn.execute("SELECT COUNT(*) FROM readings WHERE edge_flags != '[]'").fetchone()[0]
    assert flagged > 0 and totals["edge:missing"] + totals["edge:impossible"] > 0
