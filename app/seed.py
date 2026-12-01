"""Create the synthetic pilot: 3 clinicians, 20 patients and their logins (R1, R5, R7).

Run once:  python -m app.seed        (add --reset to delete the database and start again)

Every person here is invented. Patient IDs are pseudonyms (P001...). Passwords are random,
written only to secrets/demo-logins.txt (git-ignored) and stored in the database as hashes.
The device key for the simulator is written to .env (git-ignored).
"""
import argparse
import secrets
import sys

from . import config, db
from .rules import default_thresholds
from .security import hash_password

CLINICIANS = [("C01", "Clinician A (synthetic)"), ("C02", "Clinician B (synthetic)"), ("C03", "Clinician C (synthetic)")]

# (conditions, admissions in the last year). Invented profiles covering the three conditions in the brief.
PROFILES = [
    ("hypertension", 0), ("diabetes", 0), ("hypertension, diabetes", 1), ("cardiac arrhythmia", 0),
    ("hypertension", 1), ("diabetes", 2), ("cardiac arrhythmia, hypertension", 1), ("hypertension", 0),
    ("diabetes", 0), ("hypertension, diabetes", 0), ("cardiac arrhythmia", 2), ("hypertension", 0),
    ("diabetes", 1), ("hypertension", 2), ("cardiac arrhythmia, diabetes", 0), ("hypertension", 0),
    ("diabetes", 0), ("hypertension, diabetes", 2), ("hypertension", 0), ("cardiac arrhythmia", 1),
]


def risk_level(conditions: str, admissions_last_year: int) -> int:
    """R1: Low / Medium / High from chronic conditions and clinical history.
    A rule INVENTED for this prototype (an assumption, not clinical guidance):
    1 point per condition, 2 for arrhythmia, plus 1 per admission in the last year (at most 2)."""
    points = sum(2 if "arrhythmia" in c else 1 for c in conditions.split(", "))
    points += min(admissions_last_year, 2)
    return 1 if points <= 1 else 2 if points == 2 else 3


def seed(conn) -> dict:
    """Fill an empty database. Returns {username: password} for the demo logins."""
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        raise SystemExit("The database already has users. Use --reset to start again.")
    logins = {}
    for cid, name in CLINICIANS:
        conn.execute("INSERT INTO clinicians VALUES (?, ?)", (cid, name))
        username = "clin_" + "abc"[int(cid[-1]) - 1]       # clin_a, clin_b, clin_c
        logins[username] = secrets.token_urlsafe(9)
        conn.execute("INSERT INTO users (username, password_hash, role, clinician_id) VALUES (?, ?, 'clinician', ?)",
                     (username, hash_password(logins[username]), cid))
    for i, (conditions, admissions) in enumerate(PROFILES, start=1):
        pid = f"P{i:03d}"
        clinician = CLINICIANS[(i - 1) % len(CLINICIANS)][0]
        diabetic = int("diabetes" in conditions)
        conn.execute("INSERT INTO patients VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (pid, f"Patient {i:03d}", conditions, admissions, risk_level(conditions, admissions),
                      diabetic, clinician))
        for vital, (low, high) in default_thresholds(bool(diabetic)).items():
            conn.execute("INSERT INTO thresholds (patient_id, vital, low, high, updated_by) VALUES (?, ?, ?, ?, 'default')",
                         (pid, vital, low, high))
        username = f"p{i:03d}"
        logins[username] = secrets.token_urlsafe(9)
        conn.execute("INSERT INTO users (username, password_hash, role, patient_id) VALUES (?, ?, 'patient', ?)",
                     (username, hash_password(logins[username]), pid))
    conn.commit()
    return logins


def write_secrets(logins: dict) -> None:
    config.SECRETS_DIR.mkdir(exist_ok=True)
    lines = ["# Demo logins for the SYNTHETIC Smart Vitals pilot. Never commit this file.", ""]
    lines += [f"{u:<8} {p}" for u, p in logins.items()]
    (config.SECRETS_DIR / "demo-logins.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    env = config.ROOT / ".env"
    text = env.read_text(encoding="utf-8") if env.exists() else ""
    if "SMARTVITALS_DEVICE_KEY=" not in text:
        env.write_text(text + f"SMARTVITALS_DEVICE_KEY={secrets.token_urlsafe(24)}\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reset", action="store_true", help="delete the existing database first")
    args = parser.parse_args(argv)
    if args.reset:
        for suffix in ["", "-wal", "-shm"]:
            config.DB_PATH.with_name(config.DB_PATH.name + suffix).unlink(missing_ok=True)
    db.init(config.DB_PATH)
    conn = db.connect(config.DB_PATH)
    print("Creating 3 clinicians and 20 patients (hashing 23 passwords takes a few seconds)...")
    logins = seed(conn)
    write_secrets(logins)
    risks = [r[0] for r in conn.execute("SELECT risk_level FROM patients")]
    print(f"Patients by risk: Low {risks.count(1)}, Medium {risks.count(2)}, High {risks.count(3)}")
    print("Logins written to secrets/demo-logins.txt; device key in .env (both git-ignored).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
