"""Sign-in with GitHub and Discord: OAuth 2 authorization code flow with PKCE."""

import hashlib
import secrets
from base64 import urlsafe_b64encode
from dataclasses import dataclass
from typing import Annotated, Literal
from urllib.parse import urlencode

import httpx
from pydantic import BaseModel, Field, ValidationError

from mewgenics_api.accounts.settings import OAuthClient

type ProviderName = Literal["github", "discord"]


class SignInFailed(Exception):
    """The provider did not confirm who the user is."""


class _Token(BaseModel):
    access_token: str


class _GitHubUser(BaseModel):
    id: int
    login: str

    @property
    def display_name(self) -> str:
        return self.login


class _DiscordUser(BaseModel):
    id: Annotated[str, Field(pattern=r"^\d+$")]
    username: str
    global_name: str | None = None

    @property
    def display_name(self) -> str:
        return self.global_name or self.username


@dataclass(frozen=True)
class Provider:
    authorize_url: str
    token_url: str
    user_url: str
    scope: str | None
    user: type[_GitHubUser] | type[_DiscordUser]


PROVIDERS: dict[ProviderName, Provider] = {
    "github": Provider(
        "https://github.com/login/oauth/authorize",
        "https://github.com/login/oauth/access_token",
        "https://api.github.com/user",
        None,
        _GitHubUser,
    ),
    "discord": Provider(
        "https://discord.com/oauth2/authorize",
        "https://discord.com/api/v10/oauth2/token",
        "https://discord.com/api/v10/users/@me",
        "identify",
        _DiscordUser,
    ),
}


@dataclass(frozen=True)
class Identity:
    account_id: str
    name: str


def new_verifier() -> str:
    return secrets.token_urlsafe(32)


def authorize_url(
    provider: ProviderName, client: OAuthClient, redirect_uri: str, state: str, verifier: str
) -> str:
    challenge = urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query = {
        "response_type": "code",
        "client_id": client.id,
        "redirect_uri": redirect_uri,
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    if scope := PROVIDERS[provider].scope:
        query["scope"] = scope
    return f"{PROVIDERS[provider].authorize_url}?{urlencode(query)}"


def identify(
    http: httpx.Client,
    provider: ProviderName,
    client: OAuthClient,
    redirect_uri: str,
    code: str,
    verifier: str,
) -> Identity:
    """Exchange the code for the identity of the user. The access token is not kept."""
    urls = PROVIDERS[provider]
    form = {
        "grant_type": "authorization_code",
        "client_id": client.id,
        "client_secret": client.secret,
        "redirect_uri": redirect_uri,
        "code": code,
        "code_verifier": verifier,
    }
    try:
        answer = http.post(urls.token_url, data=form, headers={"Accept": "application/json"})
        token = _Token.model_validate_json(answer.raise_for_status().content).access_token
        answer = http.get(urls.user_url, headers={"Authorization": f"Bearer {token}"})
        user = urls.user.model_validate_json(answer.raise_for_status().content)
    except (httpx.HTTPError, ValidationError) as error:
        # Only the type: the message of a validation error quotes the provider's answer.
        raise SignInFailed(f"{provider}: {type(error).__name__}") from None
    return Identity(f"{provider}:{user.id}", user.display_name)
