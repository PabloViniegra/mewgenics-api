from collections import Counter
from dataclasses import replace
from datetime import date, datetime

from mewgenics_api.accounts.store import (
    Account,
    AccountMissing,
    Key,
    KeyOwner,
    StoreUnavailable,
    free_slot,
    new_session,
)


class MemoryStore:
    def __init__(self) -> None:
        self.accounts: dict[str, Account] = {}
        self.used: Counter[tuple[str, date]] = Counter()
        self.key_reads = 0
        self.usage_writes = 0
        self.down = False
        self.closed = False

    def _check(self) -> None:
        if self.down:
            raise StoreUnavailable

    def account(self, account_id: str) -> Account | None:
        self._check()
        return self.accounts.get(account_id)

    def save_login(self, account_id: str, name: str, now: datetime) -> Account:
        self._check()
        account = self.accounts.get(account_id) or Account(
            account_id, name, now, session=new_session()
        )
        self.accounts[account_id] = replace(account, name=name)
        return self.accounts[account_id]

    def end_sessions(self, account_id: str) -> None:
        self._check()
        if account := self.accounts.get(account_id):
            self.accounts[account_id] = replace(account, session=new_session())

    def delete_account(self, account_id: str) -> None:
        self.accounts.pop(account_id, None)

    def add_key(self, account_id: str, digest: str, name: str, hint: str, now: datetime) -> Key:
        account = self.accounts.get(account_id)
        if account is None:
            raise AccountMissing
        key = Key(digest, free_slot(account.keys), name, hint, now)
        self.accounts[account_id] = replace(account, keys=(*account.keys, key))
        return key

    def remove_key(self, account_id: str, key_id: str) -> Key | None:
        account = self.accounts.get(account_id)
        removed = [key for key in account.keys if key.id == key_id] if account else []
        if not account or not removed:
            return None
        kept = tuple(key for key in account.keys if key.id != key_id)
        self.accounts[account_id] = replace(account, keys=kept)
        return removed[0]

    def key_owner(self, digest: str) -> KeyOwner | None:
        self._check()
        self.key_reads += 1
        for account in self.accounts.values():
            for key in account.keys:
                if key.digest == digest:
                    return KeyOwner(account.id, key.slot)
        return None

    def usage(self, subject: str, day: date) -> int:
        self._check()
        return self.used[subject, day]

    def add_usage(self, subject: str, day: date, requests: int) -> None:
        self.usage_writes += 1
        self._check()
        self.used[subject, day] += requests

    def close(self) -> None:
        self.closed = True
