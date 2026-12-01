"""Simulated wearable sensors for one patient (R2). No real patient data: every number is generated.

The vital-sign formulas match the demo data the model was trained on (notebook 01), so the model
sees the kind of readings it learned from. Faults are added on purpose to test R9.
"""
import random
import uuid
from datetime import datetime, timezone


class PatientSensors:
    """One patient's wearable: heart rate, SpO2, blood pressure, temperature (+ glucose if diabetic)."""

    def __init__(self, patient_id: str, risk_level: int, diabetic: bool, rng: random.Random):
        self.patient_id, self.risk_level, self.diabetic, self.rng = patient_id, risk_level, diabetic, rng
        self.base_hr = rng.gauss(72, 7)                       # each person has their own normal
        self.base_sys = rng.gauss(118, 9) + 6 * risk_level
        self.decline = 0.0                                    # > 0 when the patient is slowly getting worse

    def unwell_amount(self) -> float:
        """0 most of the time. Higher-risk patients have more unwell readings."""
        if self.decline:
            return self.decline
        return self.rng.uniform(0.15, 1.5) if self.rng.random() < 0.05 * self.risk_level + 0.03 else 0.0

    def read(self, when: datetime | None = None) -> dict:
        r, k = self.rng, self.unwell_amount()
        systolic = self.base_sys + r.gauss(0, 8) + k * r.choice([-35, 55])
        reading = {
            "reading_id": uuid.uuid4().hex,                   # unique, so the API can spot duplicates
            "patient_id": self.patient_id,
            "measured_at": (when or datetime.now(timezone.utc)).isoformat(timespec="seconds"),
            "heart_rate": round(self.base_hr + r.gauss(0, 6) + k * r.choice([-22, 38])),
            "spo2": round(min(100.0, r.gauss(97, 1.1) - k * r.uniform(2, 7)), 1),
            "systolic_bp": round(systolic),
            "diastolic_bp": round(0.55 * systolic + r.gauss(12, 5)),
            "temperature": round(r.gauss(36.8, 0.3) + k * r.uniform(0, 2.2), 1),
            "glucose": round(r.gauss(135, 25) + k * r.choice([-60, 150])) if self.diabetic else None,
        }
        return reading


# ----- faults, added on purpose (R9) --------------------------------------------------------
FAULT_RATES = {
    "dropout": 0.04,        # one sensor sends nothing (loose strap, flat battery)
    "big_dropout": 0.01,    # most sensors send nothing (device off the wrist)
    "impossible": 0.02,     # a sensor glitch sends a value no living patient could have
    "duplicate": 0.03,      # the same message is sent twice (network retry)
    "late": 0.02,           # the reading was stored on the device while offline and arrives late
}
GLITCHES = [("spo2", 150), ("heart_rate", 0), ("temperature", 0.0), ("systolic_bp", 400), ("heart_rate", 999)]
CORE = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature"]


def add_faults(reading: dict, rng: random.Random, rates: dict = FAULT_RATES) -> tuple[dict, list[str]]:
    """Return a copy of the reading with faults added, and the names of the faults (for the summary)."""
    reading, faults = dict(reading), []
    if rng.random() < rates["dropout"]:
        reading[rng.choice(CORE)] = None
        faults.append("dropout")
    if rng.random() < rates["big_dropout"]:
        for vital in rng.sample(CORE, 4):
            reading[vital] = None
        faults.append("big_dropout")
    if rng.random() < rates["impossible"]:
        vital, value = rng.choice(GLITCHES)
        reading[vital] = value
        faults.append("impossible")
    if rng.random() < rates["late"]:
        faults.append("late")
    if rng.random() < rates["duplicate"]:
        faults.append("duplicate")
    return reading, faults
