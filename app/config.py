"""Settings for the API service (the "cloud" side of Smart Vitals).

Secrets (the device key) come from environment variables or the git-ignored .env file,
never from the code. Patient data lives in data/private/, which git also ignores.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_env(path: Path = ROOT / ".env") -> None:
    """Read KEY=value lines from .env into os.environ (values already set win)."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


load_env()

DB_PATH = Path(os.environ.get("SMARTVITALS_DB", ROOT / "data" / "private" / "smartvitals.db"))
MODEL_PATH = Path(os.environ.get("SMARTVITALS_MODEL", ROOT / "models" / "first_model.joblib"))
MODEL_INFO_PATH = MODEL_PATH.with_suffix(".json")
SECRETS_DIR = ROOT / "secrets"

SESSION_HOURS = 8                  # a login lasts one clinical shift
LATE_AFTER_SECONDS = 10 * 60       # a reading measured more than 10 minutes before it arrives is "late"
FUTURE_TOLERANCE_SECONDS = 60      # allow small clock differences between device and server


def device_key() -> str:
    """The shared key the simulator (edge gateway) uses to send readings."""
    return os.environ.get("SMARTVITALS_DEVICE_KEY", "")
