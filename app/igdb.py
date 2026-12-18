"""Minimal IGDB API client, used only by `python cli.py verify-covers`.

The app itself never calls the IGDB API: cover URLs come from the curated
table in covers.py. This client just looks those slugs up again so drift
(IGDB replacing a cover image, renaming a slug) can be spotted and fixed.

Credentials: a Twitch developer app (https://dev.twitch.tv/console/apps),
set as IGDB_CLIENT_ID / IGDB_CLIENT_SECRET. API docs: https://api-docs.igdb.com/
"""

from __future__ import annotations

import httpx

from .config import settings

_TOKEN_URL = "https://id.twitch.tv/oauth2/token"
_GAMES_URL = "https://api.igdb.com/v4/games"


def is_configured() -> bool:
    return bool(settings.igdb_client_id and settings.igdb_client_secret)


def fetch_cover_ids(slugs: list[str]) -> dict[str, dict]:
    """Look up games by slug. Returns slug -> {"name": ..., "image_id": ...|None}.

    Slugs IGDB doesn't know are simply missing from the result.
    """
    if not is_configured():
        raise RuntimeError("Set IGDB_CLIENT_ID and IGDB_CLIENT_SECRET (see .env.example).")

    with httpx.Client(timeout=30.0) as client:
        token_resp = client.post(
            _TOKEN_URL,
            data={
                "client_id": settings.igdb_client_id,
                "client_secret": settings.igdb_client_secret,
                "grant_type": "client_credentials",
            },
        )
        token_resp.raise_for_status()
        headers = {
            "Client-ID": settings.igdb_client_id,
            "Authorization": f"Bearer {token_resp.json()['access_token']}",
        }

        result: dict[str, dict] = {}
        # IGDB caps a single query at 500 results; batch to stay well below.
        for i in range(0, len(slugs), 100):
            batch = slugs[i : i + 100]
            slug_list = ",".join(f'"{s}"' for s in batch)
            query = f"fields slug,name,cover.image_id; where slug = ({slug_list}); limit 500;"
            resp = client.post(_GAMES_URL, headers=headers, content=query)
            resp.raise_for_status()
            for game in resp.json():
                result[game["slug"]] = {
                    "name": game.get("name"),
                    "image_id": (game.get("cover") or {}).get("image_id"),
                }
        return result
