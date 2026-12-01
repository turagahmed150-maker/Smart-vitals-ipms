"""The IoT-style feed: one command streams readings for every registered patient to the API (R2).

    python -m simulator                     # 40 rounds, one round every 5 seconds (about 3 minutes)
    python -m simulator --rounds 10 --interval 0.5 --no-faults

Talks to the API only over HTTP. Needs the device key in .env (created by python -m app.seed).
"""
import argparse
import os
import random
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .edge import edge_check
from .sender import Sender
from .sensors import FAULT_RATES, PatientSensors, add_faults

ROOT = Path(__file__).resolve().parents[1]
LATE_DELAY = timedelta(seconds=90)      # how long a "late" reading was held on the device


def device_key() -> str:
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("SMARTVITALS_DEVICE_KEY="):
                os.environ.setdefault("SMARTVITALS_DEVICE_KEY", line.split("=", 1)[1].strip())
    return os.environ.get("SMARTVITALS_DEVICE_KEY", "")


def run(sender: Sender, rounds: int, interval: float, seed: int, faults: bool, decline: str | None,
        log=print, sleep=time.sleep, edge: bool = True) -> Counter:
    rng = random.Random(seed)
    response = sender.request("GET", "/devices")
    if response is None or response.status_code != 200:
        raise SystemExit("Could not reach the API or the device key was refused. Is `python -m app` running?")
    devices = response.json()
    sensors = [PatientSensors(d["patient_id"], d["risk_level"], d["diabetic"], random.Random(f"{seed}-{d['patient_id']}"))
               for d in devices]
    log(f"Streaming {len(sensors)} patients for {rounds} rounds" + (" with faults" if faults else ""))
    rates = FAULT_RATES if faults else {k: 0.0 for k in FAULT_RATES}
    totals: Counter = Counter()

    def record(outcome, body):
        totals[outcome] += 1
        if outcome == "ok":
            totals[body["status"]] += 1
            if body.get("alert_id"):
                log(f"  ALERT  {body['reading_id'][:8]}  Critical reading -> alert #{body['alert_id']}")

    started = datetime.now(timezone.utc)
    for n in range(rounds):
        for outcome, body in sender.flush_outbox():          # store and forward
            record(outcome, body)
        for s in sensors:
            if decline and s.patient_id == decline:            # one patient slowly gets worse (a trend to spot)
                s.decline = max(0.0, (n - rounds / 2) / (rounds / 2)) * 1.4
            when = datetime.now(timezone.utc)
            reading, problems = add_faults(s.read(when), rng, rates)
            if "late" in problems:
                # Measured 90 seconds ago and held on the device while offline. Only once the stream has
                # run that long, so a late reading never pretends to come from before the stream started.
                if when - started >= LATE_DELAY:
                    reading["measured_at"] = (when - LATE_DELAY).isoformat(timespec="seconds")
                else:
                    problems.remove("late")
            if edge:                                            # R11: quick check on the edge before sending
                reading, flags = edge_check(reading, s.diabetic)
                totals.update("edge:" + f.split(":")[0] for f in flags)
            outcome, body = sender.send(reading)
            record(outcome, body)
            totals.update(f"fault:{p}" for p in problems)
            if "duplicate" in problems:
                record(*sender.send(reading))
            if outcome == "rejected":
                log(f"  REJECTED {s.patient_id}: {body.get('detail', '')[:120]}")
        log(f"Round {n + 1}/{rounds} done")
        if n < rounds - 1:
            sleep(interval)
    for outcome, body in sender.flush_outbox():
        record(outcome, body)
    return totals


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Smart Vitals simulated sensor feed")
    p.add_argument("--api", default=os.environ.get("SMARTVITALS_API", "http://127.0.0.1:8000"))
    p.add_argument("--rounds", type=int, default=40)
    p.add_argument("--interval", type=float, default=5.0, help="seconds between rounds")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--no-faults", action="store_true", help="turn off dropouts, glitches, duplicates and late readings")
    p.add_argument("--decline", default="P011", help="patient who slowly deteriorates ('' for none)")
    p.add_argument("--no-edge", action="store_true",
                   help="switch the edge check off, to show that the cloud API still rejects impossible values")
    args = p.parse_args(argv)
    sender = Sender(args.api, device_key())
    t = run(sender, args.rounds, args.interval, args.seed, not args.no_faults, args.decline or None,
            edge=not args.no_edge)
    print(f"\nSent {t['ok']} readings: Normal {t['Normal']}, Warning {t['Warning']}, Critical {t['Critical']}, "
          f"Incomplete {t['Incomplete']}")
    print(f"Duplicates ignored by the API: {t['duplicate']} | rejected: {t['rejected']} | "
          f"network retries: {sender.retries} | still waiting in outbox: {len(sender.outbox)}")
    print("Faults injected: " + ", ".join(f"{k[6:]} {v}" for k, v in sorted(t.items()) if k.startswith("fault:")))
    print(f"Edge check: removed {t['edge:impossible']} impossible values, flagged {t['edge:missing']} missing vitals"
          if not args.no_edge else "Edge check: OFF")
    return 0


if __name__ == "__main__":
    sys.exit(main())
