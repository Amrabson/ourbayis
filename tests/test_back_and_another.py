# -*- coding: utf-8 -*-
"""One gift, then Back, then another (2026-12-29). A phone brings the registry back as it was left, with the same hidden key in its
forms, and the key alone said "this form was sent already": the second gift was never written down, the guest landed on the page of the
first one ("Reserved for you"), and nobody knew. The same for cash gifts, brachos, questions and a basket."""
import re
from pathlib import Path

import pytest

from conftest import get_csrf, get_form_key
from test_basket_order import _reqs, _send, shop  # noqa: F401  (a fixture)
from test_p2 import _db


@pytest.fixture
def kept(shop):  # noqa: F811
    """A guest with the registry open, and post(path, **fields) from that one page, however often."""
    guest, slug, ids = shop
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    keys = dict(csrf_token=get_csrf(page), form_key=get_form_key(page))

    def post(path, **fields):
        r = guest.post(f"/r/{slug}/{path}", data=dict(keys, **dict(dict(guest_name="Rivka", guest_email="r@example.com"), **fields)))
        assert r.status_code == 302, (path, r.status_code)
        return r.headers["Location"]
    return post, ids


def _claims():
    return [tuple(r) for r in _db().execute("SELECT i.name, c.kind, c.guest_name, c.qty, c.amount_minor FROM claims c"
                                            " LEFT JOIN registry_items i ON i.id=c.item_id ORDER BY c.id")]


def test_the_second_gift_counts_too(kept, app_module):
    post, ids = kept
    first = post(f"claim/{ids['Kettle']}", give="buy")
    second = post(f"claim/{ids['Platta']}", give="buy")
    assert [c[0] for c in _claims()] == ["Kettle", "Platta"] and first != second
    page = app_module.app.test_client().get(second).get_data(as_text=True)
    assert "Platta" in page and "Kettle" not in page
    assert _db().execute("SELECT COUNT(*) FROM mail_outbox WHERE to_addr='a@b.com'").fetchone()[0] == 2     # the couple hears of both


def test_a_double_tap_is_still_one_gift(kept):
    post, ids = kept
    towels = dict(give="buy", qty="1", message="Mazel tov!")
    first = post(f"claim/{ids['Towels']}", **towels)
    assert post(f"claim/{ids['Towels']}", **towels) == first and len(_claims()) == 1
    assert post(f"claim/{ids['Towels']}", **dict(towels, message="Mazal tov!")) == first     # only the words changed: the same gift
    # there are four towel sets: another one from someone else is another gift
    assert post(f"claim/{ids['Towels']}", **dict(towels, guest_name="Rivka's mother")) != first and len(_claims()) == 2


def test_cash_after_a_gift_and_cash_twice(kept):
    post, ids = kept
    post(f"claim/{ids['Kettle']}", give="buy")
    first = post("cash", amount="180", currency="ILS")
    assert post("cash", amount="180", currency="ILS") == first
    assert post("cash", amount="50", currency="USD", guest_name="Bubby") != first
    assert [(c[2], c[4]) for c in _claims() if c[1] == "cash"] == [("Rivka", 18000), ("Bubby", 5000)]


def test_a_bracha_and_a_question_each(kept):
    post, ids = kept
    for who, words in (("Rivka", "Mazel tov!"), ("Rivka", "Mazel tov!"), ("Dov", "Much simcha!")):
        post("bracha", guest_name=who, message=words)
    assert [r[0] for r in _db().execute("SELECT guest_name FROM brachos ORDER BY id")] == ["Rivka", "Dov"]
    asked = [post("ask", item=str(ids[name]), body="Which colour?") for name in ("Kettle", "Kettle", "Platta")]
    assert asked[2] not in asked[:2] and _db().execute("SELECT COUNT(*) FROM questions").fetchone()[0] == 2


def test_a_second_basket_from_the_same_page(shop):  # noqa: F811
    guest, slug, ids = shop
    page = guest.get(f"/r/{slug}/basket?items={ids['Kettle']}").get_data(as_text=True)
    for names in (("Kettle", "Platta"), ("Kettle", "Platta"), ("Towels", "Lamp")):
        _send(guest, slug, [ids[n] for n in names], ["buy", "buy"], page=page)
    assert [c[0] for c in _claims()] == ["Kettle", "Platta", "Towels", "Lamp"]
    assert _db().execute("SELECT COUNT(*) FROM claim_groups").fetchone()[0] == 2


def test_a_basket_we_order_sent_twice_is_one_order(shop):  # noqa: F811
    guest, slug, ids = shop
    page = guest.get(f"/r/{slug}/basket?items={ids['Kettle']}").get_data(as_text=True)
    pair = [ids["Kettle"], ids["Platta"]]
    _send(guest, slug, pair, ["order", "order"], page=page)
    _send(guest, slug, pair, ["order", "order"], page=page)
    assert len(_reqs()) == 2 and len(_claims()) == 2


def test_the_page_comes_back_fresh(kept, shop):  # noqa: F811
    """With the script, Back to a registry something was sent from loads it again: the gift is marked as taken and its window is closed."""
    guest, slug, _ids = shop
    assert "data-fresh" in guest.get(f"/r/{slug}").get_data(as_text=True)
    js = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
    assert re.search(r'e\.persisted.*?\[data-fresh\].*?location\.reload\(\)', js, re.S)


ORDER = dict(guest_name="Rivka", guest_email="r@example.com", currency="USD", consent="1")
HOME = dict(recipient_name="Levi", street="Sorotzkin 12", city="Jerusalem")


@pytest.mark.parametrize("path, more", [("/concierge/t-kettle", HOME), ("/concierge/t-kettle?reg={slug}&ri={ri}", {}),
                                        ("/concierge/link", dict(HOME, link_url="https://www.example.co.il/p/1", link_name="Lamp", link_price="90"))])
def test_one_request_sent_twice_is_one_order(shop, path, more):  # noqa: F811
    """These forms had no key: a second press made a second order, or told the guest who had just asked for it that the gift is gone."""
    guest, slug, ids = shop
    page = guest.get(path.format(slug=slug, ri=ids["Kettle"])).get_data(as_text=True)
    hidden = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', page))
    data = dict(hidden, **ORDER, **more)
    to = [guest.post(path.split("?")[0], data=data) for _ in range(2)]
    assert [r.headers["Location"] for r in to] == ["/concierge/thanks"] * 2 and len(_reqs()) == 1
    assert "class=\"flash err" not in guest.get("/concierge/thanks").get_data(as_text=True)
    if more:   # a wrong address put right, or the same gift for another family, is another request
        guest.post(path, data=dict(data, guest_email="rivka@example.com"))
        guest.post(path, data=dict(data, recipient_name="Katz"))
        assert [(r["guest_email"], r["recipient_name"]) for r in _reqs()] == [
            ("r@example.com", "Levi"), ("rivka@example.com", "Levi"), ("r@example.com", "Katz")]
