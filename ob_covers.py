"""Registry covers (SPEC_REGISTRY_V6.md): a drawn band across the top of a couple's page and their printed insert.

Each key has a picture, static/covers/<key>.svg, made by tools/make_covers.py to repeat sideways without a seam, and
its colours in static/style.css (.cover-<key>). `blush` is the plain page every registry had before covers. Drawings
only: no people, and nothing to upload, store or check."""

DEFAULT = "blush"
COVERS = ("blush", "rimonim", "olive", "yerushalayim", "candles", "tiles")


def clean(key):
    """A cover key from a form or an old row -> one that exists."""
    return key if key in COVERS else DEFAULT


def cover_of(reg):
    """The cover of a registry row or dict (the sample registry has no such column)."""
    try:
        return clean(reg["cover"])
    except (KeyError, IndexError):
        return DEFAULT


def has_band(key):
    return key in COVERS and key != DEFAULT
