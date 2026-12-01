# My notes: the code blanks in notebook 01

These blanks were filled by Claude Code (see `docs/ai-use-log.md`). One plain sentence each, so I can explain them.

| Step | What was typed | What it does |
|---|---|---|
| 4b | `test_share = 0.2` | Keeps back 20% of the **patients** (12 of 60) as a test set the model never sees, so the scores show how it does on new patients. |
| 5b | `DummyClassifier(strategy="most_frequent")` | Builds the baseline: a "model" that ignores the vitals and always answers the most common label (Normal), which my real model must beat. |
| 6b (blank 1) | `n_estimators=200` | Tells the random forest to grow 200 decision trees that each vote on the answer; more trees give steadier answers but take longer. |
| 6b (blank 2) | `make_pipeline(SimpleImputer(strategy="median"), learner)` | Puts the forest last in the pipeline, so every reading first has its gaps (sensor dropouts) filled with the median and then goes to the forest. |
| 8b | `joblib.dump(model, path)` | Saves the trained model to `models/first_model.joblib` so the Week 8 API can load it and classify readings without retraining. |

## Phase 1: the API (app/)

- The API is a FastAPI web service (`python -m app`). It receives each sensor reading, checks it, runs my saved random forest on it, and stores the result in an SQLite database in `data/private/` so every patient has a history of readings and alerts (R3, R6).
- When the model says Critical, the API saves an alert addressed to that patient's clinician, with the patient ID, a copy of the vitals and two timestamps: when it was measured and when it arrived (R4).
- Bad data is handled on purpose: impossible values are rejected, a repeated reading ID is ignored so a network retry cannot cause a second alert, a reading with fewer than 3 of 5 vitals is stored as "Incomplete" instead of guessing, and a late reading is still classified but flagged as late (R9).

## Phase 2: the simulator (simulator/)

- The simulator (`python -m simulator`) pretends to be a wearable for each of the 20 patients: every round it makes one reading per patient using the same formulas as the training data, and posts it to the API over HTTP (R2).
- It adds faults on purpose so R9 can be tested: a sensor dropping out, a device coming off the wrist, impossible glitch values, the same message sent twice, and readings that arrive 15 minutes late; one patient (P011) slowly gets worse so a trend shows on the charts.
- If the API is down it retries with exponential backoff (waits that double: 0.5 s, 1 s, 2 s...) and keeps failed readings in an outbox to send later, so readings are not lost; this is safe because each reading has a unique ID and the API ignores repeats.

## Phase 3: login, access control, thresholds and the dashboard (app/, dashboard/)

- The dashboard (`python -m dashboard`, then http://127.0.0.1:8080) is a separate small web server: after login it shows the clinician's own patients sorted by risk, one trend chart per vital sign with the alert limits drawn as dashed red lines, an alert inbox, and a table view of the readings (R8).
- Access control lives in the API, so it cannot be skipped: passwords are stored only as salted PBKDF2 hashes, each request needs a login token, a clinician gets "403 Forbidden" for any patient not assigned to them, a patient can only open their own record, 5 wrong passwords lock the account for 15 minutes, and every view is written to an audit log (R5).
- A clinician can change a patient's alert limits on the dashboard; from then on a reading past a limit raises a Critical alert even if the model said Normal, and a limit still fires when most other sensors dropped out, so a measured danger is never missed (R10, R9).

## Phase 4: the edge/cloud split (simulator/edge.py, docs/architecture.md)

- Before a reading leaves the patient's home, a quick "edge check" removes values that are physically impossible (like SpO2 150 %) and labels missing vitals, so a sensor glitch never reaches the model; the model, thresholds, alerts and the database stay in the cloud API (R11).
- The cloud API checks the same limits again and never trusts the edge blindly; `python -m simulator --no-edge` shows the API rejecting the glitches on its own, and a test checks the edge and cloud limits stay identical.
- If the API goes offline, the first reading retries with backoff and every later one waits in the outbox in order; a live test stopped the API for 8 seconds mid-run and all 240 readings still arrived; `docs/architecture.md` has the diagram, and `start-demo.ps1` opens all three services in their own windows.

## Phase 5: comparing a second model type (notebooks/02_second_model.ipynb)

- Notebook 02 trains a second model type, gradient boosting (trees built one after another, each correcting the previous one), and tests it against the random forest and the baseline on exactly the same 12 unseen patients as notebook 01.
- It reports accuracy, precision, recall, F1 and a confusion matrix for each model, plus the count of missed Critical readings and false Critical alarms, and saves the table to `docs/results/model_comparison.md` and the matrices to `docs/results/confusion_matrices.png`.
- Because one split of 12 patients can be lucky, it also runs 5-fold cross-validation by patient (each patient is tested once) to show how much the scores move, and measures how long each model takes per reading and how big its file is, which matters for an edge-or-cloud decision; the conclusions are mine to write in the notebook's "Your answer" box.

## Phase 6: extra feature, every alert explains itself (app/explain.py)

- When the model says Warning or Critical, the API runs a "what-if" test: it puts each vital back, one at a time, to this patient's usual value (the median of their own recent Normal readings) and asks the model again.
- If the model's score for its answer drops by at least 0.10, that vital is listed as a reason, biggest drop first, e.g. "SpO2 89.3 % (usual 96.8): score 0.96 → 0.61 if usual"; the clinician's own limits are listed first because they are rules the clinician chose.
- This helps a clinician trust or challenge an alert quickly; its limits are that it tests one vital at a time (so two vitals that only matter together may both look small, shown as "a combination") and it explains what the model did, not what is clinically true. During testing it showed the model barely reacts to high glucose, which the threshold rule still catches.

## Phase 7: test evidence and data protection (docs/test-evidence.md, docs/data-protection.md)

- `docs/test-evidence.md` lists 50 test cases covering R1 to R11 and the extra feature: what each tests, what should happen, whether it is an automatic test (pytest, 59 passing) or a manual run on the real services, and the result.
- It also records three bugs that testing found and how they were fixed, and lists 15 screenshots to take for the report.
- `docs/data-protection.md` records the UK GDPR choices built into the code (synthetic pseudonyms only, minimal data, hashed passwords, access control, audit log, git-ignored database and secrets) and the gaps that would have to be fixed before real use (no HTTPS, no encryption at rest, no retention rule).
