"""HTTP side of the accounts: sign-in, key management and the key check of the catalog."""

import logging
import secrets
from datetime import datetime
from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, StringConstraints

from mewgenics_api.accounts import oauth, tokens
from mewgenics_api.accounts.limits import Quota
from mewgenics_api.accounts.oauth import ProviderName, SignInFailed
from mewgenics_api.accounts.service import Accounts
from mewgenics_api.accounts.settings import OAuthClient
from mewgenics_api.accounts.store import Account, AccountMissing, Key, KeyLimitReached
from mewgenics_api.errors import ErrorResponse

# Firebase Hosting forwards only this cookie, so the session and the sign-in in progress share it.
COOKIE = "__session"
COOKIE_SEPARATOR = "~"
SIGN_IN_SECONDS = 600
SESSION_SECONDS = 7 * 86_400
# Page of the website that shows the account.
ACCOUNT_PAGE = "/account"

KEY_HEADER = "X-API-Key"
LIMIT_HEADERS = [
    "X-RateLimit-Limit",
    "X-RateLimit-Remaining",
    "X-RateLimit-Reset",
    "X-RateLimit-Daily-Limit",
    "X-RateLimit-Daily-Remaining",
    "Retry-After",
]

log = logging.getLogger(__name__)


class KeyInfo(BaseModel):
    id: str
    name: str
    hint: str
    created_at: datetime


class CreatedKey(KeyInfo):
    key: str


class AccountInfo(BaseModel):
    name: str
    created_at: datetime
    keys: list[KeyInfo]


class NewKey(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


def _accounts(request: Request) -> Accounts:
    accounts: Accounts = request.app.state.accounts
    return accounts


Service = Annotated[Accounts, Depends(_accounts)]


def _refuse_over(quota: Quota, message: str) -> None:
    if not quota.allowed:
        raise HTTPException(429, message, {"Retry-After": str(quota.reset)})


# Key check of the catalog


def require_key(
    request: Request,
    accounts: Service,
    key: Annotated[str | None, Depends(APIKeyHeader(name=KEY_HEADER, auto_error=False))],
) -> None:
    owner = accounts.owner(key) if key else None
    if owner is None:
        message = f"The {KEY_HEADER} header is {'not valid' if key else 'missing'}"
        raise HTTPException(401, message, {"WWW-Authenticate": "ApiKey"})

    minute = accounts.per_minute.spend(owner.subject)
    headers = {
        "X-RateLimit-Limit": str(minute.limit),
        "X-RateLimit-Remaining": str(minute.remaining),
        "X-RateLimit-Reset": str(minute.reset),
    }
    request.state.limit_headers = headers
    _refuse_over(minute, f"Limit of {minute.limit} requests per minute reached")

    day = accounts.per_day.spend(owner.subject)
    headers["X-RateLimit-Daily-Limit"] = str(day.limit)
    headers["X-RateLimit-Daily-Remaining"] = str(day.remaining)
    _refuse_over(day, f"Limit of {day.limit} requests per day reached")


KEY_ERRORS: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    429: {"model": ErrorResponse},
    503: {"model": ErrorResponse},
}


# Sign-in

router = APIRouter(prefix="/auth", tags=["account"])


def _client(accounts: Accounts, provider: ProviderName) -> OAuthClient:
    return accounts.settings.github if provider == "github" else accounts.settings.discord


def _callback_url(accounts: Accounts, provider: ProviderName) -> str:
    return f"{accounts.settings.public_url}/auth/{provider}/callback"


def _set_cookie(response: Response, accounts: Accounts, value: str, seconds: int) -> None:
    response.set_cookie(
        COOKIE,
        value,
        max_age=seconds,
        secure=accounts.settings.secure_cookies,
        httponly=True,
        samesite="lax",
    )


def _read_cookie(request: Request, accounts: Accounts, purpose: str) -> dict[str, str] | None:
    for token in request.cookies.get(COOKIE, "").split(COOKIE_SEPARATOR, 1):
        if content := tokens.verify(accounts.settings.secret, purpose, token, accounts.clock()):
            return content
    return None


@router.get("/{provider}/login", include_in_schema=False)
def login(request: Request, accounts: Service, provider: ProviderName) -> Response:
    state, verifier = secrets.token_urlsafe(32), oauth.new_verifier()
    url = oauth.authorize_url(
        provider, _client(accounts, provider), _callback_url(accounts, provider), state, verifier
    )
    response = RedirectResponse(url, 303)
    content = {"provider": provider, "state": state, "verifier": verifier}
    secret, now, seconds = accounts.settings.secret, accounts.clock(), SIGN_IN_SECONDS
    value = tokens.sign(secret, "sign-in", content, now + seconds)
    if session := _read_cookie(request, accounts, "session"):
        # An abandoned sign-in must not end the session, nor hide it from the logout.
        expires_at = int(session["exp"])
        value += COOKIE_SEPARATOR + tokens.sign(secret, "session", session, expires_at)
        seconds = max(seconds, int(expires_at - now))
    _set_cookie(response, accounts, value, seconds)
    return response


@router.get("/{provider}/callback", include_in_schema=False)
def callback(
    request: Request, accounts: Service, provider: ProviderName, code: str = "", state: str = ""
) -> Response:
    page = accounts.settings.public_url + ACCOUNT_PAGE
    failed = RedirectResponse(f"{page}?{urlencode({'error': 'sign_in_failed'})}", 303)

    started = _read_cookie(request, accounts, "sign-in")
    if (
        started is None
        or started["provider"] != provider
        or not secrets.compare_digest(started["state"].encode(), state.encode())
        or not code
    ):
        return failed
    if not accounts.sign_ins.acquire(blocking=False):
        log.warning("Sign-in refused: too many at once")
        return failed
    try:
        identity = oauth.identify(
            accounts.http,
            provider,
            _client(accounts, provider),
            _callback_url(accounts, provider),
            code,
            started["verifier"],
        )
    except SignInFailed as error:
        log.warning("Sign-in failed: %s", error)
        return failed
    finally:
        accounts.sign_ins.release()

    account = accounts.store.save_login(identity.account_id, identity.name, accounts.now())
    response = RedirectResponse(page, 303)
    content = {"account": account.id, "session": account.session}
    expires_at = accounts.clock() + SESSION_SECONDS
    value = tokens.sign(accounts.settings.secret, "session", content, expires_at)
    _set_cookie(response, accounts, value, SESSION_SECONDS)
    return response


# Account management


def _signed_in(request: Request, accounts: Service) -> Account | None:
    cookie = _read_cookie(request, accounts, "session")
    if cookie is None:
        return None
    # Cookies from before sessions had a value belong to accounts without one.
    account_id, session = cookie["account"], cookie.get("session", "")
    # Counted per session, so that an ended one cannot use up the requests of the owner.
    quota = accounts.account_requests.spend(f"{account_id}:{session}")
    _refuse_over(quota, "Too many requests")
    account = accounts.store.account(account_id)
    return account if account and account.session == session else None


SignedIn = Annotated[Account | None, Depends(_signed_in)]


def _current_account(response: Response, account: SignedIn) -> Account:
    response.headers["Cache-Control"] = "no-store"
    if account:
        return account
    raise HTTPException(401, "Sign in first", {"WWW-Authenticate": "Cookie"})


def _own_website(request: Request, accounts: Service) -> None:
    if request.headers.get("Origin") != accounts.settings.public_url:
        raise HTTPException(403, "This request must come from the website")


CurrentAccount = Annotated[Account, Depends(_current_account)]
FROM_WEBSITE = [Depends(_own_website)]


def _allow_change(accounts: Service, account: CurrentAccount) -> None:
    _refuse_over(accounts.changes.spend(account.id), "Too many changes, try again later")


ACCOUNT_ERRORS: dict[int | str, dict[str, object]] = {
    status: {"model": ErrorResponse} for status in (401, 403, 429, 503)
}


def _key_info(key: Key) -> KeyInfo:
    return KeyInfo(id=key.id, name=key.name, hint=key.hint, created_at=key.created_at)


def _signed_out(accounts: Accounts) -> Response:
    response = Response(status_code=204)
    response.delete_cookie(
        COOKIE,
        secure=accounts.settings.secure_cookies,
        httponly=True,
        samesite="lax",
    )
    return response


@router.post(
    "/logout",
    status_code=204,
    responses={status: {"model": ErrorResponse} for status in (403, 429, 503)},
    dependencies=FROM_WEBSITE,
)
def logout(accounts: Service, account: SignedIn) -> Response:
    """Sign out of every browser."""
    if account:
        accounts.store.end_sessions(account.id)
    return _signed_out(accounts)


@router.get("/account", responses=ACCOUNT_ERRORS)
def get_account(account: CurrentAccount) -> AccountInfo:
    """Your account and its keys."""
    return AccountInfo(
        name=account.name,
        created_at=account.created_at,
        keys=[_key_info(key) for key in account.keys],
    )


@router.delete(
    "/account",
    status_code=204,
    responses=ACCOUNT_ERRORS,
    dependencies=[*FROM_WEBSITE, Depends(_allow_change)],
)
def delete_account(accounts: Service, account: CurrentAccount) -> Response:
    """Delete your account and revoke its keys."""
    accounts.delete_account(account.id)
    return _signed_out(accounts)


@router.post(
    "/keys",
    status_code=201,
    max_body_size=1024,
    responses=ACCOUNT_ERRORS | {409: {"model": ErrorResponse}, 413: {"model": ErrorResponse}},
    dependencies=[*FROM_WEBSITE, Depends(_allow_change)],
)
def create_key(accounts: Service, account: CurrentAccount, new: NewKey) -> CreatedKey:
    """Create an API key. This is the only response that contains it."""
    try:
        key, stored = accounts.create_key(account.id, new.name)
    except KeyLimitReached:
        raise HTTPException(409, "You already have the maximum number of keys") from None
    except AccountMissing:
        raise HTTPException(401, "Sign in first", {"WWW-Authenticate": "Cookie"}) from None
    return CreatedKey(key=key, **_key_info(stored).model_dump())


@router.delete(
    "/keys/{key_id}",
    status_code=204,
    responses=ACCOUNT_ERRORS | {404: {"model": ErrorResponse}},
    dependencies=[*FROM_WEBSITE, Depends(_allow_change)],
)
def revoke_key(accounts: Service, account: CurrentAccount, key_id: str) -> None:
    """Revoke one of your keys."""
    if not accounts.revoke_key(account.id, key_id):
        raise HTTPException(404, f"You have no key with id '{key_id}'")
