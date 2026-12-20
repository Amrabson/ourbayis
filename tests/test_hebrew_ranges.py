"""Number ranges in Hebrew text read in the right order.

In a right-to-left line a dash between two numbers is a neutral character, so "₪200–500" shows as "500–₪200" and
"1.1–1.5 ליטר" as "1.5–1.1 ליטר". A plain hyphen joins the two numbers into one left-to-right run ("₪200-500"), but
only without a second ₪: "₪150-₪400" still flips. Checked in Chromium, 2026-12-20."""
import json
import re
from pathlib import Path

import i18n

ROOT = Path(__file__).resolve().parent.parent

FLIPS = re.compile(r"\d\s?–\s?₪?\d|\d—₪?\d|\d-₪\d")
HEBREW = re.compile(r"[\u0590-\u05FF]")


def _bad(text):
    return [m.group(0) for m in FLIPS.finditer(text)]


def test_flips_pattern():
    assert _bad("₪200–500") and _bad("₪150-₪400") and _bad("1.1–1.5 ליטר")
    assert not _bad("₪200-500") and not _bad("₪949-1,150") and not _bad("KitchenAid 5KSM125 — 4.8 ל׳")


def test_he_strings():
    bad = {k: _bad(v) for k, v in i18n.T_HE.items() if isinstance(v, str) and _bad(v)}
    assert not bad, bad


def test_hebrew_lines_in_content_modules():
    bad = []
    for name in ("guides.py", "ob_collections.py", "ob_checklist.py", "ob_quiz.py"):
        for n, line in enumerate((ROOT / name).read_text(encoding="utf-8").splitlines(), 1):
            if HEBREW.search(line) and _bad(line):
                bad.append(f"{name}:{n} {_bad(line)}")
    assert not bad, bad


def test_catalog_hebrew_fields():
    seed = json.loads((ROOT / "seed_catalog.json").read_text(encoding="utf-8"))
    bad = [(it.get("seed_key"), f, _bad(it[f])) for it in seed["items"]
           for f in ("name_he", "model_he", "notes_he") if isinstance(it.get(f), str) and _bad(it[f])]
    assert not bad, bad


def test_he_strings_with_numbers_filled_in():
    """A range built from placeholders ("₪{lo}–₪{hi}") flips once the numbers are in, even inside a .bdi span."""
    fill = re.compile(r"\{[a-z_]+\}")
    bad = {k: _bad(fill.sub("123", v)) for k, v in i18n.T_HE.items()
           if isinstance(v, str) and "{" in v and _bad(fill.sub("123", v))}
    assert not bad, bad
