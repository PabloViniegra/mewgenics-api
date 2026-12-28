"""Accounts in Firestore."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from google.api_core.exceptions import Aborted, GoogleAPICallError, RetryError
from google.api_core.retry import Retry
from google.cloud import firestore

from mewgenics_api.accounts.store import (
    Account,
    AccountMissing,
    Key,
    KeyOwner,
    StoreUnavailable,
    free_slot,
)

# The client waits for minutes by default, which would exhaust the request threads.
CALL: dict[str, Any] = {"timeout": 5, "retry": Retry(timeout=5)}


@contextmanager
def _available() -> Iterator[None]:
    try:
        yield
    except (GoogleAPICallError, RetryError) as error:
        raise StoreUnavailable(str(error)) from error
    except ValueError as error:
        # How the client reports a transaction that lost to others on every attempt.
        if not isinstance(error.__cause__, Aborted):
            raise
        raise StoreUnavailable(str(error)) from error


def _account(snapshot: Any) -> Account | None:
    data = snapshot.to_dict()
    if data is None:
        return None
    keys = tuple(Key(**key) for key in data["keys"])
    return Account(snapshot.id, data["name"], data["created_at"], keys)


class FirestoreStore:
    def __init__(self, project: str) -> None:
        self._db = firestore.Client(project=project)

    def _account_ref(self, account_id: str) -> Any:
        return self._db.collection("accounts").document(account_id)

    def _key_ref(self, digest: str) -> Any:
        return self._db.collection("keys").document(digest)

    def _usage_ref(self, subject: str, day: date) -> Any:
        return self._db.collection("usage").document(f"{subject}:{day.isoformat()}")

    @_available()
    def account(self, account_id: str) -> Account | None:
        return _account(self._account_ref(account_id).get(**CALL))

    @_available()
    def save_login(self, account_id: str, name: str, now: datetime) -> None:
        ref = self._account_ref(account_id)

        @firestore.transactional
        def save(transaction: firestore.Transaction) -> None:
            account = _account(ref.get(transaction=transaction, **CALL))
            if account is None:
                transaction.create(ref, {"name": name, "created_at": now, "keys": []})
            elif account.name != name:
                transaction.update(ref, {"name": name})

        save(self._db.transaction())

    @_available()
    def delete_account(self, account_id: str) -> None:
        ref = self._account_ref(account_id)

        @firestore.transactional
        def delete(transaction: firestore.Transaction) -> None:
            account = _account(ref.get(transaction=transaction, **CALL))
            if account is None:
                return
            for key in account.keys:
                transaction.delete(self._key_ref(key.digest))
            transaction.delete(ref)

        delete(self._db.transaction())

    @_available()
    def add_key(self, account_id: str, digest: str, name: str, hint: str, now: datetime) -> Key:
        ref = self._account_ref(account_id)

        @firestore.transactional
        def add(transaction: firestore.Transaction) -> Key:
            account = _account(ref.get(transaction=transaction, **CALL))
            if account is None:
                raise AccountMissing
            key = Key(digest, free_slot(account.keys), name, hint, now)
            transaction.update(ref, {"keys": [asdict(item) for item in (*account.keys, key)]})
            transaction.create(self._key_ref(digest), asdict(KeyOwner(account_id, key.slot)))
            return key

        added: Key = add(self._db.transaction())
        return added

    @_available()
    def remove_key(self, account_id: str, key_id: str) -> Key | None:
        ref = self._account_ref(account_id)

        @firestore.transactional
        def remove(transaction: firestore.Transaction) -> Key | None:
            account = _account(ref.get(transaction=transaction, **CALL))
            removed = (
                next((key for key in account.keys if key.id == key_id), None) if account else None
            )
            if account is None or removed is None:
                return None
            kept = [asdict(key) for key in account.keys if key != removed]
            transaction.update(ref, {"keys": kept})
            transaction.delete(self._key_ref(removed.digest))
            return removed

        result: Key | None = remove(self._db.transaction())
        return result

    @_available()
    def key_owner(self, digest: str) -> KeyOwner | None:
        data = self._key_ref(digest).get(**CALL).to_dict()
        return None if data is None else KeyOwner(**data)

    @_available()
    def usage(self, subject: str, day: date) -> int:
        data = self._usage_ref(subject, day).get(**CALL).to_dict()
        return 0 if data is None else int(data["requests"])

    @_available()
    def add_usage(self, subject: str, day: date, requests: int) -> None:
        # A TTL policy on expires_at deletes the counters of past days.
        expires_at = datetime.combine(day, time(), UTC) + timedelta(days=1)
        self._usage_ref(subject, day).set(
            {"requests": firestore.Increment(requests), "expires_at": expires_at},
            merge=True,
            **CALL,
        )
