import hashlib
import hmac
import secrets
import time


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 200_000)
    return f"{salt.hex()}${digest.hex()}"


def verify_pin(pin: str, stored: str) -> bool:
    try:
        salt_hex, expected_hex = stored.split("$", 1)
        digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt_hex), 200_000)
        return hmac.compare_digest(digest.hex(), expected_hex)
    except (ValueError, TypeError):
        return False


class SessionManager:
    def __init__(self, lifetime_seconds: int = 28_800):
        self.lifetime_seconds = lifetime_seconds
        self.sessions = {}

    def create(self) -> str:
        token = secrets.token_urlsafe(32)
        self.sessions[token] = time.time() + self.lifetime_seconds
        return token

    def valid(self, token: str | None) -> bool:
        if not token:
            return False
        expiry = self.sessions.get(token)
        if expiry is None:
            return False
        if expiry < time.time():
            self.sessions.pop(token, None)
            return False
        return True

    def revoke(self, token: str | None) -> None:
        if token:
            self.sessions.pop(token, None)


def is_loopback(host: str | None) -> bool:
    return host in {"127.0.0.1", "::1", "testclient"}
