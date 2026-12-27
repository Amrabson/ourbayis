# -*- coding: utf-8 -*-
"""The font comes from the site itself (2026-12-27): no page waits for, or tells, another company to be drawn."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "static" / "style.css").read_text(encoding="utf-8")
FACES = re.findall(r"@font-face\s*\{(.*?)\}", CSS, re.S)


def _covers(face, ch):
    ranges = re.search(r"unicode-range:([^;]+);", face).group(1)
    for r in ranges.replace("U+", "").split(","):
        lo, _, hi = r.strip().partition("-")
        if int(lo, 16) <= ord(ch) <= int(hi or lo, 16):
            return True
    return False


def test_the_font_files_are_here_with_their_licence():
    names = [re.search(r'url\("fonts/([\w.-]+)"\)', f).group(1) for f in FACES]
    assert len(names) == 3 and all('font-family: "Heebo"' in f and "font-display: swap" in f for f in FACES)
    for n in names:
        assert (ROOT / "static" / "fonts" / n).read_bytes()[:4] == b"wOF2"
    assert "SIL Open Font License" in (ROOT / "static" / "fonts" / "OFL.txt").read_text(encoding="utf-8")


def test_every_letter_has_one_file():
    for ch in "Aa5&é×—’“·בּתך׳״־₪łŻ ":
        assert sum(_covers(f, ch) for f in FACES) == 1, ch


@pytest.mark.parametrize("lang", ["en", "he"])
def test_pages_ask_nobody_else(client, lang):
    for url in ("/", "/how-it-works", "/login", "/catalog"):
        r = client.get(f"{url}?lang={lang}")
        html = r.get_data(as_text=True)
        assert "googleapis" not in html and "gstatic" not in html
        assert not re.search(r'<link[^>]*rel="stylesheet"[^>]*href="(?!/static/)', html)
        assert "googleapis" not in r.headers["Content-Security-Policy"] and "gstatic" not in r.headers["Content-Security-Policy"]


def test_the_two_files_every_page_needs_are_asked_for_at_once(client):
    """A preload helps only when its address is the very one in the stylesheet; otherwise the file is fetched twice."""
    html = client.get("/").get_data(as_text=True)
    asked = re.findall(r'<link rel="preload" href="/static/([^"]+)" as="font" type="font/woff2" crossorigin>', html)
    assert len(asked) == 2
    for a in asked:
        assert f'url("{a}")' in CSS
        r = client.get("/static/" + a)
        assert r.status_code == 200 and "max-age=31536000" in r.headers["Cache-Control"]
