# -*- coding: utf-8 -*-
"""Without a mouse, and on a phone held sideways (2026-12-30). Tab led to buttons that stood behind the header or a bar at the bottom, a link to "Kitchen"
stopped with that heading under the header, and the end of the open menu couldn't be reached. Gone through in Chromium, 37 pages with Tab and
Shift+Tab; what's checked here is that a new rule doesn't bring it back."""
import re
from pathlib import Path

from test_older_phones import CSS, JS, block, rules

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


def test_what_tab_leads_to_keeps_clear_of_the_header_and_the_bars():
    at = {s: b for s, b in rules(CSS) if "scroll-margin" in b}
    for kind in ("a", "button", "input", "select", "textarea", "summary", "[tabindex]"):
        assert "var(--under-head)" in at["main " + kind] and "var(--over-bar)" in at["main " + kind], kind
        if kind != "[tabindex]":
            assert "scroll-margin-bottom: 5rem" in at["dialog " + kind], kind      # over .modal-go
    assert "var(--under-head)" in at[".site-footer a"]
    root = [b for s, b in rules(CSS) if s == ":root" and "--under-head" in b]
    assert float(re.search(r"--under-head: ([\d.]+)rem", root[0]).group(1)) * 16 > 121      # the header with the row of categories


def test_links_to_a_part_of_a_public_page_stop_under_the_header():
    """The couple's own pages have a header that goes up with the page, so a smaller number does there."""
    at = {}
    for s, b in rules(CSS):
        if "scroll-margin-top" in b:
            at[s] = b
    for part in (".legal-sec", ".cmp-sec", ".item-options", ".hx-start", ".type-shelf .ideas-group-h", "#collections"):
        assert "scroll-margin-top: var(--under-head)" in at[part], part


def test_a_low_screen():
    low = rules(block("@media (max-height: 480px)"))
    assert any(s == ".site-header" and "position: relative" in b for s, b in low)
    assert any(s == ":root" and "--under-head: 1rem" in b for s, b in low)
    menu = [b for s, b in rules(CSS) if s == ".site-header .main-nav" and "max-height" in b][-1]
    assert "calc(100vh - 100%)" in menu and "calc(100dvh - 100%)" in menu and "overflow-y: auto" in menu


def test_a_pressed_plus_keeps_its_place():
    """A button that's switched off is left by the keyboard, and Tab starts from the top of the page."""
    plus = JS[JS.index("function plusState"):JS.index("var pickBar")]
    assert ".disabled" not in plus and plus.count("aria-disabled") == 3


def test_the_script_looks_after_a_press_of_tab():
    assert 'e.key === "Tab"' in JS and '{ block: "nearest", inline: "nearest" }' in JS
