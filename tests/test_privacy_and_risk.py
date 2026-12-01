"""R1 (risk levels from conditions and history) and R7 (synthetic data only, secrets kept out of git)."""
import sqlite3
import subprocess
from pathlib import Path

from app.seed import risk_level

ROOT = Path(__file__).resolve().parents[1]


def test_risk_rule_low_medium_high():                                  # R1
    assert risk_level("hypertension", 0) == 1                            # one condition, no admissions: Low
    assert risk_level("hypertension, diabetes", 0) == 2                  # two conditions: Medium
    assert risk_level("cardiac arrhythmia", 0) == 2                      # arrhythmia counts double: Medium
    assert risk_level("diabetes", 2) == 3                                # admissions push it up: High
    assert risk_level("cardiac arrhythmia, hypertension", 1) == 3


def test_seeded_people_are_synthetic_pseudonyms(system):               # R7
    client, _ = system
    conn = sqlite3.connect(client.app.state.db_path)
    names = [r[0] for r in conn.execute("SELECT display_name FROM patients")]
    assert len(names) == 20 and all(n.startswith("Patient ") for n in names)
    clinicians = [r[0] for r in conn.execute("SELECT display_name FROM clinicians")]
    assert all("(synthetic)" in n for n in clinicians)


def test_passwords_never_stored_in_plain_text(system):                 # R5, R7
    client, logins = system
    conn = sqlite3.connect(client.app.state.db_path)
    stored = " ".join(r[0] for r in conn.execute("SELECT password_hash FROM users"))
    assert not any(password in stored for password in logins.values())


def test_secrets_and_patient_database_are_git_ignored():               # R7
    for path in [".env", "secrets/demo-logins.txt", "data/private/smartvitals.db"]:
        result = subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT)
        assert result.returncode == 0, f"{path} is not ignored by git"


def test_no_secrets_tracked_by_git():                                  # R7
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert not [t for t in tracked if t == ".env" or t.startswith("secrets/") or t.startswith("data/private/")]
