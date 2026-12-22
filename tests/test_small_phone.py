# -*- coding: utf-8 -*-
"""320px wide phones, and any page zoomed to 400% (fixed 2026-12-22): the menu button was past the edge of the screen,
and the compare and "add from the catalog" cards were wider than the phone, so the Add button was cut off."""
import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "static" / "style.css").read_text(encoding="utf-8")


def test_no_grid_column_is_wider_than_a_small_phone():
    # 280px = 320 less the page's side margins; a wider minimum has to give way: minmax(min(340px, 100%), 1fr)
    wide = [m.group(0) for m in re.finditer(r"repeat\(auto-(?:fill|fit), minmax\((\d+)px", CSS) if int(m.group(1)) > 280]
    overridden = ["repeat(auto-fill, minmax(300px"]   # .catalog-grid, only used inside .items-page, which sets its own
    assert wide == overridden


def test_small_phone_header_rules_come_after_the_wide_ones():
    wide = CSS.index(".hamburger span { background: var(--ink); }")
    small = CSS.index("@media (max-width: 350px) {\n  .site-header .brand")
    assert small > wide and ".site-header .hamburger { flex: none;" in CSS[wide:small]


def test_menu_button_sits_at_the_edge_wherever_it_shows():
    # the links fold behind the button at 1200px; without this it stood in the middle of a tablet's header
    assert "@media (max-width: 1200px) { .site-header .header-side { margin-inline-start: auto; } }" in CSS
