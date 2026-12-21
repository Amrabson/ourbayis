# -*- coding: utf-8 -*-
"""The homepage sections taken out in v7 (the promise strip, the room mosaic, the tool cards, "Room by room", the dark
band, the numbered steps) left about 9KB of rules in style.css that no page used. They were removed on 2026-12-22;
this keeps homepage ("hx-") and room classes from piling up again without a page that uses them."""
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
# built in templates from a variable ("room-hit-{{ room }}", "hx-tile-{{ loop.index }}")
DYNAMIC = ("room-hit-", "hx-tile-")


def _used_text():
    parts = [p.read_text(encoding="utf-8") for p in (BASE / "templates").glob("*.html")]
    parts += [(BASE / n).read_text(encoding="utf-8") for n in ("static/app.js", "app.py", "tools/make_og_cards.py")]
    return "\n".join(parts)


def test_homepage_and_room_classes_in_the_stylesheet_are_used():
    css = re.sub(r"/\*.*?\*/", "", (BASE / "static" / "style.css").read_text(encoding="utf-8"), flags=re.S)
    classes = set(re.findall(r"\.((?:hx|rooms?)-[\w-]+)", css))
    used = _used_text()
    dead = sorted(c for c in classes
                  if not c.startswith(DYNAMIC) and not re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(c), used))
    assert not dead, dead


def test_removed_sections_have_no_rules_left():
    css = (BASE / "static" / "style.css").read_text(encoding="utf-8")
    for gone in (".hx-strip", ".hx-mosaic", ".hx-tool", ".hx-band", ".rooms-nav", ".room-panel", ".hx-steps"):
        assert gone not in css, gone
