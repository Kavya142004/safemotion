"""Values and counters that are kept in memory for a short time.

The application runs as one process with several threads, so a dictionary with a lock is enough.
With more than one process, this would have to move to Redis or the database."""

import time
from threading import Lock

from app.core.errors import RateLimited


class Cache:
    def __init__(self):
        self.memory = {}  # key -> (expiry time, value)
        self.lock = Lock()

    def get(self, key: str):
        expires, value = self.memory.get(key, (0, None))
        return value if expires > time.time() else None

    def set(self, key: str, value, seconds: int) -> None:
        with self.lock:
            self.remove_expired()
            self.memory[key] = (time.time() + seconds, value)

    def count(self, key: str, seconds: int) -> int:
        """Add one to a counter that starts again every ``seconds`` and return its value."""
        key = f"{key}:{int(time.time()) // seconds}"
        with self.lock:
            self.remove_expired()
            value = self.memory.get(key, (0, 0))[1] + 1
            self.memory[key] = (time.time() + seconds, value)
        return value

    def remove_expired(self) -> None:
        if len(self.memory) > 5000:
            now = time.time()
            self.memory = {k: v for k, v in self.memory.items() if v[0] > now}


cache = Cache()


def check_rate_limit(key: str, limit: int, seconds: int) -> None:
    if cache.count(f"rate:{key}", seconds) > limit:
        raise RateLimited("Too many requests. Please wait and try again.")
