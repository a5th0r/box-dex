"""Single-user session auth for BoxDex.

Deliberately simple, matching the scope of a personal one-user tool:
- One username/password pair from settings (env vars), password stored
  only as a bcrypt hash - never plaintext, not even in .env.
- Session cookie signed by Starlette's SessionMiddleware (app/main.py),
  itself keyed by SECRET_KEY. No server-side session store needed since
  the only thing we track is `{"authenticated": True}`.
- A small in-memory rate limiter against password-guessing. This resets
  on every process restart and isn't shared across multiple workers -
  fine for a single-container personal deployment, NOT a substitute for
  a real distributed rate limiter if this ever runs multi-process.
- CSRF: all state-changing routes are POST-only and the session cookie is
  SameSite=Lax, which stops cookies from being sent on cross-site POSTs
  from another origin. That covers this app's risk profile without the
  extra complexity of CSRF tokens.
"""

from __future__ import annotations

import time

import bcrypt
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings

# Paths reachable without a session. Static assets need to stay open so the
# login page itself can load its CSS.
_PUBLIC_PATHS = {"/login", "/logout"}
_PUBLIC_PREFIXES = ("/static/",)


def verify_password(plain_password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        # Malformed hash in config - fail closed, never treat as a match.
        return False


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


class _LoginRateLimiter:
    """Per-IP sliding-window lockout. In-memory - see module docstring."""

    def __init__(self, max_attempts: int, window_seconds: int) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, list[float]] = {}

    def _recent_attempts(self, key: str) -> list[float]:
        cutoff = time.monotonic() - self.window_seconds
        attempts = [t for t in self._attempts.get(key, []) if t > cutoff]
        self._attempts[key] = attempts
        return attempts

    def is_locked_out(self, key: str) -> bool:
        return len(self._recent_attempts(key)) >= self.max_attempts

    def record_failure(self, key: str) -> None:
        self._recent_attempts(key).append(time.monotonic())

    def reset(self, key: str) -> None:
        self._attempts.pop(key, None)


login_rate_limiter = _LoginRateLimiter(
    max_attempts=settings.login_rate_limit_attempts,
    window_seconds=settings.login_rate_limit_window_minutes * 60,
)


class AuthMiddleware(BaseHTTPMiddleware):
    """Blocks every request that isn't authenticated or explicitly public.

    Runs before route handlers, so no individual route can forget to check
    auth. HTMX requests (identified by the HX-Request header) can't follow
    a normal 302 the way a full page load can without swapping the login
    page's HTML into whatever partial was targeted - so those get an
    `HX-Redirect` response header instead, which htmx turns into a real
    top-level navigation.
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in _PUBLIC_PATHS or path.startswith(_PUBLIC_PREFIXES):
            return await call_next(request)

        if request.session.get("authenticated"):
            return await call_next(request)

        login_url = f"/login?next={request.url.path}"
        if request.headers.get("HX-Request") == "true":
            return Response(status_code=200, headers={"HX-Redirect": login_url})
        return RedirectResponse(url=login_url, status_code=303)
