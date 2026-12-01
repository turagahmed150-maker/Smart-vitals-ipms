"""Simulator tests: retry with backoff, store and forward, and a full run against the API (R2, R9)."""
import random

import httpx

from simulator.__main__ import run
from simulator.sender import Sender
from simulator.sensors import PatientSensors, add_faults


def flaky_api(failures: int):
    """A fake API that fails `failures` times with a network error, then works."""
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] <= failures:
            raise httpx.ConnectError("API down")
        return httpx.Response(200, json={"status": "Normal", "duplicate": False, "reading_id": "x"})
    return httpx.Client(base_url="http://api", transport=httpx.MockTransport(handler)), calls


def test_retries_with_growing_waits():
    client, calls = flaky_api(failures=3)
    waits = []
    sender = Sender("http://api", "k", client=client, sleep=waits.append, rng=random.Random(1))
    assert sender.send({"reading_id": "r1"})[0] == "ok"
    assert calls["n"] == 4 and len(waits) == 3
    assert waits[0] < waits[1] < waits[2]                     # exponential backoff


def test_store_and_forward_when_api_stays_down():
    client, calls = flaky_api(failures=10)
    sender = Sender("http://api", "k", tries=3, client=client, sleep=lambda s: None)
    assert sender.send({"reading_id": "r1"})[0] == "queued" and len(sender.outbox) == 1
    calls["n"] = 100                                          # the API comes back
    assert sender.flush_outbox()[0][0] == "ok" and sender.outbox == []


def test_while_offline_new_readings_queue_in_order_without_waiting():
    client, calls = flaky_api(failures=1000)
    waits = []
    sender = Sender("http://api", "k", tries=3, client=client, sleep=waits.append)
    for i in range(5):
        assert sender.send({"reading_id": f"r{i}"})[0] == "queued"
    assert len(waits) == 2                                    # only the first reading went through retries
    assert sender.flush_outbox() == [] and len(sender.outbox) == 5   # still down: nothing lost
    calls["n"] = 10_000                                       # back online (past the 1000 failures)
    assert [o for o, _ in sender.flush_outbox()] == ["ok"] * 5 and sender.outbox == []


def test_bad_request_is_not_retried():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(422, json={"detail": "impossible"})
    client = httpx.Client(base_url="http://api", transport=httpx.MockTransport(handler))
    sender = Sender("http://api", "k", client=client, sleep=lambda s: None)
    assert sender.send({"reading_id": "r1"})[0] == "rejected" and calls["n"] == 1


def test_glucose_only_for_diabetic_patients():
    rng = random.Random(0)
    assert PatientSensors("P1", 1, False, rng).read()["glucose"] is None
    assert PatientSensors("P2", 1, True, rng).read()["glucose"] is not None


def test_faults_are_injected():
    rng = random.Random(0)
    sensor = PatientSensors("P1", 2, False, rng)
    always = {"dropout": 1, "big_dropout": 0, "impossible": 0, "late": 0, "duplicate": 0}
    reading, faults = add_faults(sensor.read(), rng, always)
    assert faults == ["dropout"] and sum(v is None for v in reading.values()) >= 2   # glucose + one sensor


def test_full_run_against_the_api(system):
    client, _ = system
    sender = Sender("", "test-device-key", client=client, sleep=lambda s: None)
    totals = run(sender, rounds=3, interval=0, seed=1, faults=True, decline=None, log=lambda *a: None,
                 sleep=lambda s: None)
    assert totals["ok"] + totals["rejected"] == 60             # 20 patients x 3 rounds
    assert totals["duplicate"] == totals["fault:duplicate"]    # every resend was ignored
