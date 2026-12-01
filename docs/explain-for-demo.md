# Explaining the four key parts in the demo

Four things a tutor is likely to ask about. Each has a short explanation, the file to point at, one likely
question, and a short answer. Practise saying them aloud with the code open.

---

## 1. How the API decides a reading's status
File: `app/main.py`, function `classify`

1. If fewer than 3 of the 5 main vital signs arrived, the model is skipped and the reading is **Incomplete**.
2. Otherwise the random forest classifies it as **Normal, Warning or Critical**.
3. Then the clinician's limits for this patient are checked: any measured vital past a limit makes it **Critical**.
4. The more serious answer wins, and the reasons are saved with the reading.
5. If the final status is Critical, an alert is stored for that patient's clinician.

**Likely question:** *Why skip the model when most vitals are missing?*
**Answer:** The model would have to guess the missing values, which could raise a false alarm or hide a real one. So it says "Incomplete" honestly instead. But if a vital that *did* arrive crosses a limit, it still alerts, so a measured danger is never missed.

---

## 2. Why a duplicate reading cannot cause a second alert
File: `app/main.py`, function `receive_reading`; `app/db.py` (`reading_id TEXT PRIMARY KEY`)

1. Every reading gets a unique ID on the device (`uuid4`), before it is sent.
2. Before doing anything, the API looks the ID up. If it is already stored, it answers "duplicate" and stops.
3. The database also refuses a second row with the same ID (primary key), which covers two copies arriving at the same moment.
4. An alert is only created after a *new* reading is stored, so a repeat never reaches that step.
5. This makes sending **idempotent**: sending twice has the same effect as sending once.

**Likely question:** *Why would the same reading arrive twice?*
**Answer:** Retries. If the network drops after the API saved a reading but before the answer got back, the simulator thinks it failed and sends it again. Idempotency makes retrying safe. Test: `test_duplicate_reading_is_ignored`.

---

## 3. What the edge check does
File: `simulator/edge.py`, function `edge_check`

1. It runs on the gateway (the patient's side) *before* a reading is sent.
2. A value that no living patient could have, like SpO₂ 150 % or heart rate 0, is a sensor glitch. It is removed and flagged (`impossible:spo2=150`).
3. A missing vital is flagged (`missing:heart_rate`), so the gap is recorded as a fault, not hidden.
4. It is cheap and needs no model or history, so it suits a small device. The model and the alerts stay in the cloud.
5. The API checks the same limits again (defence in depth), so it never trusts the edge blindly.

**Likely question:** *Why not run the ML model on the edge too?*
**Answer:** Keeping the model, the limits and the data in one place means a new model is deployed once, every patient gets the same rules, and a lost phone holds almost no patient data. The cost is that alerts wait for the network. The outbox makes sure nothing is lost; it just arrives late and is flagged.

---

## 4. How the "score → if usual" explanation works
File: `app/explain.py`, function `explain`

1. It only runs when the model says Warning or Critical.
2. For each measured vital, it makes a copy of the reading with just that vital set back to this patient's **usual** value (the median of their own recent Normal readings).
3. It asks the model again. If the score for its answer drops by 0.10 or more, that vital is listed as a reason.
4. "SpO₂ 89 % (usual 97): score 0.96 → 0.61 if usual" means a normal SpO₂ alone would make the model much less sure.
5. Reasons are sorted by the biggest drop. If no single vital matters, it says "a combination".

**Likely question:** *What are the limits of this explanation?*
**Answer:** It changes one vital at a time, so two vitals that only matter together can both look small. It explains what the *model* did, not what is clinically true. And the "score" is the model's own confidence, not a calibrated probability. It also showed something useful: the model barely reacts to high glucose, which is why the clinician's limits matter.
