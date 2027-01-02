import asyncio
import hashlib
import json
from base64 import urlsafe_b64encode
from collections.abc import AsyncIterator, Callable
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import httpx2
import pytest
from fastapi.testclient import TestClient
from memory_store import MemoryStore

from mewgenics_api.accounts import tokens
from mewgenics_api.accounts.limits import SAVE_EVERY, DailyLimiter
from mewgenics_api.accounts.service import (
    KEY_CHANGES_PER_HOUR,
    OWNER_CACHE_SECONDS,
    REQUESTS_PER_DAY,
    REQUESTS_PER_MINUTE,
    SIGN_INS_AT_ONCE,
    Accounts,
)
from mewgenics_api.accounts.settings import OAuthClient, Settings, SettingsError, load_settings
from mewgenics_api.accounts.store import Account, KeyOwner, StoreUnavailable
from mewgenics_api.app import create_app

SITE = "https://mewgenics.example"
SECRET = b"a secret that only the tests use"
ORIGIN = {"Origin": SITE}
START = datetime(2026, 5, 1, 12, tzinfo=UTC).timestamp()
ENV = {
    "MEWGENICS_ACCOUNTS": "true",
    "MEWGENICS_PUBLIC_URL": SITE,
    "MEWGENICS_SECRET": SECRET.decode(),
    "MEWGENICS_GITHUB_CLIENT_ID": "gh-id",
    "MEWGENICS_GITHUB_CLIENT_SECRET": "gh-secret",
    "MEWGENICS_DISCORD_CLIENT_ID": "dc-id",
    "MEWGENICS_DISCORD_CLIENT_SECRET": "dc-secret",
    "GOOGLE_CLOUD_PROJECT": "test",
}


class Clock:
    def __init__(self) -> None:
        self.time = START

    def __call__(self) -> float:
        return self.time


class Providers:
    """Answers of GitHub and Discord. Any code works except "bad"."""

    def __init__(self) -> None:
        self.forms: list[dict[str, list[str]]] = []
        self.github_user: object = {"id": 7, "login": "tom", "email": "tom@example.com"}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url in (
            "https://github.com/login/oauth/access_token",
            "https://discord.com/api/v10/oauth2/token",
        ):
            form = parse_qs(request.content.decode())
            self.forms.append(form)
            if form["code"] == ["bad"]:
                # GitHub reports a wrong code with status 200.
                return httpx.Response(200, json={"error": "bad_verification_code"})
            return httpx.Response(200, json={"access_token": "token", "token_type": "bearer"})
        assert request.headers["Authorization"] == "Bearer token"
        if url == "https://api.github.com/user":
            return httpx.Response(200, json=self.github_user)
        assert url == "https://discord.com/api/v10/users/@me"
        return httpx.Response(200, json={"id": "7", "username": "ann", "global_name": "Ann"})


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def providers() -> Providers:
    return Providers()


@pytest.fixture
def accounts(clock: Clock, store: MemoryStore, providers: Providers) -> Accounts:
    settings = Settings(
        SITE, SECRET, OAuthClient("gh-id", "gh-secret"), OAuthClient("dc-id", "dc-secret"), "test"
    )
    http = httpx.Client(transport=httpx.MockTransport(providers))
    return Accounts(settings, store, http, clock)


@pytest.fixture
def browser(database: Path, accounts: Accounts) -> Callable[[], TestClient]:
    app = create_app(database, accounts)
    return lambda: TestClient(app, base_url=SITE, follow_redirects=False)


@pytest.fixture
def client(browser: Callable[[], TestClient]) -> TestClient:
    return browser()


def sign_in(client: TestClient, provider: str = "github", code: str = "good") -> httpx2.Response:
    location = client.get(f"/auth/{provider}/login").headers["location"]
    state = parse_qs(urlsplit(location).query)["state"][0]
    params = {"code": code, "state": state}
    response: httpx2.Response = client.get(f"/auth/{provider}/callback", params=params)
    return response


def create_key(client: TestClient, name: str = "bot") -> dict[str, str]:
    response = client.post("/auth/keys", json={"name": name}, headers=ORIGIN)
    assert response.status_code == 201, response.text
    created: dict[str, str] = response.json()
    return created


def call(client: TestClient, key: str, path: str = "/v1") -> httpx2.Response:
    response: httpx2.Response = client.get(path, headers={"X-API-Key": key})
    return response


# Sign-in


@pytest.mark.parametrize(
    ("provider", "account_id", "name"),
    [("github", "github:7", "tom"), ("discord", "discord:7", "Ann")],
)
def test_sign_in(
    client: TestClient,
    store: MemoryStore,
    providers: Providers,
    provider: str,
    account_id: str,
    name: str,
) -> None:
    login = client.get(f"/auth/{provider}/login")
    query = parse_qs(urlsplit(login.headers["location"]).query)
    assert query["redirect_uri"] == [f"{SITE}/auth/{provider}/callback"]
    assert query["code_challenge_method"] == ["S256"]
    assert query.get("scope") == (["identify"] if provider == "discord" else None)

    done = client.get(
        f"/auth/{provider}/callback", params={"code": "good", "state": query["state"][0]}
    )
    assert done.status_code == 303
    assert done.headers["location"] == f"{SITE}/account"
    cookie = done.headers["set-cookie"]
    assert cookie.startswith("__session=")
    assert all(flag in cookie for flag in ("HttpOnly", "Secure", "SameSite=lax"))

    form = providers.forms[0]
    challenge = hashlib.sha256(form["code_verifier"][0].encode()).digest()
    assert query["code_challenge"] == [urlsafe_b64encode(challenge).decode().rstrip("=")]
    assert form["redirect_uri"] == query["redirect_uri"]
    assert client.get("/auth/account").json()["name"] == name
    assert "example.com" not in repr(store.accounts[account_id])


def test_sign_in_needs_the_state_of_the_same_browser(
    browser: Callable[[], TestClient], store: MemoryStore, providers: Providers
) -> None:
    attacker, victim = browser(), browser()
    location = attacker.get("/auth/github/login").headers["location"]
    state = parse_qs(urlsplit(location).query)["state"][0]
    victim.get("/auth/github/login")
    for params in ({"code": "good", "state": state}, {"code": "good"}):
        response = victim.get("/auth/github/callback", params=params)
        assert response.headers["location"] == f"{SITE}/account?error=sign_in_failed"
    assert not store.accounts and not providers.forms


def test_sign_in_started_with_one_provider_does_not_finish_with_the_other(
    client: TestClient, store: MemoryStore
) -> None:
    location = client.get("/auth/github/login").headers["location"]
    state = parse_qs(urlsplit(location).query)["state"][0]
    response = client.get("/auth/discord/callback", params={"code": "good", "state": state})
    assert "error=" in response.headers["location"]
    assert not store.accounts


def test_failed_sign_in(
    client: TestClient, clock: Clock, store: MemoryStore, providers: Providers
) -> None:
    assert "error=" in sign_in(client, code="bad").headers["location"]
    assert "error=" in sign_in(client, code="").headers["location"]
    providers.github_user = {"message": "Bad credentials"}
    assert "error=" in sign_in(client).headers["location"]

    location = client.get("/auth/github/login").headers["location"]
    state = parse_qs(urlsplit(location).query)["state"][0]
    clock.time += 601
    late = client.get("/auth/github/callback", params={"code": "good", "state": state})
    assert "error=" in late.headers["location"]
    assert not store.accounts
    assert client.get("/auth/gitlab/login").status_code == 422


def test_sign_ins_at_once_are_limited(client: TestClient, accounts: Accounts) -> None:
    for _ in range(SIGN_INS_AT_ONCE + 1):
        assert "error=" in sign_in(client, code="bad").headers["location"]
    for _ in range(SIGN_INS_AT_ONCE):
        assert accounts.sign_ins.acquire(blocking=False)
    assert "error=" in sign_in(client).headers["location"]
    accounts.sign_ins.release()
    assert sign_in(client).headers["location"] == f"{SITE}/account"


def test_session_expires_and_cannot_be_forged(client: TestClient, clock: Clock) -> None:
    assert client.get("/auth/account").status_code == 401
    sign_in(client)
    assert client.get("/auth/account").headers["cache-control"] == "no-store"
    session = client.cookies["__session"]

    client.cookies.clear()
    for forged in (session[:-1] + ("0" if session[-1] != "0" else "1"), "x", "a.b", "é"):
        cookie = {b"Cookie": f"__session={forged}".encode()}
        assert client.get("/auth/account", headers=cookie).status_code == 401

    # The cookie of an unfinished sign-in has the right signature but another purpose.
    client.get("/auth/github/login")
    assert client.get("/auth/account").status_code == 401

    sign_in(client)
    clock.time += 7 * 86_400
    assert client.get("/auth/account").status_code == 401


def test_logout(client: TestClient) -> None:
    sign_in(client)
    assert client.post("/auth/logout").status_code == 403
    logged_out = client.post("/auth/logout", headers=ORIGIN)
    assert logged_out.status_code == 204
    cookie = logged_out.headers["set-cookie"]
    assert all(flag in cookie for flag in ("HttpOnly", "Secure", "SameSite=lax"))
    assert client.get("/auth/account").status_code == 401
    assert client.post("/auth/logout", headers=ORIGIN).status_code == 204


def test_logout_ends_every_session(browser: Callable[[], TestClient], store: MemoryStore) -> None:
    client, other = browser(), browser()
    sign_in(client)
    sign_in(other)
    old = {"Cookie": f"__session={client.cookies['__session']}"}

    store.down = True
    assert client.post("/auth/logout", headers=ORIGIN).status_code == 503
    store.down = False
    assert client.get("/auth/account").status_code == 200

    assert client.post("/auth/logout", headers=ORIGIN).status_code == 204
    assert other.get("/auth/account").status_code == 401
    sign_in(client)
    # An ended session cannot end the new one.
    assert browser().post("/auth/logout", headers=ORIGIN | old).status_code == 204
    assert client.get("/auth/account").status_code == 200

    client.delete("/auth/account", headers=ORIGIN)
    sign_in(client)
    assert browser().get("/auth/account", headers=old).status_code == 401


def test_an_abandoned_sign_in_keeps_the_session(client: TestClient, clock: Clock) -> None:
    sign_in(client)
    clock.time += 86_400
    started = client.get("/auth/github/login")
    assert f"Max-Age={6 * 86_400};" in started.headers["set-cookie"]
    assert client.get("/auth/account").status_code == 200

    client.get("/auth/github/callback", params={"error": "access_denied"})
    clock.time += 601
    assert client.get("/auth/account").status_code == 200
    client.get("/auth/discord/login")
    assert client.get("/auth/account").json()["name"] == "tom"

    # Starting a sign-in does not make the session last longer.
    clock.time += 6 * 86_400 - 601
    assert client.get("/auth/account").status_code == 401


def test_a_sign_in_has_its_full_time_when_the_session_is_about_to_expire(
    client: TestClient, clock: Clock
) -> None:
    sign_in(client)
    clock.time += 7 * 86_400 - 30
    started = client.get("/auth/github/login")
    assert "Max-Age=600;" in started.headers["set-cookie"]


def test_a_sign_in_replaces_the_session_it_started_with(client: TestClient) -> None:
    sign_in(client)
    sign_in(client, "discord")
    assert client.get("/auth/account").json()["name"] == "Ann"


def test_logout_during_a_sign_in_ends_every_session(browser: Callable[[], TestClient]) -> None:
    client, other = browser(), browser()
    sign_in(client)
    sign_in(other)
    client.get("/auth/github/login")
    assert client.post("/auth/logout", headers=ORIGIN).status_code == 204
    assert client.get("/auth/account").status_code == 401
    assert other.get("/auth/account").status_code == 401


def test_sessions_from_before_they_had_a_value(
    client: TestClient, store: MemoryStore, clock: Clock
) -> None:
    store.accounts["github:7"] = Account("github:7", "tom", datetime.fromtimestamp(START, UTC))
    cookie = tokens.sign(SECRET, "session", {"account": "github:7"}, clock() + 60)
    headers = ORIGIN | {"Cookie": f"__session={cookie}"}
    assert client.get("/auth/account", headers=headers).status_code == 200
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/auth/account", headers=headers).status_code == 401


# Keys


def test_key_is_shown_once_and_stored_hashed(client: TestClient, store: MemoryStore) -> None:
    sign_in(client)
    created = create_key(client, "  my bot ")
    key = created.pop("key")
    assert created["name"] == "my bot"
    assert key.startswith("mew_") and key.endswith(created["hint"])
    assert client.get("/auth/account").json()["keys"] == [created]
    assert key not in repr(store.accounts)
    assert store.accounts["github:7"].keys[0].digest == tokens.digest(key)


def test_key_body_limit(client: TestClient) -> None:
    headers = ORIGIN | {"Content-Type": "application/json"}
    body = b'{"name":"bot"}'.ljust(1024)
    response = client.post("/auth/keys", headers=headers, content=body + b" ")
    assert response.status_code == 413
    assert response.json()["error"]["details"] == []
    assert response.headers["Cache-Control"] == "no-store"
    sign_in(client)
    assert client.post("/auth/keys", headers=headers, content=body).status_code == 201


def test_key_body_limit_counts_chunks(database: Path, accounts: Accounts) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        yield b'{"name":"bot"}'.ljust(512)
        yield b" " * 513
        pytest.fail("The API kept reading after the body exceeded the limit")

    async def send() -> httpx.Response:
        # TestClient joins the chunks before the application sees them.
        transport = httpx.ASGITransport(app=create_app(database, accounts))
        async with httpx.AsyncClient(transport=transport, base_url=SITE) as client:
            headers = ORIGIN | {"Content-Type": "application/json"}
            return await client.post("/auth/keys", headers=headers, content=chunks())

    response = asyncio.run(send())
    assert "content-length" not in response.request.headers
    assert response.status_code == 413
    assert response.json()["error"]["details"] == []
    assert response.headers["Cache-Control"] == "no-store"


def test_key_limits_and_names(client: TestClient) -> None:
    sign_in(client)
    for body in ({}, {"name": " "}, {"name": "x" * 51}, {"name": "a", "slot": 1}):
        assert client.post("/auth/keys", json=body, headers=ORIGIN).status_code == 422
    for _ in range(3):
        create_key(client)
    response = client.post("/auth/keys", json={"name": "fourth"}, headers=ORIGIN)
    assert (response.status_code, response.json()["error"]["code"]) == (409, "conflict")


def test_changes_need_a_session_and_the_origin_of_the_website(client: TestClient) -> None:
    changes = [("POST", "/auth/keys"), ("DELETE", "/auth/keys/x"), ("DELETE", "/auth/account")]
    for method, path in changes:
        body = {"name": "bot"} if method == "POST" else None
        assert client.request(method, path, json=body, headers=ORIGIN).status_code == 401
    sign_in(client)
    for method, path in changes:
        body = {"name": "bot"} if method == "POST" else None
        for headers in ({}, {"Origin": "https://evil.example"}, {"Origin": "null"}):
            assert client.request(method, path, json=body, headers=headers).status_code == 403
    assert client.get("/auth/account").json()["keys"] == []


def test_only_the_owner_revokes_a_key(browser: Callable[[], TestClient]) -> None:
    tom, ann = browser(), browser()
    sign_in(tom)
    sign_in(ann, "discord")
    key = create_key(tom)
    assert ann.delete(f"/auth/keys/{key['id']}", headers=ORIGIN).status_code == 404
    assert call(ann, key["key"]).status_code == 200
    assert tom.delete(f"/auth/keys/{key['id']}", headers=ORIGIN).status_code == 204
    assert call(tom, key["key"]).status_code == 401
    assert tom.delete(f"/auth/keys/{key['id']}", headers=ORIGIN).status_code == 404


def test_deleting_the_account_revokes_its_keys_and_sessions(
    browser: Callable[[], TestClient], store: MemoryStore
) -> None:
    client, other = browser(), browser()
    sign_in(client)
    sign_in(other)
    key = create_key(client)["key"]
    assert call(client, key).status_code == 200
    assert client.delete("/auth/account", headers=ORIGIN).status_code == 204
    assert call(client, key).status_code == 401
    assert client.get("/auth/account").status_code == 401
    assert other.get("/auth/account").status_code == 401
    assert not store.accounts


def test_changes_are_limited(client: TestClient, clock: Clock) -> None:
    sign_in(client)
    for _ in range(KEY_CHANGES_PER_HOUR):
        client.delete("/auth/keys/x", headers=ORIGIN)
    response = client.delete("/auth/keys/x", headers=ORIGIN)
    assert (response.status_code, response.headers["retry-after"]) == (429, "3600")
    clock.time += 3600
    assert client.delete("/auth/keys/x", headers=ORIGIN).status_code == 404


def test_account_requests_are_limited(client: TestClient) -> None:
    sign_in(client)
    codes = [client.get("/auth/account").status_code for _ in range(REQUESTS_PER_MINUTE + 1)]
    assert codes == [200] * REQUESTS_PER_MINUTE + [429]


def test_an_ended_session_does_not_use_up_the_requests_of_the_owner(
    browser: Callable[[], TestClient],
) -> None:
    client, other = browser(), browser()
    sign_in(client)
    sign_in(other)
    client.post("/auth/logout", headers=ORIGIN)
    sign_in(client)
    codes = {other.get("/auth/account").status_code for _ in range(REQUESTS_PER_MINUTE + 1)}
    assert codes == {401, 429}
    assert client.get("/auth/account").status_code == 200
    assert client.post("/auth/logout", headers=ORIGIN).status_code == 204


# Key check of the catalog


def test_catalog_needs_a_key(client: TestClient, store: MemoryStore, clock: Clock) -> None:
    for path in ("/v1", "/v1/items", "/v1/items/x", "/v1/items?bad=1"):
        response = client.get(path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "unauthorized"
        assert "www-authenticate" in response.headers
    for path in ("/health", "/docs", "/openapi.json"):
        assert client.get(path).status_code == 200

    for made_up in ("x", "mew_" + "a" * 51, "é"):
        headers = {b"X-API-Key": made_up.encode()}
        assert client.get("/v1", headers=headers).status_code == 401
    assert store.key_reads == 0

    revoked = tokens.new_key(SECRET)
    assert [call(client, revoked).status_code for _ in range(3)] == [401] * 3
    assert store.key_reads == 1


def test_key_lookups_are_cached_for_a_while(
    client: TestClient, store: MemoryStore, clock: Clock
) -> None:
    sign_in(client)
    key = create_key(client)["key"]
    call(client, key)
    clock.time += OWNER_CACHE_SECONDS - 1
    call(client, key)
    assert store.key_reads == 1
    clock.time += 1
    call(client, key)
    assert store.key_reads == 2


def test_a_key_revoked_while_it_is_read_is_not_cached(
    accounts: Accounts, store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    store.save_login("github:7", "tom", accounts.now())
    read = store.key_owner
    changes: list[Callable[[str], object]] = [
        lambda key_id: accounts.revoke_key("github:7", key_id),
        lambda _: accounts.delete_account("github:7"),
    ]
    for change in changes:
        key, stored = accounts.create_key("github:7", "bot")

        def read_then_change(
            digest: str, change: Callable[[str], object] = change, key_id: str = stored.id
        ) -> KeyOwner | None:
            owner = read(digest)
            change(key_id)
            return owner

        monkeypatch.setattr(store, "key_owner", read_then_change)
        accounts.owner(key)
        monkeypatch.setattr(store, "key_owner", read)
        assert accounts.owner(key) is None


def test_a_change_whose_answer_is_lost_still_clears_the_cache(
    accounts: Accounts, store: MemoryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    remove_key, delete_account = store.remove_key, store.delete_account

    def lose_removal(account_id: str, key_id: str) -> None:
        remove_key(account_id, key_id)
        raise StoreUnavailable

    def lose_deletion(account_id: str) -> None:
        delete_account(account_id)
        raise StoreUnavailable

    monkeypatch.setattr(store, "remove_key", lose_removal)
    monkeypatch.setattr(store, "delete_account", lose_deletion)
    store.save_login("github:7", "tom", accounts.now())

    key, stored = accounts.create_key("github:7", "bot")
    assert accounts.owner(key)
    with pytest.raises(StoreUnavailable):
        accounts.revoke_key("github:7", stored.id)
    assert accounts.owner(key) is None

    key, _ = accounts.create_key("github:7", "bot")
    assert accounts.owner(key)
    with pytest.raises(StoreUnavailable):
        accounts.delete_account("github:7")
    assert accounts.owner(key) is None


def test_limit_per_minute(client: TestClient, clock: Clock) -> None:
    sign_in(client)
    key, other = create_key(client)["key"], create_key(client)["key"]
    first = call(client, key, "/v1/items?bad=1")
    assert first.status_code == 422
    assert first.headers["x-ratelimit-limit"] == "60"
    assert first.headers["x-ratelimit-remaining"] == "59"
    assert first.headers["x-ratelimit-reset"] == "60"
    assert first.headers["x-ratelimit-daily-remaining"] == str(REQUESTS_PER_DAY - 1)
    for _ in range(REQUESTS_PER_MINUTE - 1):
        assert call(client, key).status_code == 200

    clock.time += 20
    refused = call(client, key)
    assert (refused.status_code, refused.headers["retry-after"]) == (429, "40")
    assert refused.json()["error"]["code"] == "too_many_requests"
    assert call(client, other).status_code == 200
    clock.time += 40
    assert call(client, key).status_code == 200


def test_limit_per_day_survives_new_keys_and_accounts(
    client: TestClient, store: MemoryStore, clock: Clock
) -> None:
    sign_in(client)
    created = create_key(client)
    store.used["github:7:1", date(2026, 5, 1)] = REQUESTS_PER_DAY - 1
    assert call(client, created["key"]).status_code == 200
    refused = call(client, created["key"])
    assert (refused.status_code, refused.headers["retry-after"]) == (429, str(12 * 3600))

    client.delete(f"/auth/keys/{created['id']}", headers=ORIGIN)
    assert call(client, create_key(client)["key"]).status_code == 429
    client.delete("/auth/account", headers=ORIGIN)
    sign_in(client)
    key = create_key(client)["key"]
    assert call(client, key).status_code == 429
    clock.time += 12 * 3600
    assert call(client, key).status_code == 200


def test_usage_is_saved_in_batches_and_on_shutdown(
    database: Path, accounts: Accounts, store: MemoryStore
) -> None:
    saved = ("github:7:1", date(2026, 5, 1))
    with TestClient(
        create_app(database, accounts), base_url=SITE, follow_redirects=False
    ) as client:
        sign_in(client)
        key = create_key(client)["key"]
        for _ in range(SAVE_EVERY - 1):
            call(client, key)
        assert store.used[saved] == 0
        call(client, key)
        assert store.used[saved] == SAVE_EVERY
        call(client, key)
    assert store.used[saved] == SAVE_EVERY + 1
    assert store.closed


def test_usage_is_kept_when_the_database_fails(store: MemoryStore, clock: Clock) -> None:
    limiter = DailyLimiter(REQUESTS_PER_DAY, clock, store)
    limiter.spend("a")
    store.down = True
    for _ in range(SAVE_EVERY):
        assert limiter.spend("a").allowed
    store.down = False
    limiter.save_all()
    assert store.used["a", date(2026, 5, 1)] == SAVE_EVERY + 1

    # Requests of a finished day are not charged to the next one.
    limiter.spend("a")
    clock.time += 86_400
    limiter.save_all()
    assert limiter.spend("a").remaining == REQUESTS_PER_DAY - 1
    assert store.used["a", date(2026, 5, 2)] == 0


def test_a_failed_save_is_not_retried_on_every_request(store: MemoryStore, clock: Clock) -> None:
    limiter = DailyLimiter(REQUESTS_PER_DAY, clock, store)
    limiter.spend("a")
    store.down = True
    for _ in range(3 * SAVE_EVERY - 1):
        limiter.spend("a")
    assert store.usage_writes == 3
    store.down = False
    limiter.save_all()
    assert store.used["a", date(2026, 5, 1)] == 3 * SAVE_EVERY


def test_database_failure_is_reported(client: TestClient, store: MemoryStore) -> None:
    sign_in(client)
    key = create_key(client)["key"]
    store.down = True
    response = call(client, key)
    assert (response.status_code, response.json()["error"]["code"]) == (503, "service_unavailable")
    assert client.get("/auth/account").status_code == 503


def test_browsers_may_send_the_key_and_read_the_limits(client: TestClient) -> None:
    preflight = client.options(
        "/v1/items",
        headers={
            "Origin": "https://fan.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-api-key",
        },
    )
    assert preflight.status_code == 200
    refused = client.get("/v1", headers={"Origin": "https://fan.example"})
    assert refused.headers["access-control-allow-origin"] == "*"
    assert "X-RateLimit-Remaining" in refused.headers["access-control-expose-headers"]
    assert "access-control-allow-credentials" not in refused.headers


# Configuration


def test_accounts_are_off_by_default(database: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MEWGENICS_ACCOUNTS", raising=False)
    client = TestClient(create_app(database))
    assert client.get("/v1").status_code == 200
    assert client.get("/auth/account").status_code == 404
    assert "securitySchemes" not in json.dumps(client.get("/openapi.json").json())


def test_settings() -> None:
    assert load_settings({}) is None
    settings = load_settings(ENV)
    assert settings is not None and settings.secure_cookies
    local = load_settings(ENV | {"MEWGENICS_PUBLIC_URL": "http://localhost:8000/"})
    assert local is not None and not local.secure_cookies
    assert local.public_url == "http://localhost:8000"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"MEWGENICS_ACCOUNTS": "yes"}, "true or false"),
        ({"MEWGENICS_SECRET": "", "GOOGLE_CLOUD_PROJECT": ""}, "MEWGENICS_SECRET, GOOGLE"),
        ({"MEWGENICS_SECRET": "short"}, "at least 32"),
        ({"MEWGENICS_PUBLIC_URL": "http://mewgenics.example"}, "https"),
        ({"MEWGENICS_PUBLIC_URL": "mewgenics.example"}, "https"),
        ({"MEWGENICS_PUBLIC_URL": f"{SITE}/api"}, "path"),
    ],
)
def test_unsafe_settings_stop_the_start(change: dict[str, str], message: str) -> None:
    with pytest.raises(SettingsError, match=message):
        load_settings(ENV | change)
