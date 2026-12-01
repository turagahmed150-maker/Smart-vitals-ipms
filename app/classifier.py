"""Load the trained model from notebook 01 and classify one reading (R3)."""
import json
from pathlib import Path

import joblib
import pandas as pd


class Classifier:
    def __init__(self, model_path: Path, info_path: Path):
        self.model = joblib.load(model_path)
        info = json.loads(info_path.read_text(encoding="utf-8"))
        self.features: list[str] = info["features"]   # the exact columns, in the order the model learned them
        self.labels: list[str] = info["labels"]
        self.name = model_path.name

    def frame(self, vitals: dict, risk_level: int, diabetic: int) -> pd.DataFrame:
        row = {**vitals, "risk_level": risk_level, "diabetic": diabetic}
        return pd.DataFrame([[row.get(f) for f in self.features]], columns=self.features, dtype=float)

    def predict(self, vitals: dict, risk_level: int, diabetic: int) -> str:
        """Missing vitals arrive as NaN; the pipeline's imputer fills them, so a dropout cannot crash it."""
        return str(self.model.predict(self.frame(vitals, risk_level, diabetic))[0])

    def predict_many(self, rows: pd.DataFrame) -> list[str]:
        return [str(p) for p in self.model.predict(rows[self.features].astype(float))]
