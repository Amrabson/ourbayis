# -*- coding: utf-8 -*-
"""Phones whose browser is from before 2021 (many filtered ones are never updated), a phone's dark mode and Windows high contrast (2026-12-30).
An old browser drops a declaration it doesn't know: the x of a window stood on its heading and "Add" at the bottom of a product was cut off.
In dark mode and in high contrast there was no menu button: it was three boxes with only a background. Looked at in Chromium with such a
stylesheet; what's checked here is that a new rule doesn't bring it back."""
import re
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent
CSS = re.sub(r"/\*.*?\*/", "", (BASE / "static" / "style.css").read_text(encoding="utf-8"), flags=re.S)
JS = (BASE / "static" / "app.js").read_text(encoding="utf-8")


def block(head):
    """What stands inside `head { ... }`, a @media or @supports."""
    start = CSS.index("{", CSS.index(head)) + 1
    depth, at = 1, start
    while depth:
        depth += {"{": 1, "}": -1}.get(CSS[at], 0)
        at += 1
    return CSS[start:at - 1]


def rules(css):
    """[(selector, declarations)] of the plain rules, one for each selector of a list."""
    out = []
    for m in re.finditer(r"([^{};]+)\{([^{}]*)\}", css):
        out += [(" ".join(s.split()), m.group(2)) for s in re.split(r",(?![^(]*\))", m.group(1))]
    return out


def test_nothing_an_old_browser_drops_whole():
    """Write top/right/bottom/left, padding-left + padding-right (or -inline-start and -inline-end), and so on."""
    short = r"(?<![\w-])(inset|inset-inline|inset-block|(?:padding|margin|border)-(?:inline|block))\s*:[^;}]*"
    assert [m.group(0) for m in re.finditer(short, CSS.replace("@supports not (inset: 0)", ""))] == []


def test_a_place_from_the_start_or_the_end_is_given_once_more():
    """`inset-inline-start: 12px` needs `left: 12px`, and `right: 12px` in Hebrew, in the block for old browsers."""
    old = rules(block("@supports not (inset: 0)"))
    gone = {".plan-sheet::before", ".sheet::before", ".thanks-note.sheet::before", ".route::before", ".stamp", ".sheet-stamp",
            ".starter-page .starter-group:nth-child(even)::before"}   # the look before 2026-11-30: switched off, or in the line now
    seen = 0
    for sel, body in rules(CSS):
        for side, val in re.findall(r"inset-inline-(start|end):\s*([^;}]+)", body):
            if sel in gone:
                continue
            seen += 1
            en, he = ("left", "right") if side == "start" else ("right", "left")
            for want, which in ((en, sel), (he, 'html[dir="rtl"] ' + sel)):
                assert any(s == which and re.search(r"(?<![\w-])%s: %s" % (want, re.escape(val.strip())), b) for s, b in old), (which, want, val)
    assert seen > 10


def test_the_hidden_box_against_spam_is_no_wider_than_a_dot():
    """A form's own `input { width: 100% }` won, and the catalog and the gift page could be pushed sideways on a phone (in Hebrew the whole
    page stood 36px off). From 2026-12-29, when the box was taken back onto the page."""
    trap = next(b for s, b in rules(CSS) if s == ".hp")
    assert "width: 1px !important" in trap and "height: 1px !important" in trap


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_menu_button_is_a_drawing(client, lang):
    html = client.get("/guides?lang=" + lang).get_data(as_text=True)
    button = re.search(r'<button class="hamburger".*?</button>', html, re.S).group(0)
    assert '<use href="#i-menu"/>' in button and "<span" not in button
    lines = re.search(r'<symbol id="i-menu".*?</symbol>', html, re.S).group(0)
    assert 'stroke="currentColor"' in lines                       # the colour of the words, which both modes change
    assert not any(".hamburger" in s and "background" in b and "none" not in b for s, b in rules(CSS))


def test_what_is_chosen_can_be_seen_in_high_contrast():
    """Chosen = a black background and white words, and high contrast leaves both out."""
    there = {s for s, b in rules(block("@media (forced-colors: active)")) if "Highlight" in b}
    chosen = {s for s, b in rules(CSS) if re.search(r"background: var\(--ink\)", b) and re.search(r":checked|\[aria-(pressed|current|selected)|\.active$", s)}
    assert chosen and chosen <= there, chosen - there
    assert {".progress-fill", ".chip-fill"} <= there


def test_the_script_is_one_an_old_phone_can_read():
    """One word it doesn't know, and nothing on the page works."""
    code = re.sub(r"(?m)^\s*//.*$|/\*.*?\*/", "", JS, flags=re.S)
    code = re.sub(r"\s//[^\n]*", "", code)
    for new in (r"=>", r"\?\.[a-z\[(]", r"\?\?", r"(?m)^\s*(let|const|async)\s", r"\.replaceAll\(", r"\.at\(", r"\brequestSubmit\("):
        assert not re.search(new, code), new
    assert "function flexGap()" in JS                             # and it puts the space between things that `gap` doesn't there
