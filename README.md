# Smart Vitals: Intelligent Patient Monitoring System

> A prototype that streams simulated patient vital signs, classifies each reading as Normal, Warning or Critical, alerts the assigned clinician, and shows trends on a clinician dashboard.

**Student:** Md Toriqul Islam (ID 98168824) · **Module:** CMS22301 Intelligent Systems and Emerging Technologies · Ravensbourne University London

**Synthetic data only.** Every patient, clinician and reading in this project is invented. No real patient data is used.

## What it is
A remote-monitoring prototype for MedLink Community Health Trust, built as three small services:

- **Simulator (edge):** pretends to be wearable sensors for 20 patients with hypertension, diabetes or arrhythmia. It checks each reading quickly (removing impossible values, flagging missing ones) and sends it to the API, retrying with backoff if the network fails.
- **API (cloud):** checks each reading again and classifies it with a machine-learning model (a random forest) as Normal, Warning or Critical. It also applies the clinician's per-patient alert limits and stores the history in SQLite. When a reading is Critical, it raises an alert to that patient's clinician with the patient ID, the vitals, the time, and *why* (which vitals caused it).
- **Dashboard:** clinicians log in to see only their own patients: trend charts, an alert inbox, and a form to set each patient's alert limits. Patients can log in to see only their own record.

## Architecture
Three services that talk only over HTTP, with an edge/cloud split. The diagram and reasons are in [`docs/architecture.md`](docs/architecture.md).

## Install
Needs Python 3.14 (tested on Windows 11 with PowerShell). From the project folder:
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest                       # expect: 59 passed
```

## Start the demo
**Once:** create the synthetic patients, clinicians and logins:
```powershell
python -m app.seed           # use  python -m app.seed --reset  to start again from an empty database
```
Then start the three services, each in its own terminal with the venv activated:
```powershell
python -m app                # 1. API (cloud):  http://127.0.0.1:8000/docs
python -m dashboard          # 2. Dashboard:    http://127.0.0.1:8080
python -m simulator          # 3. Sensor feed (edge): 20 patients, 40 rounds, one round every 5 s
```
Or run `powershell -ExecutionPolicy Bypass -File .\start-demo.ps1` to open all three windows and the browser.

Useful simulator options: `--rounds 10 --interval 1` (faster), `--no-faults` (no dropouts or glitches), and `--no-edge` (switches the edge check off, to show the API still rejects impossible values).

## Demo logins
After seeding, the usernames and passwords are in **`secrets\demo-logins.txt`**. The file is created on your machine and is never committed to git.

| Username | Who | Sees |
|---|---|---|
| `clin_a`, `clin_b`, `clin_c` | three synthetic clinicians | only the patients assigned to them (7, 7 and 6) |
| `p001` … `p020` | the synthetic patients | only their own readings, alerts and limits |

Patient P011 (clin_b) slowly gets worse during a simulator run, which makes a good trend to show.

## How the requirements are met
- Test cases for R1 to R11, with results and the screenshots to take: [`docs/test-evidence.md`](docs/test-evidence.md)
- Data protection (UK GDPR) choices and known gaps: [`docs/data-protection.md`](docs/data-protection.md)
- Requirements checklist: [`docs/requirements-checklist.md`](docs/requirements-checklist.md)

## Data
Simulated, and how the labels were made: [`data/DATA_CARD.md`](data/DATA_CARD.md). No real patient data is used.

## Model and results
Tested on 12 patients the model never saw (`notebooks/01_first_model.ipynb`):

| Measure | Baseline | My model (random forest) | My target |
|---|---|---|---|
| Recall for Critical | 0.000 | 0.814 | 0.90 |
| F1 (macro) | 0.288 | 0.837 | |

A second model type (gradient boosting) and 5-fold cross-validation by patient are in `notebooks/02_second_model.ipynb`. The comparison table is in [`docs/results/model_comparison.md`](docs/results/model_comparison.md).

## Assumptions and limitations
See [`docs/assumptions.md`](docs/assumptions.md). What the prototype cannot do, and who it could fail.

## Use of AI tools
AI assistants were used in this project, and every use is declared in [`docs/ai-use-log.md`](docs/ai-use-log.md) (date, what was done, which files changed):
- **Claude Code** (Anthropic) filled the code blanks in notebook 01. It also wrote most of the code in `app/`, `simulator/`, `dashboard/` and `tests/`, notebook 02, and the docs listed in the log.
- **Claude** (chat) gave step-by-step guidance.

The "Your answer" boxes in the notebooks, the report and the reflections are my own work. [`docs/my-notes.md`](docs/my-notes.md) and [`docs/explain-for-demo.md`](docs/explain-for-demo.md) explain each part in plain English (also AI-written, as the log records).

## References
Harvard style: [`docs/report/references.md`](docs/report/references.md).
