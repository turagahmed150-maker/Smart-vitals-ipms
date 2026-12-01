# Smart Vitals architecture

Three separate services. Each starts with one command and they talk **only through HTTP APIs**:
no service imports another's code or opens another's files.

```mermaid
flowchart LR
    subgraph EDGE["EDGE: patient's home (simulated)"]
        S["Wearable sensors x 20 patients<br/>simulator/sensors.py"]
        E["Edge check<br/>simulator/edge.py<br/>drop impossible values,<br/>flag missing vitals"]
        Q["Sender<br/>simulator/sender.py<br/>retry + backoff,<br/>store-and-forward outbox"]
        S --> E --> Q
    end

    subgraph CLOUD["CLOUD: MedLink server"]
        A["Smart Vitals API<br/>app/ (FastAPI, port 8000)<br/>validate again, ML model,<br/>thresholds, alerts, access control"]
        M[("ML model<br/>models/first_model.joblib")]
        D[("SQLite<br/>data/private/smartvitals.db<br/>readings, alerts, thresholds,<br/>users, audit log")]
        A --- M
        A --- D
    end

    subgraph CLINIC["CLINIC: clinician's browser"]
        W["Dashboard service<br/>dashboard/ (port 8080)"]
        B["Browser<br/>charts, alert inbox,<br/>threshold form"]
        W <--> B
    end

    Q -- "HTTP POST /readings<br/>X-Device-Key<br/>(HTTPS in production)" --> A
    Q -. "GET /devices" .-> A
    W -- "HTTP /patients, /alerts, /thresholds<br/>Bearer token of the logged-in user<br/>(HTTPS in production)" --> A
```

## What runs where

| | Edge (simulator) | Cloud (API) | Dashboard |
|---|---|---|---|
| Start with | `python -m simulator` | `python -m app` | `python -m dashboard` |
| Port | (client only) | 8000 | 8080 |
| Does | makes readings; **edge check**: drops impossible values, flags missing ones; retries with backoff; keeps unsent readings in an outbox | checks every reading again; runs the **ML model**; applies per-patient thresholds; raises alerts; stores history; enforces login and access rules; audit log | serves the page; keeps the login token in an HttpOnly cookie; forwards allowed requests to the API |
| Holds patient data? | only readings not yet sent | **yes**: the only database | no |
| Knows secrets | device key (`.env`) | password hashes, token hashes, device key | the user's session cookie only |
| Requirements | R2, R9, R11 | R1, R3, R4, R5, R6, R9, R10, R11 | R5, R8, R10 |

## Why this split (edge versus cloud)

**On the edge: only cheap, rule-based work that needs no history.** Checking that a SpO₂ value is not 150 % takes
microseconds and no model. Doing it at the edge means a glitch never travels over the network or reaches the model,
and the gap is labelled as a sensor fault, not hidden. The outbox also lives on the edge, because it is the edge
that loses the connection.

**In the cloud: the model, the decisions and the data.** The model, the patient's thresholds and the alert rules
change over time and must be the same for everyone, so they live in one place that can be updated and audited.
A cheap edge device (phone, home hub) may be lost or stolen, so it should hold as little patient data as possible.
Running the model in the cloud also means a new model is deployed once, not on thousands of devices.

**Trade-offs** (for the report's critical evaluation):
- If the network is down, no alert can reach the clinician, however clever the edge is. The outbox makes sure
  nothing is lost and late readings are flagged, but the alert is delayed. Running a small model on the edge too
  (a local warning for the patient) would help; it was not built for this prototype.
- The edge check duplicates the API's limits table. A test (`tests/test_edge.py`) checks they stay the same;
  the API never trusts the edge and checks again.

## Why three services talking over HTTP (microservice style)

- **Separation of duties:** the dashboard cannot read the database at all, so a bug in the dashboard cannot leak
  patients' data around the API's access rules (R5).
- **Replaceable parts:** a real wearable gateway could replace the simulator without changing the API, because
  it only needs to send the same JSON to `POST /readings`.
- **Independent restarts:** the simulator can be stopped and started (its outbox and retry cover it) while the
  dashboard keeps showing history.

The API documents itself: with it running, open http://127.0.0.1:8000/docs.

## What was not done, and why

- **Containers (Docker):** not used for this submission; each service has a one-command start instead.
  The services were built to be containerised later: each one is configured only through environment variables
  (`SMARTVITALS_API`, `SMARTVITALS_DB`, `SMARTVITALS_DEVICE_KEY`, ports) and has no shared files with the others.
- **HTTPS:** the prototype runs on `127.0.0.1` (one computer) over plain HTTP. A real deployment must put TLS in front
  of the API and the dashboard; see `docs/data-protection.md`.
- **MQTT:** readings go over HTTP POST because the API already speaks HTTP and each reading needs an answer
  (accepted, duplicate or rejected). MQTT would suit thousands of low-power devices better.
