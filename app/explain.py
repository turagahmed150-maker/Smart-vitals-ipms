"""Explain each alert: which vital signs made the model say Warning or Critical? (extra feature)

Method: a "what-if" test (a simple counterfactual, in the spirit of occlusion / perturbation explanations;
Molnar, 2022). For each measured vital, put it back to this patient's usual value and ask the model again.
If the model's score for the class it chose drops a lot, that vital is a reason. All the what-if rows are
sent to the model in one batch, so this costs one extra prediction call per non-Normal reading.

Limits (say these in the report): it tests one vital at a time, so two vitals that only matter together
may both look small; and it explains what the MODEL did, not what is clinically true.
"""
import math

import pandas as pd

# Fallback "usual" values when a patient has no Normal readings yet: middle of the healthy adult range
# (an assumption for the prototype, close to the centre of the synthetic training data).
TYPICAL = {"heart_rate": 72, "spo2": 97, "systolic_bp": 124, "diastolic_bp": 80, "temperature": 36.8, "glucose": 135}
MIN_DROP = 0.10          # a vital is a reason if putting it back to usual lowers the score by at least this


def usual_values(conn, patient_id: str, limit: int = 50) -> dict:
    """The median of this patient's recent Normal readings: their own baseline, not a population average."""
    rows = conn.execute("SELECT * FROM readings WHERE patient_id = ? AND status = 'Normal' "
                        "ORDER BY measured_at DESC LIMIT ?", (patient_id, limit)).fetchall()
    usual = dict(TYPICAL)
    if len(rows) >= 5:
        frame = pd.DataFrame([dict(r) for r in rows])
        for vital in TYPICAL:
            median = frame[vital].dropna().median()
            if not math.isnan(median):
                usual[vital] = round(float(median), 1)
    return usual


def explain(classifier, vitals: dict, risk_level: int, diabetic: int, chosen: str, usual: dict) -> list[dict]:
    """Return reasons like {"source": "explain", "vital": "spo2", "value": 86, "usual": 97,
    "toward": "Critical", "score": 0.92, "score_without": 0.31}, biggest effect first."""
    measured = [v for v in TYPICAL if vitals.get(v) is not None and (v != "glucose" or diabetic)]
    if not measured:
        return []
    rows = [classifier.frame(vitals, risk_level, diabetic)]
    for vital in measured:
        rows.append(classifier.frame({**vitals, vital: usual[vital]}, risk_level, diabetic))
    scores = classifier.model.predict_proba(pd.concat(rows, ignore_index=True))
    column = list(classifier.model.classes_).index(chosen)
    original = scores[0, column]
    reasons = []
    for vital, row in zip(measured, scores[1:]):
        drop = original - row[column]
        if drop >= MIN_DROP:
            reasons.append({"source": "explain", "vital": vital, "value": vitals[vital], "usual": usual[vital],
                            "toward": chosen, "score": round(float(original), 2),
                            "score_without": round(float(row[column]), 2)})
    reasons.sort(key=lambda r: r["score"] - r["score_without"], reverse=True)
    if not reasons:
        reasons.append({"source": "explain_combined", "toward": chosen, "score": round(float(original), 2)})
    return reasons
