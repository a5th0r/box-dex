"""Game cover art from IGDB (https://www.igdb.com), via a curated mapping.

Why a hand-curated table instead of searching IGDB by name: PokePC game
names are bare edition names ("Red", "X", "Sword", "Diamond"), and an IGDB
name search for those returns unrelated games ("Diamond Cash", "Broken
Sword 5", ...). An earlier version of BoxDex did exactly that and showed
wrong covers. So every PokePC game id is pinned to one IGDB game (by its
stable slug) and to that game's cover image id, each checked by hand.

Cover URLs point at IGDB's image CDN, size t_cover_big (264x352, i.e. the
same 3:4 portrait for every game). No API credentials are needed at
runtime; the URLs are written into Game.cover_url on every app start and
every sync (see apply_cover_urls). `python cli.py verify-covers` uses the
IGDB API (IGDB_CLIENT_ID / IGDB_CLIENT_SECRET) to check whether IGDB has
since swapped a cover, and prints the lines to update here.

Adding a game: find it on IGDB (or Backloggd, which uses the same slugs
and cover ids), add "<pokepc id>": ("<igdb slug>", "<cover image id>").

Licensing: cover art is copyrighted by Nintendo / The Pokemon Company;
IGDB asks for attribution to IGDB.com, which the footer provides. See the
"License & data sources" section in README.md.
"""

from __future__ import annotations

import logging

from sqlalchemy.orm import Session

logger = logging.getLogger("boxdex.covers")

_IMAGE_URL = "https://images.igdb.com/igdb/image/upload/t_cover_big/{image_id}.jpg"

# PokePC game id -> (IGDB slug, IGDB cover image id)
IGDB_COVERS: dict[str, tuple[str, str]] = {
    # Gen 1
    "rb-r": ("pokemon-red-version", "co5pi4"),
    "rb-b": ("pokemon-blue-version", "co5pi7"),
    "y": ("pokemon-yellow-version-special-pikachu-edition", "co5pih"),
    # Gen 2
    "gs-g": ("pokemon-gold-version", "co5pia"),
    "gs-s": ("pokemon-silver-version", "co5pid"),
    "c": ("pokemon-crystal-version", "co5pil"),
    # Gen 3
    "rs-r": ("pokemon-ruby-version", "co1zhq"),
    "rs-s": ("pokemon-sapphire-version", "co1zhp"),
    "e": ("pokemon-emerald-version", "co1zhr"),
    "frlg-fr": ("pokemon-firered-version", "co1ziq"),
    "frlg-lg": ("pokemon-leafgreen-version", "co1zip"),
    "col": ("pokemon-colosseum", "co2tpe"),
    "xd": ("pokemon-xd-gale-of-darkness", "co1zk4"),
    # Gen 4
    "dp-d": ("pokemon-diamond-version", "co1zht"),
    "dp-p": ("pokemon-pearl-version", "co1zio"),
    "pt": ("pokemon-platinum-version", "co8gvp"),
    "hgss-hg": ("pokemon-heartgold-version", "co1z57"),
    "hgss-ss": ("pokemon-soulsilver-version", "co1z59"),
    # Gen 5
    "bw-b": ("pokemon-black-version", "co1z1x"),
    "bw-w": ("pokemon-white-version", "co1z21"),
    "b2w2-b2": ("pokemon-black-version-2", "co1z8d"),
    "b2w2-w2": ("pokemon-white-version-2", "co1z8e"),
    # Gen 6
    "xy-x": ("pokemon-x", "co1z8y"),
    "xy-y": ("pokemon-y", "co1z9m"),
    "oras-or": ("pokemon-omega-ruby", "cocjdd"),
    "oras-as": ("pokemon-alpha-sapphire", "cocjde"),
    # Gen 7
    "sm-s": ("pokemon-sun", "co3co7"),
    "sm-m": ("pokemon-moon", "co3co8"),
    "usum-us": ("pokemon-ultra-sun", "co1zjs"),
    "usum-um": ("pokemon-ultra-moon", "co1zjt"),
    "lgpe-lgp": ("pokemon-lets-go-pikachu", "co1zjy"),
    "lgpe-lge": ("pokemon-lets-go-eevee", "co1zjz"),
    # Gen 8
    "swsh-sw": ("pokemon-sword", "co1zk2"),
    "swsh-sh": ("pokemon-shield", "co1zk1"),
    "swsh-islearmor": ("pokemon-sword-the-isle-of-armor", "cob7zv"),
    "swsh-crowntundra": ("pokemon-sword-the-crown-tundra", "cob7zu"),
    "bdsp-bd": ("pokemon-brilliant-diamond", "co3b9t"),
    "bdsp-sp": ("pokemon-shining-pearl", "co3b9s"),
    "la": ("pokemon-legends-arceus", "co3d03"),
    # Gen 9
    "sv-s": ("pokemon-scarlet", "co5sfi"),
    "sv-v": ("pokemon-violet", "co5sfa"),
    "sv-tealmask": ("pokemon-scarlet-the-hidden-treasure-of-area-zero-part-1-the-teal-mask", "co6ldp"),
    "sv-indigodisk": ("pokemon-scarlet-the-hidden-treasure-of-area-zero-part-2-the-indigo-disk", "cobd1y"),
    "lza": ("pokemon-legends-z-a", "co9wzc"),
    "lza-megadimension": ("pokemon-legends-z-a-mega-dimension", "coag59"),
    # Gen 10
    "wiwa-wi": ("pokemon-winds", "cobo9k"),
    "wiwa-wa": ("pokemon-waves", "cobo9j"),
    # Spin-offs / apps (gen 0 in PokePC)
    "pokopia": ("pokemon-pokopia", "cobbur"),
    "pokopia-bubblybasin": ("pokemon-pokopia-bubbly-basin", "codwk1"),
    "champions": ("pokemon-champions", "co9gu3"),
    "go": ("pokemon-go", "co9gmb"),
    "home": ("pokemon-home", "co2n5b"),
}

# Sets and supersets ("Red & Blue", "Gold, Silver & Crystal", ...) have no
# cover of their own; they borrow the cover of their first edition. The
# save picker only lists single editions, so these mostly matter for
# saves created before PokePC distinguished the two.
_GROUP_COVER_SOURCE: dict[str, str] = {
    "rby": "rb-r", "rb": "rb-r",
    "gsc": "gs-g", "gs": "gs-g",
    "rse": "rs-r", "rs": "rs-r",
    "frlg": "frlg-fr",
    "dppt": "dp-d", "dp": "dp-d",
    "hgss": "hgss-hg",
    "bwb2w2": "bw-b", "bw": "bw-b", "b2w2": "b2w2-b2",
    "xy": "xy-x",
    "oras": "oras-or",
    "smusum": "sm-s", "sm": "sm-s", "usum": "usum-us",
    "lgpe": "lgpe-lgp",
    "swsh": "swsh-sw",
    "bdsp": "bdsp-bd",
    "sv": "sv-s",
    "wiwa": "wiwa-wi",
}


def cover_image_url(image_id: str) -> str:
    return _IMAGE_URL.format(image_id=image_id)


def resolve_cover_url(game_id: str) -> str | None:
    """Cover URL for a PokePC game id, or None if no cover is mapped."""
    entry = IGDB_COVERS.get(_GROUP_COVER_SOURCE.get(game_id, game_id))
    if not entry:
        return None
    return cover_image_url(entry[1])


def apply_cover_urls(db: Session) -> int:
    """Write the mapped cover URL into every Game row that differs.

    Runs on startup and after each sync, so a deploy alone is enough to
    roll out a changed mapping - no manual re-sync needed. Returns the
    number of rows changed; does not commit.
    """
    from .models import Game

    changed = 0
    for game in db.query(Game).all():
        url = resolve_cover_url(game.id)
        if game.cover_url != url:
            game.cover_url = url
            changed += 1
    unmapped = [g.id for g in db.query(Game.id).all() if resolve_cover_url(g.id) is None]
    if unmapped:
        logger.warning("No cover mapped for: %s (add them to app/covers.py)", ", ".join(unmapped))
    return changed


def apply_cover_urls_on_startup() -> None:
    """apply_cover_urls() in its own session; never lets a failure block boot."""
    from .database import SessionLocal

    db = SessionLocal()
    try:
        changed = apply_cover_urls(db)
        db.commit()
        if changed:
            logger.info("Updated cover URLs for %d games", changed)
    except Exception:
        db.rollback()
        logger.exception("Could not apply cover URLs on startup")
    finally:
        db.close()
