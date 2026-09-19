from __future__ import annotations

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from ..auth import login_rate_limiter, verify_password
from ..config import settings

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


def _client_key(request: Request) -> str:
    # Best-effort client identity for rate limiting. If BoxDex sits behind a
    # reverse proxy (Caddy, nginx, ...), make sure it forwards the real
    # client IP - otherwise every request looks like it comes from the
    # proxy and the whole app shares one rate-limit bucket.
    return request.client.host if request.client else "unknown"


@router.get("/login")
def login_form(request: Request, next: str = "/"):
    if request.session.get("authenticated"):
        return RedirectResponse(url=next or "/", status_code=303)
    return templates.TemplateResponse("login.html", {"request": request, "error": None, "next": next})


@router.post("/login")
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next: str = Form("/"),
):
    client_key = _client_key(request)

    if login_rate_limiter.is_locked_out(client_key):
        return templates.TemplateResponse(
            "login.html",
            {
                "request": request,
                "next": next,
                "error": "Too many failed attempts. Please wait a few minutes and try again.",
            },
            status_code=429,
        )

    valid = username == settings.auth_username and verify_password(password, settings.auth_password_hash)
    if not valid:
        login_rate_limiter.record_failure(client_key)
        return templates.TemplateResponse(
            "login.html",
            {"request": request, "next": next, "error": "Invalid username or password."},
            status_code=401,
        )

    login_rate_limiter.reset(client_key)
    request.session.clear()
    request.session["authenticated"] = True
    return RedirectResponse(url=next or "/", status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)
