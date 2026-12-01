"""Smart Vitals API: the "cloud" service.

It receives readings from the edge gateway (simulator), classifies them with the ML model, stores
the history, raises alerts for Critical readings, and serves data to logged-in users only.
Start it with:  python -m app
"""
import json
import math
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from . import config, db, rules
from .classifier import Classifier
from .explain import explain, usual_values
from .security import new_token, same_secret, token_hash, verify_password
from .vitals import CORE_VITALS, MIN_CORE_VITALS, POSSIBLE, UNITS, VITALS, Reading

RISK_NAMES = {1: "Low", 2: "Medium", 3: "High"}
MAX_FAILED_LOGINS = 5           # then the account is locked for 15 minutes
LOCKOUT = timedelta(minutes=15)


def now() -> datetime:
    return datetime.now(timezone.utc)


def iso(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def create_app(db_path: Path = config.DB_PATH, model_path: Path = config.MODEL_PATH) -> FastAPI:
    app = FastAPI(title="Smart Vitals API", version="1.0",
                  description="Synthetic data only. No real patient data is used.")
    db.init(db_path)
    app.state.db_path = db_path
    app.state.classifier = Classifier(model_path, model_path.with_suffix(".json"))

    # ----- helpers shared by the endpoints -------------------------------------------------
    def get_conn():
        conn = db.connect(app.state.db_path)
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def audit(conn, username, action, patient_id=None):
        conn.execute("INSERT INTO audit_log (at, username, action, patient_id) VALUES (?, ?, ?, ?)",
                     (iso(now()), username, action, patient_id))

    def current_user(authorization: str = Header(default=""), conn=Depends(get_conn)) -> dict:
        token = authorization.removeprefix("Bearer ").strip()
        row = conn.execute(
            "SELECT u.username, u.role, u.clinician_id, u.patient_id, s.expires_at FROM sessions s "
            "JOIN users u ON u.username = s.username WHERE s.token_hash = ?", (token_hash(token),)).fetchone()
        if not token or row is None or row["expires_at"] < iso(now()):
            raise HTTPException(401, "please log in")
        return dict(row)

    def require_device(x_device_key: str = Header(default="")) -> None:
        if not same_secret(x_device_key, config.device_key()):
            raise HTTPException(401, "unknown device")

    def patient_for(conn, user: dict, patient_id: str) -> sqlite3.Row:
        """R5: a clinician sees only patients assigned to them; a patient sees only themselves."""
        row = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        allowed = row is not None and (
            (user["role"] == "clinician" and row["clinician_id"] == user["clinician_id"])
            or (user["role"] == "patient" and row["patient_id"] == user["patient_id"]))
        if not allowed:
            audit(conn, user["username"], "DENIED view", patient_id)
            conn.commit()
            raise HTTPException(403, "you do not have access to this patient")
        return row

    def patient_json(row) -> dict:
        return {"patient_id": row["patient_id"], "display_name": row["display_name"],
                "conditions": row["conditions"], "risk_level": row["risk_level"],
                "risk": RISK_NAMES[row["risk_level"]], "diabetic": bool(row["diabetic"]),
                "clinician_id": row["clinician_id"]}

    def reading_json(row) -> dict:
        out = {k: row[k] for k in ["reading_id", "patient_id", "measured_at", "received_at", "status",
                                   "model_status", *VITALS]}
        out.update(late=bool(row["late"]), edge_flags=json.loads(row["edge_flags"]),
                   reasons=json.loads(row["reasons"]))
        return out

    def alert_json(row) -> dict:
        out = dict(row)
        out.update(vitals=json.loads(row["vitals"]), reasons=json.loads(row["reasons"]), late=bool(row["late"]))
        return out

    # ----- health and login ----------------------------------------------------------------
    @app.get("/health")
    def health():
        return {"status": "ok", "model": app.state.classifier.name}

    class Login(BaseModel):
        username: str
        password: str

    @app.post("/auth/login")
    def login(body: Login, conn=Depends(get_conn)):
        since = iso(now() - LOCKOUT)
        failures = conn.execute("SELECT COUNT(*) FROM audit_log WHERE username = ? AND action = 'LOGIN failed' "
                                "AND at > ?", (body.username, since)).fetchone()[0]
        if failures >= MAX_FAILED_LOGINS:
            raise HTTPException(429, "too many failed attempts: try again in 15 minutes")
        user = conn.execute("SELECT * FROM users WHERE username = ?", (body.username,)).fetchone()
        if user is None or not verify_password(body.password, user["password_hash"]):
            audit(conn, body.username, "LOGIN failed")
            conn.commit()
            raise HTTPException(401, "wrong username or password")   # same message either way: no hints
        token = new_token()
        conn.execute("INSERT INTO sessions VALUES (?, ?, ?)",
                     (token_hash(token), user["username"], iso(now() + timedelta(hours=config.SESSION_HOURS))))
        audit(conn, user["username"], "LOGIN ok")
        return {"token": token, "role": user["role"], "username": user["username"]}

    @app.post("/auth/logout")
    def logout(authorization: str = Header(default=""), conn=Depends(get_conn)):
        conn.execute("DELETE FROM sessions WHERE token_hash = ?",
                     (token_hash(authorization.removeprefix("Bearer ").strip()),))
        return {"ok": True}

    @app.get("/me")
    def me(user=Depends(current_user)):
        return {k: user[k] for k in ["username", "role", "clinician_id", "patient_id"]}

    # ----- the IoT feed (edge gateway -> cloud) --------------------------------------------
    @app.get("/devices", dependencies=[Depends(require_device)])
    def devices(conn=Depends(get_conn)):
        """The patients the gateway should stream, and which have a glucose sensor."""
        rows = conn.execute("SELECT patient_id, risk_level, diabetic FROM patients ORDER BY patient_id")
        return [{"patient_id": r["patient_id"], "risk_level": r["risk_level"], "diabetic": bool(r["diabetic"])}
                for r in rows]

    @app.post("/readings", dependencies=[Depends(require_device)])
    def receive_reading(reading: Reading, conn=Depends(get_conn)):
        received = now()
        if reading.measured_at - received > timedelta(seconds=config.FUTURE_TOLERANCE_SECONDS):
            raise HTTPException(422, "measured_at is in the future: check the device clock")
        old = conn.execute("SELECT status FROM readings WHERE reading_id = ?", (reading.reading_id,)).fetchone()
        if old:   # R9: a resent message (e.g. after a network retry) must not raise a second alert
            return {"reading_id": reading.reading_id, "duplicate": True, "status": old["status"], "alert_id": None}
        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (reading.patient_id,)).fetchone()
        if patient is None:
            raise HTTPException(404, f"unknown patient {reading.patient_id}")

        vitals = reading.vitals()
        if not patient["diabetic"]:
            vitals["glucose"] = None             # glucose is only monitored for patients with diabetes
        late = (received - reading.measured_at).total_seconds() > config.LATE_AFTER_SECONDS
        status, model_status, reasons = classify(conn, patient, vitals)

        try:
            conn.execute(
                "INSERT INTO readings (reading_id, patient_id, measured_at, received_at, "
                + ", ".join(VITALS) + ", edge_flags, status, model_status, reasons, late) "
                "VALUES (" + ", ".join("?" * (4 + len(VITALS) + 5)) + ")",
                (reading.reading_id, reading.patient_id, iso(reading.measured_at), iso(received),
                 *[vitals[v] for v in VITALS], json.dumps(reading.edge_flags), status, model_status,
                 json.dumps(reasons), int(late)))
        except sqlite3.IntegrityError:           # the same reading arrived twice at the same moment
            return {"reading_id": reading.reading_id, "duplicate": True, "status": status, "alert_id": None}

        alert_id = None
        if status == "Critical":                 # R4: alert the assigned clinician
            cur = conn.execute(
                "INSERT INTO alerts (reading_id, patient_id, clinician_id, created_at, measured_at, vitals, "
                "reasons, late) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (reading.reading_id, reading.patient_id, patient["clinician_id"], iso(received),
                 iso(reading.measured_at), json.dumps(vitals), json.dumps(reasons), int(late)))
            alert_id = cur.lastrowid
        return {"reading_id": reading.reading_id, "duplicate": False, "status": status,
                "model_status": model_status, "late": late, "alert_id": alert_id, "reasons": reasons}

    def limits_for(conn, patient_id: str) -> dict:
        rows = conn.execute("SELECT vital, low, high FROM thresholds WHERE patient_id = ?", (patient_id,))
        return {r["vital"]: (r["low"], r["high"]) for r in rows}

    def classify(conn, patient, vitals: dict) -> tuple[str, Optional[str], list]:
        """Decide the status of one reading. Returns (status, what the model said, reasons).

        Two checks, and the more serious one wins:
        1. the ML model (R3), when enough vitals arrived to judge fairly;
        2. the clinician's own limits for this patient (R10): a measured value past a limit is Critical.
        """
        present = [v for v in CORE_VITALS if vitals[v] is not None and not math.isnan(vitals[v])]
        over = rules.breaches(vitals, limits_for(conn, patient["patient_id"]))
        reasons = [{"source": "threshold", **b} for b in over]
        if len(present) < MIN_CORE_VITALS:
            # R9: too little data for the model. Guessing could raise a false alert or hide a real one,
            # so the model is skipped. A vital that DID arrive and crosses a limit still alerts (no missed alert).
            note = {"source": "incomplete", "present": len(present), "expected": len(CORE_VITALS)}
            return ("Critical" if over else "Incomplete"), None, reasons + [note]
        model_status = app.state.classifier.predict(vitals, patient["risk_level"], patient["diabetic"])
        if model_status != "Normal":
            # Extra feature: say which vitals pushed the model to this answer (app/explain.py)
            why = explain(app.state.classifier, vitals, patient["risk_level"], patient["diabetic"], model_status,
                          usual_values(conn, patient["patient_id"]))
            reasons[:0] = [{"source": "model", "status": model_status}, *why]
        return ("Critical" if over else model_status), model_status, reasons

    # ----- reading the data (logged-in users only) -----------------------------------------
    @app.get("/patients")
    def list_patients(user=Depends(current_user), conn=Depends(get_conn)):
        if user["role"] == "clinician":
            rows = conn.execute("SELECT * FROM patients WHERE clinician_id = ? ORDER BY risk_level DESC, patient_id",
                                (user["clinician_id"],)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (user["patient_id"],)).fetchall()
        out = []
        for r in rows:
            p = patient_json(r)
            last = conn.execute("SELECT status, measured_at FROM readings WHERE patient_id = ? "
                                "ORDER BY measured_at DESC LIMIT 1", (r["patient_id"],)).fetchone()
            p["last_status"] = last["status"] if last else None
            p["last_reading_at"] = last["measured_at"] if last else None
            p["open_alerts"] = conn.execute("SELECT COUNT(*) FROM alerts WHERE patient_id = ? AND acknowledged_at "
                                            "IS NULL", (r["patient_id"],)).fetchone()[0]
            out.append(p)
        return out

    @app.get("/patients/{patient_id}")
    def get_patient(patient_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        row = patient_for(conn, user, patient_id)
        audit(conn, user["username"], "VIEW patient", patient_id)
        return patient_json(row)

    @app.get("/patients/{patient_id}/readings")
    def get_readings(patient_id: str, limit: int = 200, user=Depends(current_user), conn=Depends(get_conn)):
        patient_for(conn, user, patient_id)
        audit(conn, user["username"], "VIEW readings", patient_id)
        rows = conn.execute("SELECT * FROM (SELECT * FROM readings WHERE patient_id = ? ORDER BY measured_at DESC "
                            "LIMIT ?) ORDER BY measured_at", (patient_id, max(1, min(limit, 2000)))).fetchall()
        return [reading_json(r) for r in rows]

    @app.get("/patients/{patient_id}/alerts")
    def get_patient_alerts(patient_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        patient_for(conn, user, patient_id)
        rows = conn.execute("SELECT * FROM alerts WHERE patient_id = ? ORDER BY created_at DESC, alert_id DESC",
                            (patient_id,)).fetchall()
        return [alert_json(r) for r in rows]

    # ----- per-patient alert thresholds (R10) -----------------------------------------------
    @app.get("/patients/{patient_id}/thresholds")
    def get_thresholds(patient_id: str, user=Depends(current_user), conn=Depends(get_conn)):
        patient_for(conn, user, patient_id)
        rows = conn.execute("SELECT * FROM thresholds WHERE patient_id = ? ORDER BY rowid", (patient_id,))
        return [{"vital": r["vital"], "low": r["low"], "high": r["high"], "unit": UNITS[r["vital"]],
                 "updated_by": r["updated_by"], "updated_at": r["updated_at"]} for r in rows]

    class Limit(BaseModel):
        low: Optional[float] = None
        high: Optional[float] = None

    @app.put("/patients/{patient_id}/thresholds")
    def set_thresholds(patient_id: str, body: dict[str, Limit], user=Depends(current_user), conn=Depends(get_conn)):
        """Only the patient's own clinician may change limits; every change is audited."""
        if user["role"] != "clinician":
            raise HTTPException(403, "only the assigned clinician can change thresholds")
        patient = patient_for(conn, user, patient_id)
        allowed = rules.default_thresholds(bool(patient["diabetic"]))
        for vital, limit in body.items():
            if vital not in allowed:
                raise HTTPException(422, f"no threshold for '{vital}' on this patient")
            lo, hi = POSSIBLE[vital]
            for value in (limit.low, limit.high):
                if value is not None and not (lo <= value <= hi):
                    raise HTTPException(422, f"{vital}: {value} is outside the possible range {lo} to {hi}")
            if limit.low is not None and limit.high is not None and limit.low >= limit.high:
                raise HTTPException(422, f"{vital}: the lower limit must be below the upper limit")
        current = limits_for(conn, patient_id)
        for vital, limit in body.items():
            if current.get(vital) == (limit.low, limit.high):
                continue                      # unchanged: no update and no audit entry
            conn.execute("UPDATE thresholds SET low = ?, high = ?, updated_by = ?, updated_at = ? "
                         "WHERE patient_id = ? AND vital = ?",
                         (limit.low, limit.high, user["username"], iso(now()), patient_id, vital))
            audit(conn, user["username"], f"SET threshold {vital} {limit.low}-{limit.high}", patient_id)
        return get_thresholds(patient_id, user, conn)

    @app.get("/alerts")
    def my_alerts(open_only: bool = False, user=Depends(current_user), conn=Depends(get_conn)):
        """The alert inbox of the logged-in clinician (R4)."""
        if user["role"] != "clinician":
            raise HTTPException(403, "only clinicians receive alerts")
        sql = "SELECT * FROM alerts WHERE clinician_id = ?" + (" AND acknowledged_at IS NULL" if open_only else "")
        rows = conn.execute(sql + " ORDER BY created_at DESC, alert_id DESC LIMIT 200",
                            (user["clinician_id"],)).fetchall()
        return [alert_json(r) for r in rows]

    @app.post("/alerts/{alert_id}/acknowledge")
    def acknowledge(alert_id: int, user=Depends(current_user), conn=Depends(get_conn)):
        row = conn.execute("SELECT * FROM alerts WHERE alert_id = ?", (alert_id,)).fetchone()
        if row is None or user["role"] != "clinician" or row["clinician_id"] != user["clinician_id"]:
            raise HTTPException(403, "not your alert")
        conn.execute("UPDATE alerts SET acknowledged_by = ?, acknowledged_at = ? WHERE alert_id = ? "
                     "AND acknowledged_at IS NULL", (user["username"], iso(now()), alert_id))
        audit(conn, user["username"], f"ACK alert {alert_id}", row["patient_id"])
        return {"ok": True}

    return app
