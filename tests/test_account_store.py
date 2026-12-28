"""The same expectations for the store of the tests and for Firestore.

The Firestore half needs its emulator: set FIRESTORE_EMULATOR_HOST to run it.
"""

import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime

import pytest
from google.api_core.exceptions import Aborted
from memory_store import MemoryStore

from mewgenics_api.accounts.firestore import FirestoreStore, _available
from mewgenics_api.accounts.store import (
    MAX_KEYS,
    AccountMissing,
    AccountStore,
    KeyLimitReached,
    KeyOwner,
    StoreUnavailable,
)

NOW = datetime(2026, 5, 1, 12, tzinfo=UTC)
TODAY = date(2026, 5, 1)

emulator = pytest.mark.skipif(
    "FIRESTORE_EMULATOR_HOST" not in os.environ, reason="needs the Firestore emulator"
)


@pytest.fixture(params=["memory", pytest.param("firestore", marks=emulator)])
def store(request: pytest.FixtureRequest) -> AccountStore:
    if request.param == "memory":
        return MemoryStore()
    # A project per test keeps their data apart.
    return FirestoreStore(f"test-{uuid.uuid4().hex[:12]}")


def digest(number: int) -> str:
    return f"{number:064x}"[::-1]


def test_sign_in_creates_the_account_and_then_updates_its_name(store: AccountStore) -> None:
    assert store.account("github:1") is None
    store.save_login("github:1", "Tom", NOW)
    store.add_key("github:1", digest(1), "bot", "abcd", NOW)
    store.save_login("github:1", "Thomas", datetime(2026, 6, 1, tzinfo=UTC))
    account = store.account("github:1")
    assert account is not None
    assert (account.id, account.name, account.created_at) == ("github:1", "Thomas", NOW)
    assert [(key.digest, key.name, key.hint) for key in account.keys] == [
        (digest(1), "bot", "abcd")
    ]


def test_a_removed_key_stops_working_and_frees_its_slot(store: AccountStore) -> None:
    store.save_login("github:1", "Tom", NOW)
    keys = [store.add_key("github:1", digest(n), "bot", "abcd", NOW) for n in range(MAX_KEYS)]
    assert [key.slot for key in keys] == [1, 2, 3]
    with pytest.raises(KeyLimitReached):
        store.add_key("github:1", digest(9), "bot", "abcd", NOW)
    assert store.key_owner(digest(9)) is None

    assert store.remove_key("github:1", keys[1].id) == keys[1]
    assert store.key_owner(digest(1)) is None
    assert store.key_owner(digest(2)) == KeyOwner("github:1", 3)
    assert store.add_key("github:1", digest(9), "bot", "abcd", NOW).slot == 2


def test_an_account_cannot_remove_the_key_of_another(store: AccountStore) -> None:
    store.save_login("github:1", "Tom", NOW)
    store.save_login("discord:1", "Ann", NOW)
    key = store.add_key("github:1", digest(1), "bot", "abcd", NOW)
    assert store.remove_key("discord:1", key.id) is None
    assert store.remove_key("discord:404", key.id) is None
    assert store.key_owner(digest(1)) == KeyOwner("github:1", 1)


def test_deleting_an_account_deletes_its_keys(store: AccountStore) -> None:
    store.save_login("github:1", "Tom", NOW)
    store.add_key("github:1", digest(1), "bot", "abcd", NOW)
    store.delete_account("github:1")
    store.delete_account("github:1")
    assert store.account("github:1") is None
    assert store.key_owner(digest(1)) is None
    with pytest.raises(AccountMissing):
        store.add_key("github:1", digest(2), "bot", "abcd", NOW)


def test_usage_adds_up_per_subject_and_day(store: AccountStore) -> None:
    assert store.usage("github:1:1", TODAY) == 0
    store.add_usage("github:1:1", TODAY, 50)
    store.add_usage("github:1:1", TODAY, 7)
    assert store.usage("github:1:1", TODAY) == 57
    assert store.usage("github:1:2", TODAY) == 0
    assert store.usage("github:1:1", date(2026, 5, 2)) == 0


@emulator
def test_simultaneous_requests_cannot_exceed_the_maximum_of_keys() -> None:
    store = FirestoreStore(f"test-{uuid.uuid4().hex[:12]}")
    store.save_login("github:1", "Tom", NOW)

    def add(number: int) -> bool:
        try:
            store.add_key("github:1", digest(number), "bot", "abcd", NOW)
        except (KeyLimitReached, StoreUnavailable):
            return False
        return True

    with ThreadPoolExecutor(5) as pool:
        added = list(pool.map(add, range(1, 6)))
    account = store.account("github:1")
    assert account is not None
    # Under contention some requests may have to be retried, but none gets past the maximum.
    assert 1 <= added.count(True) == len(account.keys) <= MAX_KEYS
    assert len({key.slot for key in account.keys}) == len(account.keys)


def test_a_transaction_that_always_loses_can_be_retried_later() -> None:
    with pytest.raises(StoreUnavailable), _available():
        raise ValueError("Failed to commit transaction in 5 attempts.") from Aborted("busy")  # type: ignore[no-untyped-call]
    with pytest.raises(ValueError, match="other"), _available():
        raise ValueError("other")
