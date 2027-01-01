"""What the accounts need from a database."""

import secrets
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

MAX_KEYS = 3


class StoreUnavailable(Exception):
    """The database did not answer."""


class KeyLimitReached(Exception):
    """The account already has every key it can have."""


class AccountMissing(Exception):
    """The account does not exist or was deleted."""


@dataclass(frozen=True)
class Key:
    digest: str
    slot: int
    name: str
    hint: str
    created_at: datetime

    @property
    def id(self) -> str:
        return self.digest[:16]


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    created_at: datetime
    keys: tuple[Key, ...] = ()
    session: str = ""
    """Its cookies must carry this value. Empty in accounts that predate it."""


@dataclass(frozen=True)
class KeyOwner:
    account_id: str
    slot: int

    @property
    def subject(self) -> str:
        """Who the usage is charged to: replacing a key does not reset its limits."""
        return f"{self.account_id}:{self.slot}"


def new_session() -> str:
    return secrets.token_urlsafe(16)


def free_slot(keys: tuple[Key, ...]) -> int:
    used = {key.slot for key in keys}
    for slot in range(1, MAX_KEYS + 1):
        if slot not in used:
            return slot
    raise KeyLimitReached


class AccountStore(Protocol):
    def account(self, account_id: str) -> Account | None: ...

    def save_login(self, account_id: str, name: str, now: datetime) -> Account:
        """Create the account, or update its name."""
        ...

    def end_sessions(self, account_id: str) -> None:
        """Replace the session of the account, if it still exists."""

    def delete_account(self, account_id: str) -> None:
        """Delete the account and its keys."""

    def add_key(self, account_id: str, digest: str, name: str, hint: str, now: datetime) -> Key:
        """Raise KeyLimitReached or AccountMissing when the key cannot be added."""
        ...

    def remove_key(self, account_id: str, key_id: str) -> Key | None:
        """Remove a key of this account; None if the account has no such key."""
        ...

    def key_owner(self, digest: str) -> KeyOwner | None: ...

    def usage(self, subject: str, day: date) -> int: ...

    def add_usage(self, subject: str, day: date, requests: int) -> None: ...

    def close(self) -> None: ...
