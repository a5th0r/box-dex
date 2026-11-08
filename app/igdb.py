"""IGDB (Internet Game Database) API client for fetching game covers.

IGDB is owned by Twitch. Requires a Twitch Developer App with Client Credentials flow.
Get credentials at: https://dev.twitch.tv/console/apps

API Docs: https://api-docs.igdb.com/
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import httpx

from .config import settings


@dataclass
class IGDBCover:
    """Represents a game cover from IGDB."""
    url: str          # Template URL like "//images.igdb.com/igdb/image/upload/t_cover_big/co1234.jpg"
    width: int
    height: int
    game_id: int      # IGDB internal game ID
    checksum: str     # Image checksum (e.g., "co1234")


class IGDBClient:
    """Client for IGDB API using Twitch OAuth Client Credentials flow."""

    _TOKEN_URL = "https://id.twitch.tv/oauth2/token"
    _API_BASE = "https://api.igdb.com/v4"
    _IMAGE_BASE = "https://images.igdb.com/igdb/image/upload"

    def __init__(self) -> None:
        self._client_id = settings.igdb_client_id
        self._client_secret = settings.igdb_client_secret
        self._access_token: str | None = None
        self._token_expires_at: float = 0
        self._http = httpx.AsyncClient(timeout=30.0)

    def is_configured(self) -> bool:
        """Check if IGDB credentials are set."""
        return bool(self._client_id and self._client_secret)

    async def _ensure_token(self) -> str:
        """Get valid access token, refreshing if needed."""
        now = time.time()
        if self._access_token and now < self._token_expires_at - 60:  # 60s buffer
            return self._access_token

        if not self.is_configured():
            raise RuntimeError("IGDB not configured: set IGDB_CLIENT_ID and IGDB_CLIENT_SECRET")

        resp = await self._http.post(
            self._TOKEN_URL,
            data={
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "grant_type": "client_credentials",
            },
        )
        resp.raise_for_status()
        data = resp.json()
        self._access_token = data["access_token"]
        # Token typically valid for ~60 days, but we'll refresh early
        self._token_expires_at = now + data.get("expires_in", 5184000)
        return self._access_token

    async def _headers(self) -> dict[str, str]:
        token = await self._ensure_token()
        return {
            "Client-ID": self._client_id,
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }

    async def search_game(self, name: str) -> list[dict]:
        """Search for games by name. Returns list of game objects."""
        headers = await self._headers()
        # IGDB query language (Apicalypse)
        query = f'search "{name}"; fields id,name,cover,first_release_date,platforms,genres; limit 10;'
        resp = await self._http.post(f"{self._API_BASE}/games", headers=headers, content=query)
        resp.raise_for_status()
        return resp.json()

    async def get_game_by_id(self, igdb_id: int) -> dict | None:
        """Get full game details by IGDB ID."""
        headers = await self._headers()
        query = f'fields id,name,cover,first_release_date,platforms,genres,alternative_names; where id = {igdb_id};'
        resp = await self._http.post(f"{self._API_BASE}/games", headers=headers, content=query)
        resp.raise_for_status()
        data = resp.json()
        return data[0] if data else None

    async def get_cover(self, cover_id: int) -> IGDBCover | None:
        """Get cover details by cover ID."""
        headers = await self._headers()
        query = f'fields url,width,height,game,checksum; where id = {cover_id};'
        resp = await self._http.post(f"{self._API_BASE}/covers", headers=headers, content=query)
        resp.raise_for_status()
        data = resp.json()
        if not data:
            return None
        c = data[0]
        return IGDBCover(
            url=c["url"],
            width=c["width"],
            height=c["height"],
            game_id=c["game"],
            checksum=c["checksum"],
        )

    def build_cover_url(self, cover: IGDBCover, size: str | None = None) -> str:
        """Build full cover image URL with specified size.

        Size options: cover_small, cover_big, screenshot_big, screenshot_huge, etc.
        See https://api-docs.igdb.com/#image-endpoint
        """
        size = size or settings.igdb_cover_size
        # URL format: //images.igdb.com/igdb/image/upload/t_{size}/{checksum}.jpg
        # The API returns URLs like "//images.igdb.com/igdb/image/upload/t_thumb/co1234.jpg"
        # We replace the size part.
        base = cover.url
        if base.startswith("//"):
            base = "https:" + base
        # Replace size token (t_XXX)
        import re
        return re.sub(r"/t_[^/]+/", f"/t_{size}/", base)

    async def find_cover_for_pokepc_game(self, game_name: str, gen: int) -> str | None:
        """Find best matching cover for a PokePC game.

        Searches IGDB for the game name and returns the cover URL.
        """
        if not self.is_configured():
            return None

        try:
            results = await self.search_game(game_name)
            if not results:
                return None

            # Prefer exact name match, then by generation/platform
            # Gen 8 = Switch, Gen 9 = Switch, etc.
            target_platforms = {
                8: [130],      # Nintendo Switch
                9: [130],
                10: [130],
            }.get(gen, [])

            best_match = None
            for game in results:
                # Check if platforms match
                platforms = game.get("platforms", [])
                if target_platforms and not any(p in platforms for p in target_platforms):
                    continue

                cover_id = game.get("cover")
                if cover_id:
                    cover = await self.get_cover(cover_id)
                    if cover:
                        best_match = cover
                        break

            if not best_match and results:
                # Fallback: first result with cover
                for game in results:
                    cover_id = game.get("cover")
                    if cover_id:
                        cover = await self.get_cover(cover_id)
                        if cover:
                            best_match = cover
                            break

            if best_match:
                return self.build_cover_url(best_match)

        except Exception:
            # Log error but don't fail sync
            import logging
            logging.getLogger("boxdex.igdb").warning(
                f"IGDB cover search failed for '{game_name}' (gen {gen})", exc_info=True
            )

        return None

    async def download_cover(self, cover_url: str, local_path: Path) -> bool:
        """Download cover image to local path. Returns True on success."""
        try:
            resp = await self._http.get(cover_url, follow_redirects=True)
            resp.raise_for_status()
            local_path.parent.mkdir(parents=True, exist_ok=True)
            local_path.write_bytes(resp.content)
            return True
        except Exception:
            import logging
            logging.getLogger("boxdex.igdb").warning(
                f"Failed to download cover from {cover_url}", exc_info=True
            )
            return False

    async def close(self) -> None:
        await self._http.aclose()


# Global singleton
_igdb_client: IGDBClient | None = None


def get_igdb_client() -> IGDBClient:
    global _igdb_client
    if _igdb_client is None:
        _igdb_client = IGDBClient()
    return _igdb_client