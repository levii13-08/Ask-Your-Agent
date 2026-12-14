"""Authenticate demo owners and keep their sessions on the server."""

import secrets
from collections.abc import Mapping
from dataclasses import dataclass
from time import monotonic


COOKIE_NAME = "crm_session"
SESSION_LIFETIME_SECONDS = 60 * 60


@dataclass(frozen=True)
class Owner:
    username: str
    password: str
    institute_id: str


class Sessions:
    def __init__(self, env: Mapping[str, str | None]):
        self.owners = {}
        for suffix, institute_id in (("A", "institute_a"), ("B", "institute_b")):
            username_key = f"DEMO_OWNER_{suffix}_USERNAME"
            password_key = f"DEMO_OWNER_{suffix}_PASSWORD"
            username = env.get(username_key)
            password = env.get(password_key)
            if not username or not username.strip() or not password or not password.strip():
                raise ValueError(f"Set {username_key} and {password_key}.")
            if username in self.owners:
                raise ValueError("The two demo owner usernames must be distinct.")
            self.owners[username] = Owner(username, password, institute_id)
        self.active: dict[str, tuple[str, float]] = {}

    def authenticate(self, username: str, password: str) -> Owner | None:
        owner = self.owners.get(username)
        expected = owner.password if owner else ""
        if secrets.compare_digest(password.encode("utf-8"), expected.encode("utf-8")):
            return owner
        return None

    def issue(self, owner: Owner) -> str:
        now = monotonic()
        self.active = {
            token: session for token, session in self.active.items() if session[1] > now
        }
        token = secrets.token_urlsafe(32)
        self.active[token] = (owner.institute_id, now + SESSION_LIFETIME_SECONDS)
        return token

    def institute_for(self, token: str | None) -> str | None:
        session = self.active.get(token) if token else None
        if session is None:
            return None
        institute_id, expires_at = session
        if monotonic() >= expires_at:
            self.revoke(token)
            return None
        return institute_id

    def revoke(self, token: str | None) -> None:
        if token:
            self.active.pop(token, None)
