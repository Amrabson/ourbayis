"""Registry v6, the guest's page: gifts come first, the store's own menu stays off it, details live in the gift window."""
import re

from conftest import BASE
from test_p2 import _claim, _couple_with_catalog_items


def _page(app_module, slug, lang="en"):
    return app_module.app.test_client().get(f"/r/{slug}?lang={lang}").get_data(as_text=True)


def test_gifts_come_before_the_explanations_and_the_cash_card(client, app_module):
    reg, _ = _couple_with_catalog_items(client, app_module, ["stand-mixer", "towel-set"])
    html = _page(app_module, reg["slug"])
    first = html.index('class="gift-card')
    assert 'class="cat-bar"' not in html
    if 'class="cash-card"' in html:
        assert first < html.index('class="cash-card"')
    assert html.index('id="gifts"') < first


def test_the_store_menu_is_still_on_the_shop_pages(client):
    assert "cat-bar" in client.get("/catalog").get_data(as_text=True)


def test_each_card_has_one_plain_button_named_after_its_gift(client, app_module):
    reg, items = _couple_with_catalog_items(client, app_module, ["stand-mixer", "towel-set"])
    for lang, word in (("en", "Gift this"), ("he", None)):
        html = _page(app_module, reg["slug"], lang)
        labels = re.findall(r'class="[^"]*gift-cta[^"]*".*?aria-label="([^"]+)"', html, re.S)
        assert len(labels) >= 2 and len(set(labels)) == len(labels)      # a screen reader can tell them apart
        if word:
            assert all(word in x for x in labels[:2])


def test_phone_grid_is_two_across_only_on_the_registry():
    css = (BASE / "static" / "style.css").read_text(encoding="utf-8")
    # half the width each, one only when 8rem is more than that (large text, 2026-12-29)
    assert re.search(r"\.reg-body \.gift-grid \{[^}]*minmax\(min\(100%, max\(8rem, 50% - 6px\)\), 1fr\)", css)


def test_taken_gifts_go_to_the_end(client, app_module):
    reg, items = _couple_with_catalog_items(client, app_module, ["stand-mixer", "towel-set", "electric-kettle"])
    order = lambda: re.findall(r'<(?:article|div|li)[^>]*class="gift-card[^>]*id="item-(\d+)"|id="item-(\d+)"[^>]*class="gift-card', _page(app_module, reg["slug"]))
    before = ["".join(x) for x in order()]
    assert len(before) == 3
    _claim(app_module, reg["slug"], int(before[0]))
    assert ["".join(x) for x in order()] == before[1:] + before[:1]
