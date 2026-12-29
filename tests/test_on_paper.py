# -*- coding: utf-8 -*-
"""Printed pages (2026-12-29). To see one: Chromium's page.pdf(), in both languages. What went wrong there and is checked here: a box far
off the screen made a Hebrew page come out half its size with the other half missing, and the bars at the bottom of the screen were
printed on every sheet, over the text."""
import re
from pathlib import Path

from conftest import add_item, create_registry, signup

CSS = re.sub(r"/\*.*?\*/", "", (Path(__file__).resolve().parent.parent / "static" / "style.css").read_text(encoding="utf-8"), flags=re.S)
PAPER = CSS[CSS.rindex("@media print"):]


def test_nothing_is_hidden_by_moving_it_off_the_page():
    """In a right-to-left page `inset-inline-start: -9999px` makes the page that much wider on paper."""
    assert not re.findall(r"(?:left|right|inset[\w-]*|text-indent|margin[\w-]*|translate\w*\()\s*:?\s*-\d{4,}px", CSS)
    trap = re.search(r"\.hp \{([^}]*)\}", CSS).group(1)
    assert "clip-path: inset(50%)" in trap and "width: 1px" in trap and "opacity: 0" in trap


def test_the_print_rules_come_last():
    """They change what earlier rules say, so nothing may follow them."""
    assert CSS.rstrip().endswith("}") and PAPER.count("{") == PAPER.count("}")
    hidden = PAPER[:PAPER.index("display: none !important")]
    for bar in (".basket-bar", ".item-bar", ".starter-bar", ".cat-bar", ".flash-toast", ".btn:not(.pay-btn)", ".reg-controls"):
        assert bar in hidden, bar


def test_every_bar_that_stays_on_the_screen_is_off_the_paper():
    fixed = {c for sel in re.findall(r"([^{}]+)\{[^{}]*position: fixed", CSS) for c in re.findall(r"\.([\w-]+)\s*(?:,|$)", sel.strip())}
    assert fixed, "no fixed bars found"
    assert not [c for c in fixed if "." + c not in PAPER and c not in ("flash", "modal")], fixed


def test_the_registry_says_where_it_is(client):
    """Somebody prints it for a grandmother, who then asks where to look."""
    signup(client)
    create_registry(client, title="Our Home")
    add_item(client)
    slug = re.search(r"/r/([\w-]+)", client.get("/dashboard").get_data(as_text=True)).group(1)
    page = client.get("/r/" + slug).get_data(as_text=True)
    assert re.search(r'<p class="print-only"><bdi>[^<]*/r/%s</bdi></p>' % slug, page)
    assert ".print-only { display: none; }" in CSS and "print-only" not in client.get("/sample").get_data(as_text=True)


def test_two_inserts_fit_beside_each_other(client):
    """2 cards and the gap, on A4 with margins of 12.7mm (Firefox)."""
    signup(client)
    create_registry(client)
    page = client.get("/dashboard/print").get_data(as_text=True)
    card = float(re.search(r"\.insert-card \{\s*width: ([\d.]+)cm", page).group(1))
    gap = float(re.search(r"flex-wrap: nowrap; gap: ([\d.]+)mm", page).group(1))
    assert page.count('class="insert-card"') == 2 and 2 * card + gap / 10 <= 21 - 2 * 1.27


def test_a_card_printed_from_the_browsers_menu_is_not_an_empty_frame(client):
    """The picture is made by the page's own button. Without it the canvas is what's printed."""
    page = client.get("/card").get_data(as_text=True)
    assert re.search(r'<canvas id="card-canvas"[^>]*></canvas>\s*<img id="card-print-img" alt="" hidden>', page)
    assert "#card-canvas:has(+ #card-print-img:not([hidden]))" in CSS and "#card-canvas, #card-print-img:not([hidden]) { display: block; width: 12cm" in CSS
    assert not re.search(r"[,}]\s*\.card-show canvas[^{]*\{ display: none", CSS)
