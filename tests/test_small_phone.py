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


def test_phone_header_is_one_row_and_the_currency_is_in_the_menu(client, app_module):
    """With the magnifier (v8) the header no longer fit a phone: it took two rows, and the open menu covered its own button."""
    app_module.ob_money._apply({"USD": 3.7, "GBP": 4.7, "ZAR": 0.2}, "2026-12-20", "test")
    for lang, word in (("en", "Currency"), ("he", "מטבע")):
        html = client.get(f"/guides?lang={lang}").get_data(as_text=True)
        nav = html.split('id="main-nav"')[1].split("</nav>")[0]
        assert 'class="nav-cur"' in nav and word in nav and '<option value="GBP"' in nav
    phone = CSS[CSS.index("@media (max-width: 520px) {\n  .site-header .header-side .cur-form"):]
    assert ".nav-cur { display: block; }" in phone[:400]
    assert ".site-header .header-inner { flex-wrap: wrap; }" not in CSS      # only while the search box is open


def test_currency_from_the_menu_works_without_the_long_list(client):
    nav = client.get("/guides").get_data(as_text=True).split('id="main-nav"')[1].split("</nav>")[0]
    assert '<option value="ILS"' in nav and '<option value="USD"' in nav
