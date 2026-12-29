# -*- coding: utf-8 -*-
"""Large text (2026-12-29): a phone set to big letters, or a page zoomed far in, as grandparents have it. The menu button was past the edge of
the screen on every page, and the registry's "5 of 8 gifts" stood one word to a line. Measured in Chromium at 200% text on 375px and with 250px
left of the page; what's here keeps the rules that made it fit."""
import re
from pathlib import Path

from test_basket_order import shop  # noqa: F401  (a fixture)

CSS = (Path(__file__).resolve().parent.parent / "static" / "style.css").read_text(encoding="utf-8")


def _rules(selector):
    return " ".join(re.findall(r"(?:^|[}\s])" + re.escape(selector) + r" \{([^}]*)\}", CSS))


def test_the_header_wraps_and_its_menu_opens_below_it():
    assert "flex-wrap: wrap" in _rules(".site-header .header-inner") and "position: relative" in _rules(".site-header .header-inner")
    assert "top: 100%" in _rules(".site-header .main-nav")      # not a fixed height: over the menu button when the header has two rows


def test_two_cards_across_only_while_they_fit():
    two = "grid-template-columns: repeat(auto-fill, minmax(min(100%, max(8rem, 50% - 6px)), 1fr))"
    assert two in _rules(".reg-body .gift-grid") and two in _rules(".gift-grid:has(> .gift-card-shop)")
    assert "min-inline-size: 0" in _rules(".basket-give") and "flex-wrap: wrap" in _rules(".hx-row-head")


def test_how_far_along_stands_beside_the_button_or_above_it(shop):  # noqa: F811
    guest, slug, _ids = shop
    for lang in ("en", "he"):
        html = guest.get(f"/r/{slug}?lang={lang}").get_data(as_text=True)
        far = html.split('<div class="reg-hero-far">')[1].split('<div class="reg-hero-ctas">')[0]
        assert 'class="progress-label"' in far and far.count("<div") + 1 == far.count("</div>")
    assert re.search(r"flex: 1 1 7rem", _rules(".reg-hero-far")) and "flex-wrap: wrap" in _rules(".reg-hero-card")
