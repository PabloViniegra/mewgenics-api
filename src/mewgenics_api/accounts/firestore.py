"""Accounts in Firestore."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import asdict, replace
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from google.api_core.exceptions import (
    Aborted,
    GoogleAPICallError,
    NotFound,
    ResourceExhausted,
    RetryError,
    ServiceUnavailable,
)
from google.api_core.retry import Retry, if_exception_type
from google.cloud import firestore

from mewgenics_api.accounts.store import (
    Account,
    AccountMissing,
    Key,
    KeyOwner,
    StoreUnavailable,
    free_slot,
    new_session,
)

log = logging.getLogger(__name__)

# The client waits for minutes by default, which would exhaust the request threads.
CALL: dict[str, Any] = {"timeout": 5, "retry": Retry(timeout=5)}
# The client retries a commit only after these errors, fewer than for the other calls.
COMMIT: dict[str, Any] = {
    "timeout": 5,
    "retry": Retry(if_exception_type(ResourceExhausted, ServiceUnavailable), timeout=5),
}


class _Transaction(firestore.Transaction):
    """The client has no public way to limit how long these three calls wait."""

    def _begin(self, retry_id: bytes | None = None) -> None:
        answer = self._client._firestore_api.begin_transaction(
            request={
                "database": self._client._database_string,
                "options": self._options_protobuf(retry_id),
            },
            metadata=self._client._rpc_metadata,
            **CALL,
        )
        self._id = answer.transaction

    def _rollback(self) -> None:
        # The client also rolls back when the transaction could not begin, and that would hide why.
        if not self.in_progress:
            return
        try:
            self._client._firestore_api.rollback(
                request={"database": self._client._database_string, "transaction": self._id},
                metadata=self._client._rpc_metadata,
                **CALL,
            )
        finally:
            self._clean_up()

    def _commit(self) -> list[Any]:
        answer = self._client._firestore_api.commit(
            request={
                "database": self._client._database_string,
                "writes": self._write_pbs,
                "transaction": self._id,
            },
            metadata=self._client._rpc_metadata,
            **COMMIT,
        )
        self._clean_up()
        self.write_results = list(answer.write_results)
        self.commit_time = answer.commit_time
        return self.write_results


def _unavailable(error: Exception) -> StoreUnavailable:
    causes = []
    cause: BaseException | None = error
    while cause:
        causes.append(type(cause).__name__)
        cause = cause.__cause__
    # Only the types: the messages can carry account ids and key hashes.
    log.error("Firestore is unavailable: %s", " from ".join(causes))
    return StoreUnavailable(str(error))


@contextmanager
def _available() -> Iterator[None]:
    try:
        yield
    except (GoogleAPICallError, RetryError) as error:
        raise _unavailable(error) from error
    except ValueError as error:
        # How the client reports a transaction that lost to others on every attempt.
        if not isinstance(error.__cause__, Aborted):
            raise
        raise _unavailable(error) from error


def _account(snapshot: Any) -> Account | None:
    data = snapshot.to_dict()
    if data is None:
        return None
    keys = tuple(Key(**key) for key in data["keys"])
    return Account(snapshot.id, data["name"], data["created_at"], keys, data.get("session", ""))


class FirestoreStore:
    def __init__(self, project: str) -> None:
        self._db = firestore.Client(project=project)

    def close(self) -> None:
        self._db.close()  # type: ignore[no-untyped-call]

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
    def save_login(self, account_id: str, name: str, now: datetime) -> Account:
        ref = self._account_ref(account_id)

        @firestore.transactional
        def save(transaction: firestore.Transaction) -> Account:
            account = _account(ref.get(transaction=transaction, **CALL))
            if account is None:
                account = Account(account_id, name, now, session=new_session())
                content = {"name": name, "created_at": now, "keys": [], "session": account.session}
                transaction.create(ref, content)
            elif account.name != name:
                transaction.update(ref, {"name": name})
            return replace(account, name=name)

        saved: Account = save(_Transaction(self._db))
        return saved

    @_available()
    def end_sessions(self, account_id: str) -> None:
        # Deleting the account has already ended them.
        with suppress(NotFound):
            self._account_ref(account_id).update({"session": new_session()}, **CALL)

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

        delete(_Transaction(self._db))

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

        added: Key = add(_Transaction(self._db))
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

        result: Key | None = remove(_Transaction(self._db))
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
