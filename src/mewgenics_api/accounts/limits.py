"""Request limits in fixed windows, counted in memory.

The counts are exact only with one running instance, which is how the service is deployed.
"""

import logging
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from math import ceil
from threading import Lock

from mewgenics_api.accounts.store import AccountStore, StoreUnavailable

DAY = 86_400
SAVE_EVERY = 50

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Quota:
    limit: int
    remaining: int
    reset: int
    allowed: bool


class Limiter:
    def __init__(self, limit: int, seconds: int, clock: Callable[[], float]) -> None:
        self.limit = limit
        self._seconds = seconds
        self._clock = clock
        self._lock = Lock()
        self._window = -1
        self._used: Counter[str] = Counter()

    def _current_window(self) -> int:
        """Forget the counts of past windows. The caller holds the lock."""
        window = int(self._clock() // self._seconds)
        if window != self._window:
            self._window = window
            self._used.clear()
        return window

    def spend(self, subject: str) -> Quota:
        with self._lock:
            window = self._current_window()
            allowed = self._used[subject] < self.limit
            if allowed:
                self._used[subject] += 1
            reset = ceil((window + 1) * self._seconds - self._clock())
            return Quota(self.limit, max(0, self.limit - self._used[subject]), reset, allowed)


class DailyLimiter(Limiter):
    """Limit per UTC day that survives restarts. Counts are saved in batches."""

    def __init__(self, limit: int, clock: Callable[[], float], store: AccountStore) -> None:
        super().__init__(limit, DAY, clock)
        self._store = store
        self._unsaved: Counter[str] = Counter()

    def _current_window(self) -> int:
        previous = self._window
        window = super()._current_window()
        if window != previous:
            self._unsaved.clear()
        return window

    def spend(self, subject: str) -> Quota:
        with self._lock:
            window = self._current_window()
            known = subject in self._used
        if not known:
            stored = self._store.usage(subject, _day(window))
            with self._lock:
                if self._current_window() == window:
                    self._used.setdefault(subject, stored)

        quota = super().spend(subject)
        if quota.allowed:
            with self._lock:
                self._unsaved[subject] += 1
                # Not >=, which would retry a failed save on every request.
                full = self._unsaved[subject] % SAVE_EVERY == 0
            if full:
                self._save(subject)
        return quota

    def _save(self, subject: str) -> None:
        with self._lock:
            window = self._current_window()
            requests = self._unsaved.pop(subject, 0)
        if not requests:
            return
        try:
            self._store.add_usage(subject, _day(window), requests)
        except StoreUnavailable:
            log.warning("Could not save the usage of %d requests", requests)
            with self._lock:
                if self._current_window() == window:
                    self._unsaved[subject] += requests

    def save_all(self) -> None:
        with self._lock:
            subjects = list(self._unsaved)
        for subject in subjects:
            self._save(subject)


def _day(window: int) -> date:
    return datetime.fromtimestamp(window * DAY, UTC).date()
