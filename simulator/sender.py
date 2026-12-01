"""Send readings to the API, surviving network problems (R2, R9).

- Retry with exponential backoff and jitter: wait 0.5 s, 1 s, 2 s, 4 s ... (plus a little randomness so
  many devices do not all retry at the same moment) when the API is down or overloaded.
- Do NOT retry when the API says the reading itself is wrong (4xx): sending it again cannot help.
- Store and forward: a reading that still fails waits in an outbox and is sent later, so nothing is lost.
  Retrying is safe because every reading has a unique ID: the API ignores a repeat.
"""
import random
import time

import httpx

RETRY_STATUS = {429, 500, 502, 503, 504}


class Sender:
    def __init__(self, api: str, device_key: str, tries: int = 5, base_delay: float = 0.5,
                 sleep=time.sleep, client: httpx.Client | None = None, rng: random.Random | None = None):
        self.client = client or httpx.Client(base_url=api, timeout=5.0)
        self.headers = {"X-Device-Key": device_key}
        self.tries, self.base_delay, self.sleep = tries, base_delay, sleep
        self.rng = rng or random.Random()
        self.outbox: list[dict] = []
        self.retries = 0

    def backoff(self, attempt: int) -> float:
        return self.base_delay * (2 ** attempt) * self.rng.uniform(0.5, 1.5)

    def request(self, method: str, path: str, **kwargs) -> httpx.Response | None:
        """Try up to `tries` times. Returns the response, or None if the API never answered."""
        for attempt in range(self.tries):
            try:
                response = self.client.request(method, path, headers=self.headers, **kwargs)
                if response.status_code not in RETRY_STATUS:
                    return response
            except httpx.TransportError:          # API not running, connection refused, timeout
                pass
            if attempt < self.tries - 1:
                self.retries += 1
                self.sleep(self.backoff(attempt))
        return None

    def send(self, reading: dict) -> tuple[str, dict]:
        """Returns ("ok" | "duplicate" | "rejected" | "queued", details)."""
        if self.outbox:
            # The API was unreachable a moment ago. Queue behind the older readings instead of waiting
            # through another full set of retries: this keeps readings in order and the gateway responsive.
            self.outbox.append(reading)
            return "queued", {}
        response = self.request("POST", "/readings", json=reading)
        if response is None:
            self.outbox.append(reading)            # store and forward: try again next round
            return "queued", {}
        if response.status_code == 200:
            body = response.json()
            return ("duplicate" if body.get("duplicate") else "ok"), body
        return "rejected", {"status_code": response.status_code, "detail": response.text[:200]}

    def flush_outbox(self) -> list[tuple[str, dict]]:
        """Re-send readings that failed earlier, oldest first. Stops at the first one that still fails."""
        waiting, self.outbox, results = self.outbox, [], []
        for i, reading in enumerate(waiting):
            outcome, body = self.send(reading)
            if outcome == "queued":                    # still offline: keep the rest, in order, for next time
                self.outbox.extend(waiting[i + 1:])
                break
            results.append((outcome, body))
        return results
