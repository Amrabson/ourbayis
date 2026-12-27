# -*- coding: utf-8 -*-
"""A registry with nothing left to give (2026-12-27): the couple hears it in the email about the last gift, and a guest gets what they can
still do instead of filters over an empty list."""
import json
import re
from html import unescape

import pytest

import i18n
from conftest import get_csrf, get_form_key
from test_basket_order import _open, _post, _send, shop  # noqa: F401  (a fixture)
from test_p2 import _db

LAST = {"en": "Every gift on your registry is now taken", "he": "כל המתנות ברשימה שלכם נלקחו"}


def _run(sql, *args):
    db = _db()
    db.execute(sql, args)
    db.commit()


def _page(guest, slug, lang="en"):
    html = guest.get(f"/r/{slug}?lang={lang}").get_data(as_text=True)
    return html.split("<main")[1].split("</main>")[0]


def _reserve(guest, slug, item_id, **kw):
    page = guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    r = guest.post(f"/r/{slug}/claim/{item_id}", data=dict(dict(csrf_token=get_csrf(page), form_key=get_form_key(page), guest_name="Aunt Malka",
                                                                give="buy"), **kw))
    assert r.status_code == 302


def _to_couple():
    return [r["body"] for r in _db().execute("SELECT body FROM mail_outbox WHERE to_addr='a@b.com' ORDER BY id")]


def _take_all(ids, but=()):
    for name, i in ids.items():
        if name not in but:
            _run("INSERT INTO claims (registry_id, item_id, kind, qty, status, guest_name) SELECT registry_id, id, 'item', qty_wanted, 'reported',"
                 " 'X' FROM registry_items WHERE id=?", i)


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_email_about_the_last_gift_says_so(shop, lang):  # noqa: F811
    guest, slug, ids = shop
    _run("UPDATE users SET lang=?", lang)
    _take_all(ids, but=("Kettle", "Lamp"))
    _reserve(guest, slug, ids["Lamp"])
    assert LAST[lang] not in _to_couple()[-1]                    # the kettle is still there
    _reserve(guest, slug, ids["Kettle"])
    last = _to_couple()[-1]
    assert LAST[lang] in last and "/registry/items" in last.split(LAST[lang])[1]
    assert ("lang=he#add-more" in last) == (lang == "he")


def test_it_says_so_after_a_basket_an_order_and_the_money_for_a_gift_too(shop):  # noqa: F811
    guest, slug, ids = shop
    _take_all(ids, but=("Kettle", "Platta", "Lamp"))
    _post(guest, slug, [ids["Kettle"], ids["Lamp"]], ["buy", "buy"])
    assert LAST["en"] not in _to_couple()[-1]
    _send(guest, slug, [ids["Platta"]], ["order"])
    assert "Platta" in _to_couple()[-1] and LAST["en"] in _to_couple()[-1]
    _run("DELETE FROM claims WHERE item_id=?", ids["Lamp"])
    _reserve(guest, slug, ids["Lamp"], give="cash")
    assert LAST["en"] in _to_couple()[-1]


def test_not_after_the_simcha(shop):  # noqa: F811
    guest, slug, ids = shop
    _run("UPDATE registries SET event_date='2020-01-01'")
    _take_all(ids, but=("Lamp",))
    _reserve(guest, slug, ids["Lamp"])
    assert "Lamp" in _to_couple()[-1] and LAST["en"] not in _to_couple()[-1]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_guest_sees_what_they_can_still_do(shop, lang):  # noqa: F811
    guest, slug, ids = shop
    t = i18n.T_HE if lang == "he" else i18n.T_EN
    page = _page(guest, slug, lang)
    assert 'id="reg-controls"' in page and "data-fit" in page and "reg-none" not in page
    _take_all(ids)
    page = _page(guest, slug, lang)
    box = unescape(re.search(r'<div class="empty-note reg-none">.*?</div>\s*</div>', page, re.S).group(0))
    assert t["reg_all_taken"] in box and t["else_b"] in box
    assert f'href="/r/{slug}/something-else"' in box and 'data-modal="cash-modal"' in box
    assert 'id="reg-controls"' not in page and "data-fit" not in page and "reg-filter-toggle" not in page
    assert page.count("/something-else") == 1                   # said once, not again under the gifts
    assert 'id="reg-taken" open' in page                         # what was given is still there to see


def test_a_registry_with_no_gifts_yet_offers_the_same(shop):  # noqa: F811
    guest, slug, _ids = shop
    _run("UPDATE registry_items SET archived=1")
    page = unescape(_page(guest, slug))
    assert i18n.T_EN["reg_empty"] in page and "/something-else" in page and page.count('class="empty-note reg-none"') == 1


def test_only_what_the_couple_allows(shop):  # noqa: F811
    guest, slug, ids = shop
    _take_all(ids)
    _run("UPDATE registries SET preferences_json=?, paypal_url=''", json.dumps(dict(no_else=1)))
    page = _page(guest, slug)
    assert "reg-none" in page and "/something-else" not in page and "cash-modal" not in page and "reg-none-do" not in page


def test_the_couple_looking_at_it_is_sent_to_add_more(shop, client):  # noqa: F811
    _guest, slug, ids = shop
    _take_all(ids)
    page = _page(client, slug)
    assert 'href="/registry/items#add-more"' in page and "/something-else" not in page
