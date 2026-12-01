# AI-use log

A record of where an AI assistant (Claude Code, Anthropic) helped on this project, for the AI-use statement in the README.
Two assistants were used: Claude Code (in VS Code, can edit files) and Claude (chat, guidance only).
I write all "Your answer" boxes, report text and reflections myself.

| Date | What the AI helped with | Files changed (by me or the AI) |
|---|---|---|
| 01 Dec 2026 | Read START_HERE.md, docs/ and notebook 01 and summarised where I am. Checked whether Step 4b was saved. Pointed me to the worked examples for Steps 4b and 5b (in the end Claude Code filled them: see below). Created this log. | `docs/ai-use-log.md` (created by AI) |
| 01 Dec 2026 | Claude (chat) gave step-by-step guidance on Steps 4b and 5b and explained recall for Critical. | none |
| 01 Dec 2026 | Claude Code filled the code blanks in notebook 01 (4b, 5b, 6b, 8b), ran the whole notebook, wrote `docs/my-notes.md` explaining each blank, deleted an empty file saved by mistake, added `secrets/` to `.gitignore`, committed and pushed. "Your answer" boxes left for me. | `notebooks/01_first_model.ipynb`, `docs/results/first_model.md`, `models/first_model.joblib`, `models/first_model.json`, `docs/my-notes.md`, `.gitignore` |
| 01 Dec 2026 | Phase 1 (Claude Code wrote it): API service with SQLite history, login sessions with hashed passwords, validation of readings, duplicate/late/incomplete handling, Critical alerts, seed script for 3 synthetic clinicians and 20 synthetic patients, 13 API tests. | `app/*.py`, `tests/conftest.py`, `tests/test_api.py`, `requirements.txt`, `pytest.ini`, `docs/my-notes.md` |
| 01 Dec 2026 | Phase 2 (Claude Code wrote it): simulated sensor feed with fault injection, retry with exponential backoff, store-and-forward outbox, 6 simulator tests. Found and fixed a threading bug in the API database connection during an end-to-end run. | `simulator/*.py`, `tests/test_simulator.py`, `app/db.py`, `pytest.ini`, `docs/my-notes.md` |
| 01 Dec 2026 | Phase 3 (Claude Code wrote it): per-patient threshold endpoints and checks, account lockout and audit log in the API; dashboard service (login, patient list, SVG trend charts, alert inbox, threshold form, patient-only view); 22 access-control and dashboard tests. Took screenshots with a headless browser to check the layout and fixed three display bugs it found. | `app/main.py`, `app/rules.py`, `app/config.py`, `dashboard/*`, `simulator/__main__.py`, `tests/test_access_and_dashboard.py`, `tests/test_api.py`, `docs/my-notes.md` |
| 01 Dec 2026 | Phase 4 (Claude Code wrote it): edge check in the simulator, `--no-edge` switch, outbox ordering fix found during an outage test, `docs/architecture.md` with a Mermaid diagram and design reasons, `start-demo.ps1`, 7 tests. | `simulator/edge.py`, `simulator/__main__.py`, `simulator/sender.py`, `tests/test_edge.py`, `tests/test_simulator.py`, `docs/architecture.md`, `start-demo.ps1`, `docs/my-notes.md` |
