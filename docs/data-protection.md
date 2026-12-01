# Data protection choices (R7)

A record of how the Smart Vitals prototype handles personal health data, with reference to UK GDPR and the
Data Protection Act 2018. It lists what the code does and what is **not** done; the critical discussion belongs
in the report.

## 1. No real patient data
- Every patient, clinician and reading is **synthetic**: created by `app/seed.py` (people) and `simulator/` or
  notebook 01 (readings). Patients are called `Patient 001`... and clinicians `Clinician A (synthetic)`.
- The training data `data/demo_vitals.csv` is simulated; its labels come from an invented points rule, not a clinical score.
- A test (`tests/test_privacy_and_risk.py`) checks the seeded people are pseudonyms.

## 2. If this were real: the legal footing (assumption for the report)
Health data is **special category data** (UK GDPR Article 9). For an NHS-commissioned service such as MedLink, the
usual footing would be Article 6(1)(e) (public task) with Article 9(2)(h) (provision of health care) and DPA 2018
Schedule 1, Part 1, paragraph 2. A **Data Protection Impact Assessment** would be required before a pilot
(Article 35: large-scale processing of special category data with new technology). The NHS Caldicott Principles
would also apply.

## 3. Choices built into the code (data protection by design, Article 25)

| Principle (Article 5) | What the prototype does | Where |
|---|---|---|
| Data minimisation | Stores a pseudonymous ID, conditions, risk level and vital signs only. No name, NHS number, date of birth, address or location. Glucose is dropped for patients without diabetes. | `app/db.py`, `app/main.py` |
| Purpose limitation | Readings are used to classify, alert and show trends. No analytics, marketing or third-party sharing. | whole system |
| Accuracy | Impossible values are removed at the edge and rejected by the API; missing values stay missing (never invented); late readings are flagged. | `simulator/edge.py`, `app/vitals.py` |
| Integrity and confidentiality (Article 32) | Passwords hashed with salted PBKDF2-SHA256 (600,000 iterations); random session tokens, stored only as hashes, expire after 8 hours; account locked after 5 failed logins; clinicians see only their own patients, patients only themselves; the dashboard keeps the token in an HttpOnly, SameSite=Strict cookie and sends strict security headers (CSP, no framing, no caching). | `app/security.py`, `app/main.py`, `dashboard/server.py` |
| Accountability | Every login, view, refused access, threshold change and alert acknowledgement is written to an audit log with user and time. | `audit_log` table |
| Storage | The database lives in `data/private/` and secrets in `.env` and `secrets/`, all git-ignored; a test checks none of them is tracked. | `.gitignore`, `tests/test_privacy_and_risk.py` |
| Transparency and access (Articles 13 to 15) | A patient can log in and see their own readings, alerts and thresholds. | dashboard patient view |

## 4. Automated decisions (Article 22)
The model's output is **decision support**: it raises an alert for a clinician, who decides what to do and
acknowledges it. No treatment decision is made automatically. Each alert shows **why** it was raised
(`app/explain.py`), so a clinician can challenge it.

## 5. Known gaps (must be fixed before any real use)
- **No encryption in transit:** the prototype uses plain HTTP on one computer (`127.0.0.1`). A real deployment needs TLS.
- **No encryption at rest:** the SQLite file is not encrypted; a real deployment would use an encrypted volume or database.
- **No retention rule:** readings are kept forever. A real service needs a retention period and automatic deletion.
- **One shared device key** for all sensors; a real deployment would give each device its own credential, revocable.
- **No admin role:** patients and clinicians are created by a script, not through an audited admin screen.
- **Audit log is in the same database** a privileged attacker could edit; a real system would ship it elsewhere.
- **Rights requests** (correction, erasure, export) are not built in.
