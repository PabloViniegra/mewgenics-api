"""Configuration of the accounts, read from environment variables."""

import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

MIN_SECRET_LENGTH = 32


class SettingsError(Exception):
    """The configuration is incomplete or not safe to use."""


@dataclass(frozen=True)
class OAuthClient:
    id: str
    secret: str


@dataclass(frozen=True)
class Settings:
    public_url: str
    secret: bytes
    github: OAuthClient
    discord: OAuthClient
    google_project: str

    @property
    def secure_cookies(self) -> bool:
        return self.public_url.startswith("https://")


def _public_url(value: str) -> str:
    url = urlsplit(value)
    local = url.scheme == "http" and url.hostname == "localhost"
    if not url.hostname or not (url.scheme == "https" or local):
        raise SettingsError("MEWGENICS_PUBLIC_URL must use https, or http with localhost")
    if value.rstrip("/") != f"{url.scheme}://{url.netloc}":
        raise SettingsError("MEWGENICS_PUBLIC_URL must not have a path or parameters")
    return value.rstrip("/")


def load_settings(env: Mapping[str, str] = os.environ) -> Settings | None:
    """Settings of the accounts, or None when they are disabled."""
    enabled = env.get("MEWGENICS_ACCOUNTS", "false").lower()
    if enabled not in ("true", "false"):
        raise SettingsError("MEWGENICS_ACCOUNTS must be true or false")
    if enabled == "false":
        return None

    names = (
        "MEWGENICS_PUBLIC_URL",
        "MEWGENICS_SECRET",
        "MEWGENICS_GITHUB_CLIENT_ID",
        "MEWGENICS_GITHUB_CLIENT_SECRET",
        "MEWGENICS_DISCORD_CLIENT_ID",
        "MEWGENICS_DISCORD_CLIENT_SECRET",
        "GOOGLE_CLOUD_PROJECT",
    )
    if missing := [name for name in names if not env.get(name)]:
        raise SettingsError(f"Accounts are enabled but these are not set: {', '.join(missing)}")
    if len(env["MEWGENICS_SECRET"]) < MIN_SECRET_LENGTH:
        raise SettingsError(f"MEWGENICS_SECRET needs at least {MIN_SECRET_LENGTH} characters")
    return Settings(
        public_url=_public_url(env["MEWGENICS_PUBLIC_URL"]),
        secret=env["MEWGENICS_SECRET"].encode(),
        github=OAuthClient(
            env["MEWGENICS_GITHUB_CLIENT_ID"], env["MEWGENICS_GITHUB_CLIENT_SECRET"]
        ),
        discord=OAuthClient(
            env["MEWGENICS_DISCORD_CLIENT_ID"], env["MEWGENICS_DISCORD_CLIENT_SECRET"]
        ),
        google_project=env["GOOGLE_CLOUD_PROJECT"],
    )
