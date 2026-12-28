"""Signed cookie values and API keys."""

import hashlib
import hmac
import json
import secrets
from base64 import urlsafe_b64decode, urlsafe_b64encode

KEY_PREFIX = "mew_"
TAG_LENGTH = 8


def _mac(secret: bytes, purpose: str, value: str) -> str:
    return hmac.new(secret, f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()


def sign(secret: bytes, purpose: str, content: dict[str, str], expires_at: float) -> str:
    """Readable but unforgeable text, valid only for its purpose and until it expires."""
    payload = json.dumps(content | {"exp": str(int(expires_at))}).encode()
    body = urlsafe_b64encode(payload).decode()
    return f"{body}.{_mac(secret, purpose, body)}"


def verify(secret: bytes, purpose: str, token: str, now: float) -> dict[str, str] | None:
    """Content of a signed text, or None if it is altered, expired or for another purpose."""
    body, _, mac = token.partition(".")
    if not hmac.compare_digest(mac.encode(), _mac(secret, purpose, body).encode()):
        return None
    content: dict[str, str] = json.loads(urlsafe_b64decode(body))
    return content if now < int(content["exp"]) else None


def new_key(secret: bytes) -> str:
    # The tag lets the API reject made-up keys without a database read.
    value = KEY_PREFIX + secrets.token_urlsafe(32)
    return value + _mac(secret, "key", value)[:TAG_LENGTH]


def is_genuine(secret: bytes, key: str) -> bool:
    value, tag = key[:-TAG_LENGTH], key[-TAG_LENGTH:]
    return hmac.compare_digest(tag.encode(), _mac(secret, "key", value)[:TAG_LENGTH].encode())


def digest(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()
