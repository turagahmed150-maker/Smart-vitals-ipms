"""The five vital signs, what values are physically possible, and the incoming reading format (R9).

"Possible" is deliberately wide: it rejects sensor faults (SpO2 of 150 %, a heart rate of 0 from a
loose strap), not worrying values. A worrying but possible value must reach the model and raise an alert.
"""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

VITALS = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature", "glucose"]
CORE_VITALS = VITALS[:-1]   # glucose is only measured for patients with diabetes

UNITS = {"heart_rate": "bpm", "spo2": "%", "systolic_bp": "mmHg", "diastolic_bp": "mmHg",
         "temperature": "°C", "glucose": "mg/dL"}

# Values outside these limits cannot come from a living patient: they are sensor faults.
POSSIBLE = {
    "heart_rate": (20, 250),
    "spo2": (50, 100),
    "systolic_bp": (50, 260),
    "diastolic_bp": (25, 160),
    "temperature": (30.0, 43.5),
    "glucose": (20, 600),
}

# With fewer than this many core vitals, the reading is too incomplete for the model to judge fairly.
MIN_CORE_VITALS = 3


class Reading(BaseModel):
    """One message from the edge gateway (the simulator)."""
    reading_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    patient_id: str = Field(min_length=1, max_length=16, pattern=r"^[A-Za-z0-9_-]+$")
    measured_at: datetime
    heart_rate: Optional[float] = None
    spo2: Optional[float] = None
    systolic_bp: Optional[float] = None
    diastolic_bp: Optional[float] = None
    temperature: Optional[float] = None
    glucose: Optional[float] = None
    edge_flags: list[str] = Field(default_factory=list, max_length=20)

    @field_validator(*VITALS)
    @classmethod
    def possible(cls, value, info):
        """Reject the whole reading if any value is physically impossible (the edge should have removed it)."""
        if value is None:
            return None
        low, high = POSSIBLE[info.field_name]
        if not (low <= value <= high):
            raise ValueError(f"{value} is not a possible {info.field_name} (allowed {low} to {high})")
        return value

    @field_validator("measured_at")
    @classmethod
    def has_timezone(cls, value: datetime):
        if value.tzinfo is None:
            raise ValueError("measured_at needs a timezone, e.g. 2026-12-01T10:00:00Z")
        return value

    def vitals(self) -> dict:
        return {v: getattr(self, v) for v in VITALS}
