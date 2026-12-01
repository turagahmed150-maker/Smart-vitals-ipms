"""Per-patient alert thresholds (R10).

Every patient starts with these defaults; their clinician can change them on the dashboard.
The defaults are ASSUMPTIONS for the prototype, loosely based on the NEWS2 "red" ranges
(Royal College of Physicians, 2017) and NICE guidance on blood glucose. They are not clinical advice.
"""

DEFAULTS = {                     # vital: (alert below, alert above); None means "no limit on this side"
    "heart_rate": (40, 130),
    "spo2": (91, None),
    "systolic_bp": (90, 200),
    "diastolic_bp": (None, 120),
    "temperature": (35.0, 39.1),
}
GLUCOSE_DEFAULT = (70, 300)      # only for patients with diabetes


def default_thresholds(diabetic: bool) -> dict:
    out = dict(DEFAULTS)
    if diabetic:
        out["glucose"] = GLUCOSE_DEFAULT
    return out


def breaches(vitals: dict, limits: dict) -> list[dict]:
    """Which measured vitals are outside this patient's limits? A missing vital never breaches."""
    found = []
    for vital, (low, high) in limits.items():
        value = vitals.get(vital)
        if value is None:
            continue
        if low is not None and value < low:
            found.append({"vital": vital, "value": value, "limit": low, "side": "below"})
        elif high is not None and value > high:
            found.append({"vital": vital, "value": value, "limit": high, "side": "above"})
    return found
