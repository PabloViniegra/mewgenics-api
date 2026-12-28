"""Accounts of the running application."""

import time
from collections.abc import Callable
from datetime import UTC, datetime

import httpx

from mewgenics_api.accounts import tokens
from mewgenics_api.accounts.limits import DailyLimiter, Limiter
from mewgenics_api.accounts.settings import Settings, load_settings
from mewgenics_api.accounts.store import AccountStore, Key, KeyOwner

REQUESTS_PER_MINUTE = 60
REQUESTS_PER_DAY = 5_000
KEY_CHANGES_PER_HOUR = 20

OWNER_CACHE_SECONDS = 300
OWNER_CACHE_SIZE = 10_000


class Accounts:
    def __init__(
        self,
        settings: Settings,
        store: AccountStore,
        http: httpx.Client | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.settings = settings
        self.store = store
        self.http = http or httpx.Client(timeout=10)
        self.clock = clock
        self.per_minute = Limiter(REQUESTS_PER_MINUTE, 60, clock)
        self.per_day = DailyLimiter(REQUESTS_PER_DAY, clock, store)
        self.account_requests = Limiter(REQUESTS_PER_MINUTE, 60, clock)
        self.changes = Limiter(KEY_CHANGES_PER_HOUR, 3600, clock)
        self._owners: dict[str, tuple[float, KeyOwner | None]] = {}

    def now(self) -> datetime:
        return datetime.fromtimestamp(self.clock(), UTC)

    def owner(self, key: str) -> KeyOwner | None:
        """Who a key belongs to; None if it is made up or revoked."""
        if not tokens.is_genuine(self.settings.secret, key):
            return None
        digest = tokens.digest(key)
        expires_at, owner = self._owners.get(digest, (0.0, None))
        if self.clock() >= expires_at:
            owner = self.store.key_owner(digest)
            if len(self._owners) >= OWNER_CACHE_SIZE:
                self._owners.clear()
            self._owners[digest] = (self.clock() + OWNER_CACHE_SECONDS, owner)
        return owner

    def create_key(self, account_id: str, name: str) -> tuple[str, Key]:
        key = tokens.new_key(self.settings.secret)
        hint = key[-4:]
        return key, self.store.add_key(account_id, tokens.digest(key), name, hint, self.now())

    def revoke_key(self, account_id: str, key_id: str) -> bool:
        key = self.store.remove_key(account_id, key_id)
        if key is None:
            return False
        self._owners.pop(key.digest, None)
        return True

    def delete_account(self, account_id: str) -> None:
        self.store.delete_account(account_id)
        for digest, (_, owner) in list(self._owners.items()):
            if owner and owner.account_id == account_id:
                self._owners.pop(digest, None)

    def close(self) -> None:
        self.per_day.save_all()
        self.http.close()


def accounts_from_env() -> Accounts | None:
    settings = load_settings()
    if settings is None:
        return None
    # Self-hosted copies without accounts do not pay for loading the Firestore client.
    from mewgenics_api.accounts.firestore import FirestoreStore

    return Accounts(settings, FirestoreStore(settings.google_project))
