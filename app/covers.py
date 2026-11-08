"""Cover URLs for games - IGDB only.

All covers fetched from IGDB during sync and stored directly in Game.cover_url.
No libretro-thumbnails, no local cache.

IMPORTANT - licensing:
- IGDB: covers provided via API, check https://api-docs.igdb.com/#images for usage terms
"""

from __future__ import annotations

from pathlib import Path

from .config import settings

# Local covers directory (manual override only - rare cases)
_LOCAL_COVERS_DIR = Path(__file__).parent / "static" / "covers"


def _local_cover_path(game_id: str) -> Path | None:
    """Check if a local cover file exists for this game (manual override)."""
    path = _LOCAL_COVERS_DIR / f"{game_id}.png"
    if path.exists():
        return path
    return None


def resolve_cover_url(game_id: str) -> str | None:
    """Resolve cover URL for a game (local override only).

    All standard covers come from IGDB via sync and are stored in DB.
    This only checks for manual override files in app/static/covers/.
    """
    local_path = _local_cover_path(game_id)
    if local_path:
        return f"/static/covers/{local_path.name}"
    return None


def get_local_cover_url(game_id: str) -> str | None:
    """Get local cover URL if file exists (for templates - manual override)."""
    local_path = _local_cover_path(game_id)
    if local_path:
        return f"/static/covers/{local_path.name}"
    return None


# --- Async IGDB lookup (for sync process) ---

async def fetch_igdb_cover_url(game_id: str, game_name: str, gen: int) -> str | None:
    """Fetch cover URL from IGDB. Returns direct IGDB CDN URL (https://images.igdb.com/...).

    Used by sync to populate Game.cover_url for ALL games.
    """
    from .igdb import get_igdb_client

    client = get_igdb_client()
    if not client.is_configured():
        return None

    return await client.find_cover_for_pokepc_game(game_name, gen)