"""The edge check (R11): a quick, cheap check that runs on the gateway BEFORE a reading is sent.

In a real deployment this would run on the patient's phone or home hub, next to the sensors.
It does only simple work that needs no model and no patient history:
- drop values that are physically impossible (sensor glitches), so they never reach the model;
- flag vitals that are missing (sensor dropout), so the cloud knows the gap is a fault, not a value.
The ML model, alert decisions and storage stay in the cloud API.

The API checks the same limits again (defence in depth): the cloud never trusts the edge blindly.
This copy is kept here on purpose, because the edge is a separate service with no access to the API's code.
"""

POSSIBLE = {                       # must match app/vitals.py (a test checks this)
    "heart_rate": (20, 250),
    "spo2": (50, 100),
    "systolic_bp": (50, 260),
    "diastolic_bp": (25, 160),
    "temperature": (30.0, 43.5),
    "glucose": (20, 600),
}
CORE = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature"]


def edge_check(reading: dict, diabetic: bool) -> tuple[dict, list[str]]:
    """Return a cleaned copy of the reading and the flags describing what was changed or missing."""
    clean, flags = dict(reading), []
    for vital, (low, high) in POSSIBLE.items():
        value = clean.get(vital)
        if value is None:
            if vital in CORE or (vital == "glucose" and diabetic):
                flags.append(f"missing:{vital}")
            continue
        if not (low <= value <= high):
            flags.append(f"impossible:{vital}={value}")
            clean[vital] = None                     # a glitch is treated as "no reading", never as a value
    if not diabetic:
        clean["glucose"] = None
    clean["edge_flags"] = flags
    return clean, flags
