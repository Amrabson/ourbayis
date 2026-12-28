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
    page = _html(c, "/admin/concierge/%d" % ids[1])
    assert "Change it for the other 1 of this store order too" in page and "Came in the same delivery" not in page
    c.post("/admin/concierge/%d/ordered" % ids[1], data=dict(csrf_token=tok, store_order_ref="B3", all="1"))   # the number was mistyped
    assert [x["store_order_ref"] for x in _rows()] == ["A1", "B3", "B3"]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_pages_show(shop, app_module, lang):  # noqa: F811
    c = app_module.app.test_client()
    for url in ("/send/several", "/send/several/" + _slug(app_module)):
        assert c.get(url + "?lang=" + lang).status_code == 200
    assert "/send/several" in _html(c, "/send")


# ---- followed as one order (scheduled run, 2026-12-27)
def _status(m, req_id):
    return _html(m.app.test_client(), "/o/" + _track(m, req_id))


def _update(page, key):
    """(subject, text) of an email the admin page offers."""
    part = page.split('id="update-%s"' % key)[1]
    return (unescape(re.search(r'<strong>Subject:</strong> <span dir="auto">(.*?)</span>', part).group(1)),
            unescape(re.search(r"<textarea[^>]*>(.*?)</textarea>", part, re.S).group(1)))


def test_the_new_price_email_has_the_total_the_guest_is_asked_to_agree_to(shop, app_module):  # noqa: F811
    m = app_module
    _order(m)
    rows = _rows()
    new = rows[0]["item_price_nis"] + 100
    _run("UPDATE catalog_items SET price_nis=? WHERE id=?", new, rows[0]["catalog_id"])
    c = m.app.test_client()
    admin_login(c)
    total = "₪{:,}".format(sum(new + x["delivery_nis"] + m._homes_fee(new, i == 0) for i, x in enumerate(rows)))
    for r in rows:
        assert total in _update(_html(c, "/admin/concierge/%d" % r["id"]), "price")[1] and total in _status(m, r["id"])


def test_the_emails_say_which_home(shop, app_module):  # noqa: F811
    m = app_module
    _order(m)
    a, b, d = [x["id"] for x in _rows()]
    _run("UPDATE concierge_requests SET status='paid'")
    c = m.app.test_client()
    admin_login(c)
    tok = get_csrf(_html(c, "/admin"))
    c.post("/admin/concierge/%d/ordered" % a, data=dict(csrf_token=tok, store_order_ref="A1"))
    assert "(for Levi family, Jerusalem)" in _update(_html(c, "/admin/concierge/%d" % a), "ordered")[0]
    # two homes in one order at the store: one email for both
    c.post("/admin/concierge/%d/ordered" % b, data=dict(csrf_token=tok, store_order_ref="B2", all="1"))
    subject, text = _update(_html(c, "/admin/concierge/%d" % b), "ordered")
    assert "(for 2 homes)" in subject and "B2" in text
    before = len(_run("SELECT 1 FROM mail_outbox"))
    c.post("/admin/concierge/%d/send/ordered" % b, data=dict(csrf_token=tok))
    assert len(_run("SELECT 1 FROM mail_outbox")) == before + 1
    assert "packet-sent" in _html(c, "/admin/concierge/%d" % d).split('id="update-ordered"')[1][:300]
    _run("UPDATE concierge_requests SET status='delivered' WHERE id=?", d)
    subject, text = _update(_html(c, "/admin/concierge/%d" % d), "delivered")
    assert "(for Katz, Beit Shemesh)" in subject and "Ben Zakai" not in text


def test_the_order_page_shows_all_the_homes(shop, app_module):  # noqa: F811
    m = app_module
    _order(m)
    rows = _rows()
    a, b, d = [x["id"] for x in rows]
    page = _status(m, a)
    assert "Total for all 3 gifts: ₪{:,}".format(sum(m._concierge_total(x) for x in rows)) in page
    assert "Delivered</span>" not in page.split('class="track-with"')[1].split("</ul>")[0]
    _run("UPDATE concierge_requests SET status='delivered' WHERE id=?", b)
    _run("UPDATE concierge_requests SET status='ordered' WHERE id IN (?, ?)", a, d)
    page = _status(m, a)
    others = page.split('class="track-with"')[1].split("</ul>")[0]
    assert others.count("Delivered</span>") == 1 and others.count("Ordered from") == 1 and "Total for all" not in page


def test_after_taking_a_home_off_the_others_are_still_there(shop, app_module):  # noqa: F811
    m = app_module
    _order(m)
    a, b, d = [x["id"] for x in _rows()]
    c = m.app.test_client()

    def off(req_id):
        url = "/o/" + _track(m, req_id)
        return c.post(url + "/cancel", data=dict(csrf_token=get_csrf(_html(c, url))), follow_redirects=True).get_data(as_text=True)

    page = off(a)
    assert "That home is off the list" in page and "Katz, Beit Shemesh" in page and "Cohen, Bnei Brak" in page
    assert "Total for both gifts" in _status(m, d)
    _run("UPDATE concierge_requests SET status='quoted', pay_link='https://example.com/p'")
    _run("UPDATE concierge_requests SET status='cancelled' WHERE id=?", a)
    assert "email you the new total" in off(b)
    last = _status(m, d)                                                # the only one left
    assert "The others stay as they are" not in last and "Cancel my request" in last
    assert "Your request is cancelled" in off(d)


def test_a_lost_link_comes_back_once_for_the_whole_order(shop, app_module):  # noqa: F811
    m = app_module
    many = "\n".join("Fam %d, Herzl %d, Jerusalem" % (i, i) for i in range(1, 26))
    c, _r, _s = _order(m)
    _order(m, paste=many)
    first = _rows()[0]["id"]
    page = _html(c, "/concierge/find")
    c.post("/concierge/find", data=dict(csrf_token=get_csrf(page), email="avi@example.com"))
    body = _run("SELECT body FROM mail_outbox ORDER BY id DESC LIMIT 1")[0]["body"]
    assert "to 25 homes" in body and "to 3 homes" in body and body.count("/o/") == 2 and _track(m, first) in body


def test_a_home_can_be_removed_without_script(shop, app_module):  # noqa: F811
    c, url = app_module.app.test_client(), "/send/several/" + _slug(app_module)
    page = _post(c, url, do="more", paste=PASTE).get_data(as_text=True)
    assert "Home 1" in page and 'value="drop-1"' in page
    tok, rows = get_csrf(page), ob_homes.parse(PASTE)
    d = {"h_" + k: [r[k] for r in rows] for k in ob_homes.FIELDS}
    page = c.post(url, data=dict(d, csrf_token=tok, do="drop-1")).get_data(as_text=True)
    assert "Levi family" in page and "Katz" in page and "Cohen" not in page
    assert c.post(url, data=dict(d, csrf_token=tok, do="drop-99")).status_code == 200
    assert c.post(url, data=dict(d, csrf_token=tok, do="drop-x")).status_code == 200
