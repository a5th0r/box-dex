"""Thin client for the static PokePC dataset API.

The API is a static JSON file system hosted via GitHub Pages (not a
classic REST backend), see https://pokepc.github.io/dataset/ and
https://pokepc.github.io/dataset/openapi.json. So there's no query
parameters/pagination - you load index files (lists of ids) and then the
detail file per id.

Includes retry logic with exponential backoff for GitHub Pages rate limiting (503).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from .config import settings

logger = logging.getLogger("boxdex.pokepc")


class PokePCClient:
    # Retry config for GitHub Pages 503 handling
    _MAX_RETRIES = 3
    _BASE_DELAY = 5.0  # seconds
    _MAX_DELAY = 60.0  # seconds

    def __init__(self, base_url: str | None = None, concurrency: int | None = None) -> None:
        self.base_url = (base_url or settings.pokepc_base_url).rstrip("/")
        self._semaphore = asyncio.Semaphore(concurrency or settings.sync_concurrency)

    async def _get(self, client: httpx.AsyncClient, path: str) -> Any:
        async with self._semaphore:
            last_exc = None
            for attempt in range(self._MAX_RETRIES):
                try:
                    resp = await client.get(f"{self.base_url}{path}")
                    if resp.status_code == 503:
                        # Rate limited - retry with exponential backoff
                        delay = min(self._BASE_DELAY * (2 ** attempt), self._MAX_DELAY)
                        logger.warning(
                            f"503 Service Unavailable for {path} (attempt {attempt + 1}/{self._MAX_RETRIES}), "
                            f"retrying in {delay:.1f}s..."
                        )
                        await asyncio.sleep(delay)
                        continue
                    resp.raise_for_status()
                    return resp.json()
                except httpx.RequestError as exc:
                    last_exc = exc
                    if attempt < self._MAX_RETRIES - 1:
                        delay = min(self._BASE_DELAY * (2 ** attempt), self._MAX_DELAY)
                        logger.warning(
                            f"Request error for {path} (attempt {attempt + 1}/{self._MAX_RETRIES}): {exc}, "
                            f"retrying in {delay:.1f}s..."
                        )
                        await asyncio.sleep(delay)
                    else:
                        logger.error(f"Failed to fetch {path} after {self._MAX_RETRIES} attempts")
                        raise
            # If we exhausted retries for 503
            if last_exc:
                raise last_exc
            raise RuntimeError(f"Failed to fetch {path} after {self._MAX_RETRIES} attempts")

    async def _get_many(self, paths: list[str]) -> list[Any]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            return await asyncio.gather(*(self._get(client, p) for p in paths))

    # -- Indices -------------------------------------------------------------

    async def game_ids(self) -> list[str]:
        (data,) = await self._get_many(["/data/indices/games.json"])
        return data

    async def pokemon_ids(self) -> list[str]:
        (data,) = await self._get_many(["/data/indices/pokemon.json"])
        return data

    async def pokedex_ids(self) -> list[str]:
        (data,) = await self._get_many(["/data/indices/pokedexes.json"])
        return data

    # -- Detail files ---------------------------------------------------------

    async def games(self, ids: list[str]) -> list[dict]:
        return await self._get_many([f"/data/games/{i}.json" for i in ids])

    async def pokemon(self, ids: list[str]) -> list[dict]:
        return await self._get_many([f"/data/pokemon/{i}.json" for i in ids])

    async def pokedexes(self, ids: list[str]) -> list[dict]:
        return await self._get_many([f"/data/pokedexes/{i}.json" for i in ids])