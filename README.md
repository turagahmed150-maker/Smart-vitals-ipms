# Smart Vitals: Intelligent Patient Monitoring System

> A prototype that streams simulated patient vital signs, classifies each reading as Normal, Warning or Critical, alerts the assigned clinician, and shows trends on a clinician dashboard.

**Student:** your name · **Module:** CMS22301 Intelligent Systems and Emerging Technologies · Ravensbourne University London

## What it does
Two or three sentences for MedLink: who uses it, and what happens when a reading is Critical.

## Architecture
![Architecture](docs/architecture.png)

Where readings come from, where the model runs (edge, cloud or both), what crosses each arrow, and which parts run as containers. Key decisions: [`docs/adr/`](docs/adr/).

## How the requirements are met
See [`docs/requirements-checklist.md`](docs/requirements-checklist.md): each requirement, where it is implemented, and the test that proves it.

## Data
Simulated or open, and how the labels were made: [`data/DATA_CARD.md`](data/DATA_CARD.md). No real patient data is used.

## Model and results
| Measure | Baseline | My model | My target |
|---|---|---|---|
| Recall for Critical | | | |
| F1 (macro) | | | |

Details and the confusion matrix: [`docs/results/`](docs/results/).

## How to run it
Windows PowerShell, from the project folder:
```powershell
.venv\Scripts\activate
pip install -r requirements.txt
pytest                       # 59 passed
python -m app.seed           # once: 3 synthetic clinicians, 20 synthetic patients; logins go to secrets\demo-logins.txt
```
Then start the three services, each in its own terminal (or run `.\start-demo.ps1` to open all three):
```powershell
python -m app                # 1. API (cloud): http://127.0.0.1:8000/docs
python -m dashboard          # 2. Dashboard: http://127.0.0.1:8080
python -m simulator          # 3. Sensor feed (edge): 20 patients, 40 rounds, one every 5 s
```
Start again from an empty database with `python -m app.seed --reset`. Architecture: [`docs/architecture.md`](docs/architecture.md). Test evidence: [`docs/test-evidence.md`](docs/test-evidence.md). Data protection: [`docs/data-protection.md`](docs/data-protection.md).

## Assumptions and limitations
See [`docs/assumptions.md`](docs/assumptions.md). What the prototype cannot do, and who it could fail.

## Use of AI tools
Where and how you used AI assistants, following the university's regulations.

## References
Harvard style: [`docs/report/references.md`](docs/report/references.md).
