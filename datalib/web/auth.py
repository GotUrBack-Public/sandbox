"""Access control for the web interface: one shared login code per server run.

Whoever starts the server sees the code in the terminal and passes it on to
colleagues. A correct code plus a display name opens a session, which is kept
in a cookie. Failed attempts are rate limited per client address, so the code
cannot be guessed by trying many values.
"""

from __future__ import annotations

import hmac
import secrets
import threading
import time
from dataclasses import dataclass, field

# Characters that cannot be confused with each other when read aloud or typed
# (no 0/O, 1/I/L).
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_LENGTH = 8


def generate_code() -> str:
    """Return a new random login code such as ``K7P2Q9XM``."""
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def normalize_code(value: str) -> str:
    """Make user input comparable: ignore case, spaces and dashes."""
    return "".join(ch for ch in value.upper() if ch.isalnum())


def format_code(code: str) -> str:
    """Return the code in an easily readable form such as ``K7P2-Q9XM``."""
    return f"{code[:4]}-{code[4:]}" if len(code) == CODE_LENGTH else code


class TooManyAttempts(Exception):
    """The client must wait before trying another code."""

    def __init__(self, retry_after: int) -> None:
        super().__init__(f"too many failed attempts, retry in {retry_after} s")
        self.retry_after = retry_after


@dataclass
class Session:
    token: str
    name: str
    address: str
    created: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)


class AccessControl:
    """Holds the login code, active sessions and failed-attempt counters."""

    def __init__(
        self,
        code: str | None = None,
        *,
        session_idle_seconds: int = 12 * 3600,
        session_max_seconds: int = 7 * 24 * 3600,
        max_failures: int = 5,
        failure_window_seconds: int = 300,
        lockout_seconds: int = 300,
        clock=time.time,
    ) -> None:
        normalized = normalize_code(code) if code else generate_code()
        if len(normalized) < 6:
            raise ValueError("the login code must have at least 6 letters or digits")
        self._code = normalized
        self._sessions: dict[str, Session] = {}
        self._host_tokens: dict[str, float] = {}
        self._failures: dict[str, list[float]] = {}
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()
        self._idle = session_idle_seconds
        self._max_age = session_max_seconds
        self._max_failures = max_failures
        self._window = failure_window_seconds
        self._lockout = lockout_seconds
        self._clock = clock

    @property
    def code(self) -> str:
        return self._code

    @property
    def display_code(self) -> str:
        return format_code(self._code)

    # ----------------------------------------------------------------- login

    def check_code(self, candidate: str, address: str) -> bool:
        """Return whether ``candidate`` is the login code.

        Raises ``TooManyAttempts`` while ``address`` is locked out.
        """
        now = self._clock()
        with self._lock:
            locked = self._locked_until.get(address, 0)
            if locked > now:
                raise TooManyAttempts(int(locked - now) + 1)
            ok = hmac.compare_digest(
                normalize_code(candidate or "").encode(), self._code.encode()
            )
            if ok:
                self._failures.pop(address, None)
                return True
            recent = [t for t in self._failures.get(address, []) if now - t < self._window]
            recent.append(now)
            self._failures[address] = recent
            if len(recent) >= self._max_failures:
                self._locked_until[address] = now + self._lockout
                self._failures.pop(address, None)
            return False

    def create_session(self, name: str, address: str) -> Session:
        token = secrets.token_urlsafe(32)
        session = Session(token=token, name=name, address=address,
                          created=self._clock(), last_seen=self._clock())
        with self._lock:
            self._sessions[token] = session
        return session

    def get_session(self, token: str | None) -> Session | None:
        if not token:
            return None
        now = self._clock()
        with self._lock:
            session = self._sessions.get(token)
            if session is None:
                return None
            if now - session.last_seen > self._idle or now - session.created > self._max_age:
                del self._sessions[token]
                return None
            session.last_seen = now
            return session

    def end_session(self, token: str | None) -> None:
        if token:
            with self._lock:
                self._sessions.pop(token, None)

    def active_sessions(self) -> list[Session]:
        now = self._clock()
        with self._lock:
            return [
                s for s in self._sessions.values()
                if now - s.last_seen <= self._idle and now - s.created <= self._max_age
            ]

    # ----------------------------------------------- automatic login of host

    def create_host_token(self, valid_seconds: int = 120) -> str:
        """Return a one-time token that logs in the browser on the host machine."""
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._host_tokens[token] = self._clock() + valid_seconds
        return token

    def redeem_host_token(self, token: str) -> bool:
        with self._lock:
            expires = self._host_tokens.pop(token, None)
        return expires is not None and expires >= self._clock()
