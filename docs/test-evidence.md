# Test evidence (Output 4)

**How to re-run the automatic tests:** `.venv\Scripts\activate` then `pytest -v` in the project folder.
**Last run:** 01 Dec 2026, **59 passed, 0 failed** (Python 3.14, Windows 11).
Each test uses its own throw-away database, so the tests never touch the demo data.

## A. Test cases by requirement

"Auto" = an automatic test in `tests/` (file :: test name). "Manual" = a system test run by hand on the real
services, with the result recorded on the date above.

| ID | Req | What is tested | Expected | How | Result |
|---|---|---|---|---|---|
| T01 | R1 | Risk rule: conditions and admissions give Low / Medium / High | hypertension → Low; 2 conditions → Medium; diabetes + 2 admissions → High | Auto: `test_privacy_and_risk.py::test_risk_rule_low_medium_high` | PASS |
| T02 | R1 | Every patient the API returns has a risk level | each is Low, Medium or High | Auto: `test_api.py::test_patients_have_risk_levels` | PASS |
| T03 | R2 | Simulator streams all registered patients to the API over HTTP | 20 patients × 3 rounds = 60 readings handled | Auto: `test_simulator.py::test_full_run_against_the_api` | PASS |
| T04 | R2 | Full system run, 30 rounds, faults on | about 600 readings, nothing lost | Manual: `python -m simulator --rounds 30 --interval 4` | PASS: "Sent 600 readings: Normal 501, Warning 49, Critical 43, Incomplete 7"; outbox 0 |
| T05 | R2 | Glucose only for patients with diabetes | non-diabetic sensor sends no glucose | Auto: `test_simulator.py::test_glucose_only_for_diabetic_patients` | PASS |
| T06 | R3 | Saved model loads and answers with a known label, also with a missing value | one of Normal / Warning / Critical | Auto: `test_model.py` (2 tests) | PASS |
| T07 | R3 | A calm reading is classified Normal, no alert | status Normal, no alert | Auto: `test_api.py::test_calm_reading_is_normal_and_no_alert` | PASS |
| T08 | R3 | Model scores on 12 unseen patients | beats the baseline on recall for Critical | Notebook 01 Step 7 | PASS: 0.000 → 0.814 (target 0.90 not reached: see notebook) |
| T09 | R3 | Second model type compared on the same patients, plus 5-fold CV by patient | table and confusion matrices saved | Notebook 02 → `docs/results/model_comparison.md` | Done (numbers in the file) |
| T10 | R4 | Critical reading → alert to the assigned clinician with patient ID, vitals, timestamps | clin_a gets it; clin_b does not | Auto: `test_api.py::test_critical_reading_alerts_the_assigned_clinician` | PASS |
| T11 | R4 | New alert appears on the dashboard without reloading | red banner and inbox count go up within 5 s | Manual: dashboard open while simulator runs | PASS |
| T12 | R5 | Passwords are hashed with a salt, never stored in plain text | hash ≠ password; same password → different hashes | Auto: `test_passwords_are_hashed_not_stored`, `test_passwords_never_stored_in_plain_text` | PASS |
| T13 | R5 | No token or a made-up token gets no data | HTTP 401 | Auto: `test_access_and_dashboard.py::test_no_token_no_data` | PASS |
| T14 | R5 | Clinician A opens a patient of clinician B (details, readings, alerts, thresholds) | HTTP 403 for all four | Auto: `test_clinician_cannot_open_another_clinicians_patient` (4 cases) | PASS |
| T15 | R5 | Clinician list shows only own patients | exactly the 7 patients of clin_a | Auto: `test_clinician_sees_only_own_patients` | PASS |
| T16 | R5 | Patient sees only their own record; no alert inbox | own record 200, other patient 403, `/alerts` 403 | Auto: `test_patient_sees_only_themself` | PASS |
| T17 | R5 | 5 wrong passwords lock the account | 6th attempt HTTP 429 | Auto: `test_wrong_password_refused_and_lockout` | PASS |
| T18 | R5 | Logout ends the session | token refused afterwards | Auto: `test_logout_ends_the_session` | PASS |
| T19 | R5 | Clinician cannot acknowledge another clinician's alert | 403, then 200 for the right clinician | Auto: `test_cannot_acknowledge_someone_elses_alert` | PASS |
| T20 | R5 | Views and refused views are audited | "VIEW readings" and "DENIED view" in audit log | Auto: `test_data_views_are_audited` | PASS |
| T21 | R5 | Dashboard keeps the token out of page scripts; security headers present | HttpOnly cookie; token not in JSON; CSP and X-Frame-Options DENY | Auto: `test_dashboard_login_sets_httponly_cookie_and_forwards`, `test_dashboard_page_and_security_headers` | PASS |
| T22 | R6 | History is stored per patient | 3 readings for P001, none mixed in from P004 | Auto: `test_api.py::test_history_is_kept_per_patient` | PASS |
| T23 | R6 | Alerts are kept per patient and survive acknowledgement | acknowledged alerts still listed for the patient | Manual: acknowledge an alert, open the patient | PASS |
| T24 | R7 | Seeded people are synthetic pseudonyms | names "Patient NNN", clinicians "(synthetic)" | Auto: `test_seeded_people_are_synthetic_pseudonyms` | PASS |
| T25 | R7 | `.env`, `secrets/` and the database are git-ignored and not tracked | `git check-ignore` succeeds; not in `git ls-files` | Auto: `test_secrets_and_patient_database_are_git_ignored`, `test_no_secrets_tracked_by_git` | PASS |
| T26 | R8 | Dashboard shows one trend chart per vital with alert limits, status shapes, gaps for dropouts, hover tooltip and a table view | as described | Manual: log in as clin_b, open P011 | PASS (screenshot S4, S5) |
| T27 | R9 | Impossible value (SpO₂ 150, heart rate 0) sent straight to the API | HTTP 422, not stored, no alert | Auto: `test_api.py::test_impossible_value_is_rejected` | PASS |
| T28 | R9 | One vital missing (sensor dropout) | still classified; Critical still alerts | Auto: `test_one_missing_vital_still_classified` | PASS |
| T29 | R9 | Most vitals missing, the one present is inside limits | "Incomplete", no alert (no false alert) | Auto: `test_mostly_missing_reading_is_incomplete_not_alerted` | PASS |
| T30 | R9 | Most vitals missing, but the one present is past a limit | Critical alert (no missed alert) | Auto: `test_incomplete_reading_past_a_limit_still_alerts` | PASS |
| T31 | R9 | Same reading ID sent twice | second ignored; exactly one alert | Auto: `test_duplicate_reading_is_ignored`; full run: 23 duplicates sent, 23 ignored | PASS |
| T32 | R9 | Reading arrives late (measured 30 min before) | stored, alert still raised, flagged "late" | Auto: `test_late_reading_still_alerts_and_is_flagged` | PASS |
| T33 | R9 | Reading dated in the future | HTTP 422 | Auto: `test_future_reading_rejected` | PASS |
| T34 | R9 | API down: retry with growing waits | 3 failures then success; waits increase | Auto: `test_simulator.py::test_retries_with_growing_waits` | PASS |
| T35 | R9 | API stays down: readings kept in order and sent later | outbox holds all; all sent when back | Auto: `test_store_and_forward_when_api_stays_down`, `test_while_offline_new_readings_queue_in_order_without_waiting` | PASS |
| T36 | R9 | API stopped for 8 s in the middle of a real run | no reading lost | Manual: stop `python -m app` during `python -m simulator --rounds 12 --interval 1`, restart | PASS: "Sent 240 readings" (20 × 12), outbox 0 |
| T37 | R9 | A rejected reading (4xx) is not retried | one attempt only | Auto: `test_bad_request_is_not_retried` | PASS |
| T38 | R10 | Clinician raises the SpO₂ limit for P001 | a reading of 93 % that was Normal now raises a Critical alert with the limit as reason | Auto: `test_clinician_sets_threshold_and_it_raises_an_alert` | PASS |
| T39 | R10 | Nonsense limits rejected (low above high, impossible value, unknown vital, glucose for non-diabetic) | HTTP 422 | Auto: `test_bad_thresholds_rejected` (4 cases) | PASS |
| T40 | R10 | Only the assigned clinician can change limits | other clinician 403; patient 403 | Auto: `test_only_the_assigned_clinician_changes_thresholds` | PASS |
| T41 | R10 | Change a limit on the dashboard | "✓ Saved"; dashed line moves on the chart; "changed by clin_b" shown | Manual | PASS |
| T42 | R11 | Edge check removes impossible values and flags missing ones | value set to empty, flag recorded | Auto: `test_edge.py` (3 unit tests) | PASS |
| T43 | R11 | With the edge on, the cloud rejects nothing | rejected = 0; every glitch removed at the edge | Auto: `test_with_edge_on_nothing_is_rejected_by_the_cloud`; full run: "removed 15 impossible values", rejected 0 | PASS |
| T44 | R11 | With the edge off, the cloud still rejects every glitch (defence in depth) | rejected = glitches injected | Auto: `test_with_edge_off_the_cloud_still_rejects_glitches`; manual `--no-edge`: rejected 1 of 1 | PASS |
| T45 | R11 | Edge and cloud agree on what is possible | identical limit tables | Auto: `test_edge_and_cloud_agree_on_possible_values` | PASS |
| T46 | R11 | Each service starts with one command and they talk only over HTTP | API on 8000, dashboard on 8080, simulator streams | Manual: three commands (README) | PASS |
| T47 | R11 | Dashboard only forwards allowed paths; without login gets nothing | `/api/devices` 404; `/api/patients` 401 | Auto: `test_dashboard_without_login_gets_nothing` | PASS |
| T48 | Extra | Each alert explains which vitals caused it | SpO₂/heart rate named; score drops when set to usual | Auto: `test_explain.py::test_critical_alert_names_the_vitals_that_caused_it` | PASS |
| T49 | Extra | A calm vital is not blamed; a Normal reading has no explanation | temperature not blamed; reasons empty | Auto: `test_a_calm_vital_is_not_blamed`, `test_normal_reading_has_no_explanation` | PASS |
| T50 | Extra | "Usual" means this patient's own baseline | heart rate usual = 58 after six Normal readings at 58 | Auto: `test_usual_values_come_from_the_patients_own_normal_readings` | PASS |

## B. Bugs found by testing (and fixed)

| Found by | Problem | Fix | Test that now guards it |
|---|---|---|---|
| Manual full run (T04) | API returned HTTP 500 for some readings: SQLite connection used on a different worker thread | connection opened per request with the thread check off (`app/db.py`) | T04 run shows 0 server errors |
| Screenshot of dashboard | Login form stayed visible after login; charts squashed to the right by back-dated "late" readings; first page load gave HTTP 503 | `[hidden]` CSS rule; late readings delayed 90 s and only after 90 s of streaming; empty token answered with 401 | T26, T47 |
| Manual outage test (T36) | While the API was down, every reading waited through its own retries, stalling the gateway | readings queue behind the first failed one, in order | T35 |

## C. Screenshots to take for the report

Start everything (README: "How to run"), let the simulator run for at least 2 minutes, then:

| # | Screenshot | How | Shows |
|---|---|---|---|
| S1 | `pytest -v` ending in "59 passed" | terminal | automated testing (Output 4) |
| S2 | Notebook 01 Step 7 table and confusion matrix | open `notebooks/01_first_model.ipynb` | R3, baseline vs model |
| S3 | Notebook 02 comparison table and the three confusion matrices | `notebooks/02_second_model.ipynb`, `docs/results/confusion_matrices.png` | Output 1, model comparison |
| S4 | Dashboard as clin_b with P011 open: tiles, six trend charts with dashed limits | browser, http://127.0.0.1:8080 | R8, R1 (risk chips) |
| S5 | Hover tooltip on a chart point, and "Show the readings as a table" opened | same page | R8 |
| S6 | Alert inbox with the red "New Critical alert" banner | wait for a new alert | R4 |
| S7 | One alert with its reasons ("Limit: ..." and "score 0.96 → 0.61 if usual") | patient's "Alerts for this patient" | extra feature |
| S8 | Thresholds: change SpO₂ "Alert below" for one patient, "✓ Saved" and the moved dashed line | threshold form | R10 |
| S9 | Logged in as a patient (e.g. p005): only "My record", no inbox, thresholds greyed out | log out, log in as p005 | R5 |
| S10 | Access refused: http://127.0.0.1:8000/docs → `GET /patients/P002` with clin_a's token → 403 | API docs page ("Authorize") | R5 |
| S11 | Simulator summary: "Sent ... readings", duplicates ignored, "Edge check: removed ..." | simulator window at the end | R2, R9, R11 |
| S12 | Outage: simulator log while the API is stopped, then "still waiting in outbox: 0" | stop and restart the API window during a run | R9 |
| S13 | `--no-edge` run showing "REJECTED ... is not a possible spo2" | `python -m simulator --rounds 5 --interval 0 --no-edge` | R11 defence in depth |
| S14 | The architecture diagram | `docs/architecture.md` in VS Code preview or on GitHub | R11 |
| S15 | Wrong password 6 times → "too many failed attempts" | dashboard login | R5 |
