"""Cover URLs for games whose boxart is available in the libretro-thumbnails project.

libretro-thumbnails (https://github.com/libretro-thumbnails) collects
boxart for systems RetroArch can emulate (GB/GBC/GBA/N64/GameCube/DS/3DS).
It does NOT cover Nintendo Switch games, since RetroArch doesn't emulate
the Switch - Sword/Shield, Scarlet/Violet, Legends: Arceus/Z-A etc. are
therefore intentionally left without a cover (see Game.cover_url = None).

IMPORTANT - licensing: unlike this project's other data sources,
libretro-thumbnails has no license of its own for the box art it hosts.
Its maintainers have openly discussed this (see
https://github.com/libretro-thumbnails/libretro-thumbnails/issues/6) - the
images are official, copyrighted cover art collected into a community
archive without a formal redistribution license. See the "License & data
sources" section in README.md before relying on this in your own fork.

Filenames follow the No-Intro naming convention with region/language tags
and can't be derived algorithmically from the PokePC id - hence a static,
manually verified mapping instead of a generic template. Every URL was
tested live against raw.githubusercontent.com (as of: 2026-09).

To add new entries: look up the file in the respective repo at
https://github.com/libretro-thumbnails/<System>/tree/master/Named_Boxarts
"""

from __future__ import annotations

_BASE = "https://raw.githubusercontent.com/libretro-thumbnails"


def _url(system: str, filename: str) -> str:
    from urllib.parse import quote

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
    # From Gen 7 "Let's Go" onward as well as Gen 8/9/10 are Nintendo Switch
    # titles - not covered by libretro-thumbnails (see module docstring),
    # so intentionally no entry: lgpe-lgp, lgpe-lge, swsh-sw, swsh-sh,
    # bdsp-bd, bdsp-sp, la, sv-s, sv-v, lza, wiwa-wi, wiwa-wa.
}


def resolve_cover_url(game_id: str) -> str | None:
    entry = _COVER_FILES.get(game_id)
    if not entry:
        return None
    system, filename = entry
    return _url(system, filename)
