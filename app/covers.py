"""Cover URLs for games - with multiple sources.

Priority order:
1. libretro-thumbnails (GB/GBC/GBA/GC/DS/3DS) - high quality, verified
2. IGDB (Switch/Gen 8+) - fetched during sync, cached locally
3. Local static files (manual override) - app/static/covers/{game_id}.png

IMPORTANT - licensing:
- libretro-thumbnails: no formal license for box art (community archive)
- IGDB: covers provided via API, check https://api-docs.igdb.com/#images for usage terms
- Local files: your responsibility
"""

from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from .config import settings

_BASE = "https://raw.githubusercontent.com/libretro-thumbnails"

# Local covers directory (populated by sync or manually)
_LOCAL_COVERS_DIR = Path(__file__).parent / "static" / "covers"


def _url(system: str, filename: str) -> str:
    return f"{_BASE}/{system}/master/Named_Boxarts/{quote(filename)}.png"


# PokePC game id -> (libretro-thumbnails repo, filename without ".png")
_COVER_FILES: dict[str, tuple[str, str]] = {
    # Gen 1 - Game Boy
    "rb-r": ("Nintendo_-_Game_Boy", "Pokemon - Red Version (USA, Europe) (SGB Enhanced)"),
    "rb-b": ("Nintendo_-_Game_Boy", "Pokemon - Blue Version (USA, Europe) (SGB Enhanced)"),
    "y": ("Nintendo_-_Game_Boy", "Pokemon - Yellow Version - Special Pikachu Edition (USA, Europe) (CGB+SGB Enhanced)"),
    # Gen 2 - Game Boy Color
    "gs-g": ("Nintendo_-_Game_Boy_Color", "Pokemon - Gold Version (USA, Europe) (SGB Enhanced) (GB Compatible)"),
    "gs-s": ("Nintendo_-_Game_Boy_Color", "Pokemon - Silver Version (USA, Europe) (SGB Enhanced) (GB Compatible)"),
    "c": ("Nintendo_-_Game_Boy_Color", "Pokemon - Crystal Version (USA)"),
    # Gen 3 - Game Boy Advance
    "rs-r": ("Nintendo_-_Game_Boy_Advance", "Pokemon - Ruby Version (USA, Europe)"),
    "rs-s": ("Nintendo_-_Game_Boy_Advance", "Pokemon - Sapphire Version (USA, Europe)"),
    "e": ("Nintendo_-_Game_Boy_Advance", "Pokemon - Emerald Version (USA, Europe)"),
    "frlg-fr": ("Nintendo_-_Game_Boy_Advance", "Pokemon - FireRed Version (USA)"),
    "frlg-lg": ("Nintendo_-_Game_Boy_Advance", "Pokemon - LeafGreen Version (USA)"),
    # Gen 3 spin-offs - GameCube
    "col": ("Nintendo_-_GameCube", "Pokemon Colosseum (USA)"),
    "xd": ("Nintendo_-_GameCube", "Pokemon XD - Gale of Darkness (USA)"),
    # Gen 4 - Nintendo DS
    "dp-d": ("Nintendo_-_Nintendo_DS", "Pokemon - Diamond Version (USA) (Rev 5)"),
    "dp-p": ("Nintendo_-_Nintendo_DS", "Pokemon - Pearl Version (USA) (Rev 5)"),
    "pt": ("Nintendo_-_Nintendo_DS", "Pokemon - Platinum Version (USA)"),
    "hgss-hg": ("Nintendo_-_Nintendo_DS", "Pokemon - HeartGold Version (USA)"),
    "hgss-ss": ("Nintendo_-_Nintendo_DS", "Pokemon - SoulSilver Version (USA)"),
    # Gen 5 - Nintendo DS
    "bw-b": ("Nintendo_-_Nintendo_DS", "Pokemon - Black Version (USA, Europe) (NDSi Enhanced)"),
    "bw-w": ("Nintendo_-_Nintendo_DS", "Pokemon - White Version (USA, Europe) (NDSi Enhanced)"),
    "b2w2-b2": ("Nintendo_-_Nintendo_DS", "Pokemon - Black Version 2 (USA, Europe) (NDSi Enhanced)"),
    "b2w2-w2": ("Nintendo_-_Nintendo_DS", "Pokemon - White Version 2 (USA, Europe) (NDSi Enhanced)"),
    # Gen 6 - Nintendo 3DS
    "xy-x": ("Nintendo_-_Nintendo_3DS", "Pokemon X (USA)"),
    "xy-y": ("Nintendo_-_Nintendo_3DS", "Pokemon Y (USA)"),
    "oras-or": ("Nintendo_-_Nintendo_3DS", "Pokemon Omega Ruby (USA)"),
    "oras-as": ("Nintendo_-_Nintendo_3DS", "Pokemon Alpha Sapphire (USA)"),
    # Gen 7 - Nintendo 3DS
    "sm-s": ("Nintendo_-_Nintendo_3DS", "Pokemon Sun (USA) (En,Ja,Fr,De,Es,It,Zh,Ko)"),
    "sm-m": ("Nintendo_-_Nintendo_3DS", "Pokemon Moon (USA) (En,Ja,Fr,De,Es,It,Zh,Ko)"),
    "usum-us": ("Nintendo_-_Nintendo_3DS", "Pokemon Ultra Sun (USA) (En,Ja,Fr,De,Es,It,Zh,Ko)"),
    "usum-um": ("Nintendo_-_Nintendo_3DS", "Pokemon Ultra Moon (USA) (En,Ja,Fr,De,Es,It,Zh,Ko)"),
    # Gen 7 Let's Go - Switch (not in libretro)
    # Gen 8/9/10 Switch games - covered via IGDB during sync
}


def _local_cover_path(game_id: str) -> Path | None:
    """Check if a local cover file exists for this game."""
    path = _LOCAL_COVERS_DIR / f"{game_id}.png"
    if path.exists():
        return path
    # Also check common alternatives (e.g., swsh-sw vs swsh)
    for alt in (f"{game_id.split('-')[0]}.png",):
        alt_path = _LOCAL_COVERS_DIR / alt
        if alt_path.exists():
            return alt_path
    return None


def resolve_cover_url(game_id: str, game_name: str | None = None, gen: int | None = None) -> str | None:
    """Resolve cover URL for a game.

    Args:
        game_id: PokePC game ID (e.g., "swsh-sw", "sv-s")
        game_name: Game name for IGDB search (optional, used if no static cover)
        gen: Generation number for platform filtering (optional)

    Returns:
        Cover URL (external or local /static/covers/...), or None if no cover found.
    """
    # 1. libretro-thumbnails (Gen 1-7, non-Switch)
    entry = _COVER_FILES.get(game_id)
    if entry:
        system, filename = entry
        return _url(system, filename)

    # 2. Local static file (manual override or cached from IGDB)
    local_path = _local_cover_path(game_id)
    if local_path:
        return f"/static/covers/{local_path.name}"

    # 3. IGDB cover (for Switch games Gen 8+) - URL only, actual download happens in sync
    # The sync process downloads and caches covers locally, so this returns None
    # unless the cover was already cached. For real-time lookup, use get_igdb_cover_url()
    return None


def get_local_cover_url(game_id: str) -> str | None:
    """Get local cover URL if file exists (for templates)."""
    local_path = _local_cover_path(game_id)
    if local_path:
        return f"/static/covers/{local_path.name}"
    return None


# --- Async IGDB lookup (for sync process) ---

async def fetch_and_cache_igdb_cover(game_id: str, game_name: str, gen: int) -> str | None:
    """Fetch cover from IGDB and cache locally. Returns local URL on success."""
    from .igdb import get_igdb_client

    client = get_igdb_client()
    if not client.is_configured():
        return None

    cover_url = await client.find_cover_for_pokepc_game(game_name, gen)
    if not cover_url:
        return None

    # Download and cache locally
    local_path = _LOCAL_COVERS_DIR / f"{game_id}.png"
    success = await client.download_cover(cover_url, local_path)
    if success:
        return f"/static/covers/{game_id}.png"

    return None