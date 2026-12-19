from __future__ import annotations

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from ..auth import (
    allowed_google_emails,
    get_oauth,
    has_password_auth,
    login_rate_limiter,
    safe_next_url,
    verify_password,
)
from ..config import settings

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def _client_key(request: Request) -> str:
    # Best-effort client identity for rate limiting. If BoxDex sits behind a
    # reverse proxy (Caddy, nginx, ...), make sure it forwards the real
    # client IP - otherwise every request looks like it comes from the
    # proxy and the whole app shares one rate-limit bucket.
    return request.client.host if request.client else "unknown"


# Error codes the OAuth flow passes back via /login?error=... - anything
# else in that query parameter is ignored rather than echoed to the page.
_OAUTH_ERRORS = {"oauth_not_configured", "google_auth_failed", "unauthorized_email"}


@router.get("/login")
def login_form(request: Request, next: str = "/", error: str | None = None):
    next = safe_next_url(next)
    if request.session.get("authenticated"):
        return RedirectResponse(url=next, status_code=303)

    # Check which auth methods are available
    google_oauth_enabled = get_oauth() is not None
    password_auth_enabled = has_password_auth()

    return templates.TemplateResponse(
        "login.html",
        {
            "request": request,
            "error": error if error in _OAUTH_ERRORS else None,
            "next": next,
            "google_oauth_enabled": google_oauth_enabled,
            "password_auth_enabled": password_auth_enabled,
        },
    )


@router.post("/login")
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next: str = Form("/"),
):
    next = safe_next_url(next)
    client_key = _client_key(request)

    if login_rate_limiter.is_locked_out(client_key):
        return templates.TemplateResponse(
            "login.html",
            {
                "request": request,
                "next": next,
                "error": "Too many failed attempts. Please wait a few minutes and try again.",
                "google_oauth_enabled": get_oauth() is not None,
                "password_auth_enabled": has_password_auth(),
            },
            status_code=429,
        )

    valid = username == settings.auth_username and verify_password(password, settings.auth_password_hash)
    if not valid:
        login_rate_limiter.record_failure(client_key)
        return templates.TemplateResponse(
            "login.html",
            {
                "request": request,
                "next": next,
                "error": "Invalid username or password.",
                "google_oauth_enabled": get_oauth() is not None,
                "password_auth_enabled": has_password_auth(),
            },
            status_code=401,
        )

    login_rate_limiter.reset(client_key)
    request.session.clear()
    request.session["authenticated"] = True
    return RedirectResponse(url=next, status_code=303)


@router.get("/auth/google")
async def google_login(request: Request, next: str = "/"):
    """Initiate Google OAuth flow."""
    oauth = get_oauth()
    if not oauth:
        return RedirectResponse(url="/login?error=oauth_not_configured", status_code=303)

    # Store the next URL in session for after callback
    request.session["next"] = safe_next_url(next)

    redirect_uri = settings.google_redirect_uri
    return await oauth.google.authorize_redirect(request, redirect_uri)


@router.get("/auth/google/callback")
async def google_callback(request: Request):
    """Handle Google OAuth callback."""
    oauth = get_oauth()
    if not oauth:
        return RedirectResponse(url="/login?error=oauth_not_configured", status_code=303)

    try:
        token = await oauth.google.authorize_access_token(request)
    except Exception:
        return RedirectResponse(url="/login?error=google_auth_failed", status_code=303)

    user_info = token.get("userinfo")
    if not user_info or not user_info.get("email") or not user_info.get("email_verified"):
        return RedirectResponse(url="/login?error=google_auth_failed", status_code=303)

    # Fail closed: an empty allowlist admits nobody (main.py also refuses to
    # start in that state). BoxDex is single-user, so every account that
    # gets in sees the same data.
    if user_info["email"].lower() not in allowed_google_emails():
        return RedirectResponse(url="/login?error=unauthorized_email", status_code=303)

    # Successful authentication
    request.session.clear()
    request.session["authenticated"] = True
    request.session["user_email"] = user_info["email"]
    request.session["user_name"] = user_info.get("name", "")

    next_url = safe_next_url(request.session.pop("next", "/"))
    return RedirectResponse(url=next_url, status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)