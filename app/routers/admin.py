from __future__ import annotations

import asyncio

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from ..sync import get_sync_state, run_sync_tracked

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/admin/sync")
def sync_page(request: Request):
    return templates.TemplateResponse(
        "admin_sync.html", {"request": request, "state": get_sync_state()}
    )


@router.get("/admin/sync/status")
def sync_status(request: Request):
    """HTMX polling target - see partials/sync_status.html for when polling stops."""
    return templates.TemplateResponse(
        "partials/sync_status.html", {"request": request, "state": get_sync_state()}
    )


@router.post("/admin/sync")
async def sync_trigger(request: Request):
    # Fire-and-forget, same as the boot-time auto-sync: a full sync takes
    # ~1-2 minutes, way past what's reasonable to hold an HTTP request
    # open for. run_sync_tracked() itself guards against overlapping runs.
    # Must be async def: asyncio.create_task() needs a running event loop,
    # which a sync `def` route (run in a worker thread by FastAPI) doesn't have.
    asyncio.create_task(run_sync_tracked())
    return RedirectResponse(url="/admin/sync", status_code=303)
