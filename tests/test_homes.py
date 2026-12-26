# -*- coding: utf-8 -*-
"""One gift to several homes (2026-12-26): /send/several, the pasted list, one order row for each home."""
import re
from html import unescape

import ob_homes
import pytest
from test_basket_order import shop  # noqa: F401  (a fixture)
from test_p1 import admin_login, get_csrf
from test_p2 import _db

PASTE = "Levi family, Herzl 12, apt 3, Jerusalem, 052-1234567\nCohen, Rashi 5, Bnei Brak, 0501234567\nKatz, Ben Zakai 8, Beit Shemesh"


def _run(sql, *args):
    db = _db()
    try:
        return db.execute(sql, args).fetchall()
    finally:
        db.commit()
        db.close()


def _html(c, url):
    return c.get(url).get_data(as_text=True)


def _post(c, url, **kw):
    page = _html(c, url)
    return c.post(url, data=dict(csrf_token=get_csrf(page), form_key=re.search(r'name="form_key" value="([^"]+)"', page).group(1), **kw))


def _slug(m):
    return re.search(r'/send/several/([\w-]+)"', _html(m.app.test_client(), "/send/several")).group(1)


def _order(m, paste=PASTE, **kw):
    c, url = m.app.test_client(), "/send/several/" + _slug(m)
    step2 = _post(c, url, do="next", paste=paste).get_data(as_text=True)
    packed = unescape(re.search(r'<textarea name="list" hidden>(.*?)</textarea>', step2, re.S).group(1))
    d = dict(do="send", list=packed, guest_name="Avi", guest_email="avi@example.com", currency="USD", consent="1", note="Good Yom Tov")
    r = _post(c, url, **dict(d, **kw))
    return c, r, step2


def _rows():
    return _run("SELECT * FROM concierge_requests ORDER BY id")


@pytest.mark.parametrize("line,want", [
    ("Levi\tHerzl 12\t3\tJerusalem\t521234567", ("Levi", "Herzl 12", "3", "Jerusalem", "0521234567")),
    ("Cohen, Rashi 5, apt 3, floor 2, Bnei Brak, 050-1234567", ("Cohen", "Rashi 5", "apt 3, floor 2", "Bnei Brak", "050-1234567")),
    ("משפחת לוי, הרצל 12, ירושלים", ("משפחת לוי", "הרצל 12", "", "ירושלים", "")),
    ("Katz, Ben Gurion, 14, Beit Shemesh, 9905101, Israel", ("Katz", "Ben Gurion 14", "", "Beit Shemesh", "")),
    ("Gold, Jerusalem", ("Gold", "", "", "Jerusalem", "")),
    ("Gold, Herzl 1", ("Gold", "Herzl 1", "", "", ""))])
def test_a_pasted_line(line, want):
    assert tuple(ob_homes.parse("Name, Street, City, Phone\n" + line)[0].values()) == want


def test_the_list_survives_the_form_and_a_home_counts_once():
    rows = ob_homes.parse(PASTE + "\nKATZ, Ben Zakai 8, Beit Shemesh\n\n")
    assert len(rows) == 4 and len(ob_homes.tidy(rows)) == 3
    assert ob_homes.unpack(ob_homes.pack(rows).replace("\n", "\r\n")) == rows


def test_from_the_list_to_the_order(shop, app_module):  # noqa: F811
    m = app_module
    c, r, step2 = _order(m)
    assert "to 3 homes" in step2 and "Rashi 5" in step2
    assert r.status_code == 302
    rows = _rows()
    assert [x["recipient_name"] for x in rows] == ["Levi family", "Cohen", "Katz"]
    assert {x["together"] for x in rows} == {rows[0]["id"]} and all(x["homes"] == 1 and x["qty"] == 1 for x in rows)
    price = rows[0]["item_price_nis"]
    assert [x["fee_nis"] for x in rows] == [m.concierge_fee(price)] + [m._homes_fee(price, False)] * 2
    assert m._homes_fee(price, False) < m.concierge_fee(price)            # the more homes, the less each
    assert len({x["delivery_nis"] for x in rows}) == 1                    # a delivery to every one
    total = sum(x["item_price_nis"] + x["fee_nis"] + x["delivery_nis"] for x in rows)
    thanks = _html(c, "/concierge/thanks")
    assert "{:,}".format(total) in step2 and "{:,}".format(total) in thanks and "Katz, Beit Shemesh" in thanks
    mails = {x["to_addr"]: x["body"] for x in _run("SELECT * FROM mail_outbox")}
    assert "each of the 3 homes" in mails["avi@example.com"] and "Rashi" not in mails["avi@example.com"]


def test_what_is_missing_is_marked_and_nothing_is_lost(shop, app_module):  # noqa: F811
    c, url = app_module.app.test_client(), "/send/several/" + _slug(app_module)
    r = _post(c, url, do="next", paste="Levi, Herzl 12, Jerusalem\nGold, Jerusalem")
    page = r.get_data(as_text=True)
    assert r.status_code == 400 and page.count("is-bad") == 1 and page.count('aria-invalid="true"') == 1 and 'value="Herzl 12"' in page
    assert "at least two homes" in _post(c, url, do="next", paste="Levi, Herzl 12, Jerusalem").get_data(as_text=True)
    many = "\n".join("Fam %d, Herzl %d, Jerusalem" % (i, i) for i in range(1, ob_homes.MAX + 2))
    assert _post(c, url, do="next", paste=many).status_code == 400
    assert not _rows()


def test_the_form_sent_twice_is_one_order(shop, app_module):  # noqa: F811
    c, url = app_module.app.test_client(), "/send/several/" + _slug(app_module)
    d = dict(csrf_token=get_csrf(_html(c, url)), form_key="same", do="send", list=ob_homes.pack(ob_homes.parse(PASTE)), guest_name="Avi",
             guest_email="avi@example.com", currency="USD", consent="1")
    assert c.post(url, data=d).status_code == 302 and c.post(url, data=d).status_code == 302
    assert len(_rows()) == 3


def test_cancelling_one_home_leaves_the_others_their_delivery(shop, app_module):  # noqa: F811
    m = app_module
    _c, _r, _s = _order(m)
    rows = _rows()
    url = "/o/" + _track(m, rows[1]["id"])
    c = m.app.test_client()
    page = _html(c, url)
    assert "The other homes" in page and "Katz, Beit Shemesh" in page and "Rashi" not in page
    c.post(url + "/cancel", data=dict(csrf_token=get_csrf(page)))
    after = _rows()
    assert [x["status"] for x in after] == ["new", "cancelled", "new"]
    assert [x["delivery_nis"] for x in after] == [x["delivery_nis"] for x in rows]


def _track(m, req_id):
    with m.app.test_request_context("/"):
        return m.concierge_track_token(req_id)


def test_a_new_price_is_asked_once_for_every_home(shop, app_module):  # noqa: F811
    m = app_module
    _order(m)
    rows = _rows()
    new = rows[0]["item_price_nis"] + 10
    _run("UPDATE catalog_items SET price_nis=? WHERE id=?", new, rows[0]["catalog_id"])
    c, url = m.app.test_client(), "/o/" + _track(m, rows[2]["id"])
    page = _html(c, url)
    total = sum(new + x["delivery_nis"] + m._homes_fee(new, i == 0) for i, x in enumerate(rows))
    assert "₪{:,}".format(total) in page
    c.post(url + "/answer", data=dict(csrf_token=get_csrf(page), price=new, answer="yes"))
    after = _rows()
    assert {x["item_price_nis"] for x in after} == {new}
    assert sum(x["item_price_nis"] + x["delivery_nis"] + x["fee_nis"] for x in after) == total


def test_the_admin_goes_from_home_to_home(shop, app_module):  # noqa: F811
    m = app_module
    _order(m)
    ids = [x["id"] for x in _rows()]
    c = m.app.test_client()
    admin_login(c)
    page = _html(c, "/admin/concierge/%d" % ids[0])
    assert "One gift to 3 homes" in page and "Copy the list" in page and "Ben Zakai 8" in page
    _run("UPDATE concierge_requests SET status='paid'")
    home = _html(c, "/admin")
    assert home.count("Paid: order it (3 homes)") == 1
    tok = get_csrf(page)
    r = c.post("/admin/concierge/%d/ordered" % ids[0], data=dict(csrf_token=tok, store_order_ref="A1"))
    assert "/admin/concierge/%d" % ids[1] in r.headers["Location"]
    c.post("/admin/concierge/%d/ordered" % ids[1], data=dict(csrf_token=tok, store_order_ref="B2", all="1"))
    assert [(x["status"], x["store_order_ref"]) for x in _rows()] == [("ordered", "A1"), ("ordered", "B2"), ("ordered", "B2")]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_pages_show(shop, app_module, lang):  # noqa: F811
    c = app_module.app.test_client()
    for url in ("/send/several", "/send/several/" + _slug(app_module)):
        assert c.get(url + "?lang=" + lang).status_code == 200
    assert "/send/several" in _html(c, "/send")
