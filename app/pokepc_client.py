"""Thin client for the static PokePC dataset API.

The API is a static JSON file system hosted via GitHub Pages (not a
classic REST backend), see https://pokepc.github.io/dataset/ and
https://pokepc.github.io/dataset/openapi.json. So there's no query
parameters/pagination - you load index files (lists of ids) and then the
detail file per id.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from .config import settings


class PokePCClient:
    def __init__(self, base_url: str | None = None, concurrency: int | None = None) -> None:
        self.base_url = (base_url or settings.pokepc_base_url).rstrip("/")
        self._semaphore = asyncio.Semaphore(concurrency or settings.sync_concurrency)

    async def _get(self, client: httpx.AsyncClient, path: str) -> Any:
        async with self._semaphore:
            resp = await client.get(f"{self.base_url}{path}")
            resp.raise_for_status()
            return resp.json()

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
