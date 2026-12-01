# Test evidence (Output 4)

**How to re-run the automatic tests:** `.venv\Scripts\activate` then `pytest -v` in the project folder.
**Last run:** 01 Dec 2026, **60 passed, 0 failed** (Python 3.14, Windows 11).
Each test uses its own throw-away database, so the tests never touch the demo data.

## A. Test cases by requirement

"Auto" = an automatic test in `tests/` (file :: test name). "Manual" = a system test run by hand on the real
services, with the result recorded on the date above.

| ID | Req | What is tested | Expected | How | Result |
|---|---|---|---|---|---|
| T01 | R1 | Risk rule: conditions and admissions give Low / Medium / High | hypertension → Low; 2 conditions → Medium; diabetes + 2 admissions → High | Auto: `test_privacy_and_risk.py::test_risk_rule_low_medium_high` | PASS |
| T02 | R1 | Every patient the API returns has a risk level | each is Low, Medium or High | Auto: `test_api.py::test_patients_have_risk_levels` | PASS · Screenshot: [`06-dashboard-clinician.png`](results/screenshots/06-dashboard-clinician.png) |
| T03 | R2 | Simulator streams all registered patients to the API over HTTP | 20 patients × 3 rounds = 60 readings handled | Auto: `test_simulator.py::test_full_run_against_the_api` | PASS · Screenshot: [`18-simulator-summary-and-edge-check.png`](results/screenshots/18-simulator-summary-and-edge-check.png) |
| T04 | R2 | Full system run, 30 rounds, faults on | about 600 readings, nothing lost | Manual: `python -m simulator --rounds 30 --interval 4` | PASS: "Sent 600 readings: Normal 501, Warning 49, Critical 43, Incomplete 7"; outbox 0 · Screenshot: [`18-simulator-summary-and-edge-check.png`](results/screenshots/18-simulator-summary-and-edge-check.png) |
| T05 | R2 | Glucose only for patients with diabetes | non-diabetic sensor sends no glucose | Auto: `test_simulator.py::test_glucose_only_for_diabetic_patients` | PASS |
| T06 | R3 | Saved model loads and answers with a known label, also with a missing value | one of Normal / Warning / Critical | Auto: `test_model.py` (2 tests) | PASS |
| T07 | R3 | A calm reading is classified Normal, no alert | status Normal, no alert | Auto: `test_api.py::test_calm_reading_is_normal_and_no_alert` | PASS |
| T08 | R3 | Model scores on 12 unseen patients | beats the baseline on recall for Critical | Notebook 01 Step 7 | PASS: 0.000 → 0.814 (target 0.90 not reached: see notebook) · Screenshot: [`02-notebook01-model-vs-baseline.png`](results/screenshots/02-notebook01-model-vs-baseline.png) |
| T09 | R3 | Second model type compared on the same patients, plus 5-fold CV by patient | table and confusion matrices saved | Notebook 02 → `docs/results/model_comparison.md` | Done (numbers in the file) · Screenshot: [`03-notebook02-model-comparison.png`](results/screenshots/03-notebook02-model-comparison.png), [`04-notebook02-cross-validation-and-cost.png`](results/screenshots/04-notebook02-cross-validation-and-cost.png), [`05-confusion-matrices.png`](results/screenshots/05-confusion-matrices.png) |
| T10 | R4 | Critical reading → alert to the assigned clinician with patient ID, vitals, timestamps | clin_a gets it; clin_b does not | Auto: `test_api.py::test_critical_reading_alerts_the_assigned_clinician` | PASS · Screenshot: [`09-alert-with-explanation.png`](results/screenshots/09-alert-with-explanation.png) |
| T11 | R4 | New alert appears on the dashboard without reloading | red banner and inbox count go up within 5 s | Manual: dashboard open while simulator runs | PASS · Screenshot: [`13-live-critical-alert-banner-and-inbox.png`](results/screenshots/13-live-critical-alert-banner-and-inbox.png) |
| T12 | R5 | Passwords are hashed with a salt, never stored in plain text | hash ≠ password; same password → different hashes | Auto: `test_passwords_are_hashed_not_stored`, `test_passwords_never_stored_in_plain_text` | PASS |
| T13 | R5 | No token or a made-up token gets no data | HTTP 401 | Auto: `test_access_and_dashboard.py::test_no_token_no_data` | PASS |
| T14 | R5 | Clinician A opens a patient of clinician B (details, readings, alerts, thresholds) | HTTP 403 for all four | Auto: `test_clinician_cannot_open_another_clinicians_patient` (4 cases) | PASS · Screenshot: [`14-blocked-access-other-clinicians-patient.png`](results/screenshots/14-blocked-access-other-clinicians-patient.png) |
| T15 | R5 | Clinician list shows only own patients | exactly the 7 patients of clin_a | Auto: `test_clinician_sees_only_own_patients` | PASS · Screenshot: [`06-dashboard-clinician.png`](results/screenshots/06-dashboard-clinician.png) |
| T16 | R5 | Patient sees only their own record; no alert inbox | own record 200, other patient 403, `/alerts` 403 | Auto: `test_patient_sees_only_themself` | PASS · Screenshot: [`15-patient-only-view.png`](results/screenshots/15-patient-only-view.png) |
| T17 | R5 | 5 wrong passwords lock the account | 6th attempt HTTP 429 | Auto: `test_wrong_password_refused_and_lockout` | PASS · Screenshot: [`16-login-lockout-after-5-wrong-passwords.png`](results/screenshots/16-login-lockout-after-5-wrong-passwords.png) |
| T18 | R5 | Logout ends the session | token refused afterwards | Auto: `test_logout_ends_the_session` | PASS |
| T19 | R5 | Clinician cannot acknowledge another clinician's alert | 403, then 200 for the right clinician | Auto: `test_cannot_acknowledge_someone_elses_alert` | PASS |
| T20 | R5 | Views and refused views are audited | "VIEW readings" and "DENIED view" in audit log | Auto: `test_data_views_are_audited` | PASS · Screenshot: [`14-blocked-access-other-clinicians-patient.png`](results/screenshots/14-blocked-access-other-clinicians-patient.png) |
| T21 | R5 | Dashboard keeps the token out of page scripts; security headers present | HttpOnly cookie; token not in JSON; CSP and X-Frame-Options DENY | Auto: `test_dashboard_login_sets_httponly_cookie_and_forwards`, `test_dashboard_page_and_security_headers` | PASS |
| T22 | R6 | History is stored per patient | 3 readings for P001, none mixed in from P004 | Auto: `test_api.py::test_history_is_kept_per_patient` | PASS · Screenshot: [`08-readings-history-table.png`](results/screenshots/08-readings-history-table.png) |
| T23 | R6 | Alerts are kept per patient and survive acknowledgement | acknowledged alerts still listed for the patient | Manual: acknowledge an alert, open the patient | PASS |
| T24 | R7 | Seeded people are synthetic pseudonyms | names "Patient NNN", clinicians "(synthetic)" | Auto: `test_seeded_people_are_synthetic_pseudonyms` | PASS |
| T25 | R7 | `.env`, `secrets/` and the database are git-ignored and not tracked | `git check-ignore` succeeds; not in `git ls-files` | Auto: `test_secrets_and_patient_database_are_git_ignored`, `test_no_secrets_tracked_by_git` | PASS |
| T26 | R8 | Dashboard shows one trend chart per vital with alert limits, status shapes, gaps for dropouts, hover tooltip and a table view | as described | Manual: log in as clin_b, open P011 | PASS (screenshot S4, S5) · Screenshot: [`06-dashboard-clinician.png`](results/screenshots/06-dashboard-clinician.png), [`07-patient-trends-with-tooltip.png`](results/screenshots/07-patient-trends-with-tooltip.png), [`08-readings-history-table.png`](results/screenshots/08-readings-history-table.png) |
| T27 | R9 | Impossible value (SpO₂ 150, heart rate 0) sent straight to the API | HTTP 422, not stored, no alert | Auto: `test_api.py::test_impossible_value_is_rejected` | PASS · Screenshot: [`20-impossible-value-rejected.png`](results/screenshots/20-impossible-value-rejected.png) |
| T28 | R9 | One vital missing (sensor dropout) | still classified; Critical still alerts | Auto: `test_one_missing_vital_still_classified` | PASS |
| T29 | R9 | Most vitals missing, the one present is inside limits | "Incomplete", no alert (no false alert) | Auto: `test_mostly_missing_reading_is_incomplete_not_alerted` | PASS |
| T30 | R9 | Most vitals missing, but the one present is past a limit | Critical alert (no missed alert) | Auto: `test_incomplete_reading_past_a_limit_still_alerts` | PASS |
| T31 | R9 | Same reading ID sent twice | second ignored; exactly one alert | Auto: `test_duplicate_reading_is_ignored`; full run: 23 duplicates sent, 23 ignored | PASS · Screenshot: [`19-duplicate-reading-ignored.png`](results/screenshots/19-duplicate-reading-ignored.png) |
| T32 | R9 | Reading arrives late (measured 30 min before) | stored, alert still raised, flagged "late" | Auto: `test_late_reading_still_alerts_and_is_flagged` | PASS |
| T33 | R9 | Reading dated in the future | HTTP 422 | Auto: `test_future_reading_rejected` | PASS |
| T34 | R9 | API down: retry with growing waits | 3 failures then success; waits increase | Auto: `test_simulator.py::test_retries_with_growing_waits` | PASS |
| T35 | R9 | API stays down: readings kept in order and sent later | outbox holds all; all sent when back | Auto: `test_store_and_forward_when_api_stays_down`, `test_while_offline_new_readings_queue_in_order_without_waiting` | PASS |
| T36 | R9 | API stopped for 8 s in the middle of a real run | no reading lost | Manual: stop `python -m app` during `python -m simulator --rounds 12 --interval 1`, restart | PASS: "Sent 240 readings" (20 × 12), outbox 0 · Screenshot: [`22-network-outage-nothing-lost.png`](results/screenshots/22-network-outage-nothing-lost.png) |
| T37 | R9 | A rejected reading (4xx) is not retried | one attempt only | Auto: `test_bad_request_is_not_retried` | PASS |
| T38 | R10 | Clinician raises the SpO₂ limit for P001 | a reading of 93 % that was Normal now raises a Critical alert with the limit as reason | Auto: `test_clinician_sets_threshold_and_it_raises_an_alert` | PASS · Screenshot: [`11-threshold-after.png`](results/screenshots/11-threshold-after.png), [`13-live-critical-alert-banner-and-inbox.png`](results/screenshots/13-live-critical-alert-banner-and-inbox.png) |
| T39 | R10 | Nonsense limits rejected (low above high, impossible value, unknown vital, glucose for non-diabetic) | HTTP 422 | Auto: `test_bad_thresholds_rejected` (4 cases) | PASS |
| T40 | R10 | Only the assigned clinician can change limits | other clinician 403; patient 403 | Auto: `test_only_the_assigned_clinician_changes_thresholds` | PASS |
| T41 | R10 | Change a limit on the dashboard | "✓ Saved"; dashed line moves on the chart; "changed by clin_b" shown | Manual | PASS · Screenshot: [`10-threshold-before.png`](results/screenshots/10-threshold-before.png), [`11-threshold-after.png`](results/screenshots/11-threshold-after.png), [`12-threshold-after-spo2-chart.png`](results/screenshots/12-threshold-after-spo2-chart.png) |
| T51 | R10 | Saving the form with only one limit changed rewrites and audits only that limit | other limits stay "default"; one audit entry | Auto: `test_unchanged_threshold_is_not_rewritten_or_audited` | PASS · Screenshot: [`11-threshold-after.png`](results/screenshots/11-threshold-after.png) |
| T42 | R11 | Edge check removes impossible values and flags missing ones | value set to empty, flag recorded | Auto: `test_edge.py` (3 unit tests) | PASS |
| T43 | R11 | With the edge on, the cloud rejects nothing | rejected = 0; every glitch removed at the edge | Auto: `test_with_edge_on_nothing_is_rejected_by_the_cloud`; full run: "removed 15 impossible values", rejected 0 | PASS · Screenshot: [`18-simulator-summary-and-edge-check.png`](results/screenshots/18-simulator-summary-and-edge-check.png) |
| T44 | R11 | With the edge off, the cloud still rejects every glitch (defence in depth) | rejected = glitches injected | Auto: `test_with_edge_off_the_cloud_still_rejects_glitches`; manual `--no-edge`: rejected 1 of 1 | PASS · Screenshot: [`21-edge-off-cloud-still-rejects.png`](results/screenshots/21-edge-off-cloud-still-rejects.png) |
| T45 | R11 | Edge and cloud agree on what is possible | identical limit tables | Auto: `test_edge_and_cloud_agree_on_possible_values` | PASS |
| T46 | R11 | Each service starts with one command and they talk only over HTTP | API on 8000, dashboard on 8080, simulator streams | Manual: three commands (README) | PASS · Screenshot: [`17-api-docs.png`](results/screenshots/17-api-docs.png), [`23-architecture-diagram.png`](results/screenshots/23-architecture-diagram.png) |
| T47 | R11 | Dashboard only forwards allowed paths; without login gets nothing | `/api/devices` 404; `/api/patients` 401 | Auto: `test_dashboard_without_login_gets_nothing` | PASS |
| T48 | Extra | Each alert explains which vitals caused it | SpO₂/heart rate named; score drops when set to usual | Auto: `test_explain.py::test_critical_alert_names_the_vitals_that_caused_it` | PASS · Screenshot: [`09-alert-with-explanation.png`](results/screenshots/09-alert-with-explanation.png), [`19-duplicate-reading-ignored.png`](results/screenshots/19-duplicate-reading-ignored.png) |
| T49 | Extra | A calm vital is not blamed; a Normal reading has no explanation | temperature not blamed; reasons empty | Auto: `test_a_calm_vital_is_not_blamed`, `test_normal_reading_has_no_explanation` | PASS |
| T50 | Extra | "Usual" means this patient's own baseline | heart rate usual = 58 after six Normal readings at 58 | Auto: `test_usual_values_come_from_the_patients_own_normal_readings` | PASS |

## B. Bugs found by testing (and fixed)

| Found by | Problem | Fix | Test that now guards it |
|---|---|---|---|
| Manual full run (T04) | API returned HTTP 500 for some readings: SQLite connection used on a different worker thread | connection opened per request with the thread check off (`app/db.py`) | T04 run shows 0 server errors |
| Screenshot of dashboard | Login form stayed visible after login; charts squashed to the right by back-dated "late" readings; first page load gave HTTP 503 | `[hidden]` CSS rule; late readings delayed 90 s and only after 90 s of streaming; empty token answered with 401 | T26, T47 |
| Taking the screenshots (T41) | Saving thresholds re-saved all five limits, so every row said "changed by" and the audit log had five entries for one change; charts also drew a straight line across pauses in the stream | dashboard sends only changed limits; API skips and does not audit unchanged ones; chart line breaks after a pause | T51; screenshots 11, 12 |
| Manual outage test (T36) | While the API was down, every reading waited through its own retries, stalling the gateway | readings queue behind the first failed one, in order | T35 |

## C. Screenshots (taken 01 Dec 2026)

All in [`docs/results/screenshots/`](results/screenshots/), 1600 px wide, from the running system with synthetic data.
No password, session token or device key appears in any of them (passwords were typed into password fields only;
the device key is shown as `<hidden>`). Terminal images are the real output of the command shown, rendered as an image.

| File | Shows | Requirement |
|---|---|---|
| [`01-pytest-results.png`](results/screenshots/01-pytest-results.png) | `pytest -v`: 60 passed | Output 4 |
| [`02-notebook01-model-vs-baseline.png`](results/screenshots/02-notebook01-model-vs-baseline.png) | Notebook 01 Step 7: metrics, per-label report, confusion matrix | R3 |
| [`03-notebook02-model-comparison.png`](results/screenshots/03-notebook02-model-comparison.png) | Baseline vs random forest vs gradient boosting on the same unseen patients | R3, Output 1 |
| [`04-notebook02-cross-validation-and-cost.png`](results/screenshots/04-notebook02-cross-validation-and-cost.png) | 5-fold cross-validation by patient; time and size per model | R3, Output 1 |
| [`05-confusion-matrices.png`](results/screenshots/05-confusion-matrices.png) | Three confusion matrices side by side | R3 |
| [`06-dashboard-clinician.png`](results/screenshots/06-dashboard-clinician.png) | clin_b's dashboard: own 7 patients by risk, P011 tiles, trend charts, alert inbox | R1, R5, R8 |
| [`07-patient-trends-with-tooltip.png`](results/screenshots/07-patient-trends-with-tooltip.png) | Hover tooltip on a trend chart; gaps where readings stopped | R8, R9 |
| [`08-readings-history-table.png`](results/screenshots/08-readings-history-table.png) | Table view of the reading history with status and edge flags | R6, R8 |
| [`09-alert-with-explanation.png`](results/screenshots/09-alert-with-explanation.png) | Critical alerts with limits crossed and "score → if usual" reasons | R4, extra feature |
| [`10-threshold-before.png`](results/screenshots/10-threshold-before.png) | P014's limits before the change (all default) | R10 |
| [`11-threshold-after.png`](results/screenshots/11-threshold-after.png) | SpO₂ lower limit set to 93: "✓ Saved", "changed by clin_b" | R10 |
| [`12-threshold-after-spo2-chart.png`](results/screenshots/12-threshold-after-spo2-chart.png) | Dashed SpO₂ limit line moved to 93 | R10, R8 |
| [`13-live-critical-alert-banner-and-inbox.png`](results/screenshots/13-live-critical-alert-banner-and-inbox.png) | New Critical alert banner appearing while the simulator streams | R4 |
| [`14-blocked-access-other-clinicians-patient.png`](results/screenshots/14-blocked-access-other-clinicians-patient.png) | clin_b gets 403 for clin_a's patient; refusals in the audit log | R5 |
| [`15-patient-only-view.png`](results/screenshots/15-patient-only-view.png) | Patient p011 sees only their own record, no inbox, read-only limits | R5 |
| [`16-login-lockout-after-5-wrong-passwords.png`](results/screenshots/16-login-lockout-after-5-wrong-passwords.png) | "too many failed attempts" after 5 wrong passwords | R5 |
| [`17-api-docs.png`](results/screenshots/17-api-docs.png) | The API's endpoints (http://127.0.0.1:8000/docs) | R11 |
| [`18-simulator-summary-and-edge-check.png`](results/screenshots/18-simulator-summary-and-edge-check.png) | Simulator run: alerts raised, duplicates ignored, edge check removed glitches, rejected 0 | R2, R9, R11 |
| [`19-duplicate-reading-ignored.png`](results/screenshots/19-duplicate-reading-ignored.png) | Same reading sent twice: alert on the first, `duplicate: true` and no alert on the second | R9 |
| [`20-impossible-value-rejected.png`](results/screenshots/20-impossible-value-rejected.png) | SpO₂ 150 sent straight to the API: HTTP 422, not stored | R9 |
| [`21-edge-off-cloud-still-rejects.png`](results/screenshots/21-edge-off-cloud-still-rejects.png) | `--no-edge`: the API rejects the glitch itself | R11 |
| [`22-network-outage-nothing-lost.png`](results/screenshots/22-network-outage-nothing-lost.png) | API stopped for 8 s mid-run: retries, then all 240 readings arrive | R9 |
| [`23-architecture-diagram.png`](results/screenshots/23-architecture-diagram.png) | Three services and the edge/cloud split | R11 |
