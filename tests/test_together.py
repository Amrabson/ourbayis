# -*- coding: utf-8 -*-
"""Friends give one gift together (2026-12-26): /together/new, the page friends open, the organizer's own page."""
import re
from html import unescape

import i18n
import pytest
from test_basket_order import shop  # noqa: F401  (a fixture)
from test_p1 import get_csrf
from test_p2 import _db


def _run(sql, *args):
    db = _db()
    try:
        return db.execute(sql, args).fetchall()
    finally:
        db.commit()
        db.close()


def _html(c, url):
    r = c.get(url)
    return r.get_data(as_text=True)


def _form(c, url):
    page = _html(c, url)
    d = dict(csrf_token=get_csrf(page), form_key=re.search(r'name="form_key" value="([^"]+)"', page).group(1))
    d.update(re.findall(r'type="hidden" name="(set|pick|gift|to|reg|ri)" value="([^"]*)"', page))
    d["item"] = re.findall(r'type="hidden" name="item" value="(\d+)"', page)
    return d


def _start(c, url="/together/new?set=baking", **kw):
    d = dict(_form(c, url), name="Dovid", email="dovid@example.com", currency="USD", pay="paypal.me/dovidexample", **kw)
    return c.post("/together/new", data=d)


def _links(c, r):
    mine = r.headers["Location"]
    return mine, re.search(r"/together/[\w.-]+", re.search(r'data-copy="([^"]+)"', _html(c, mine)).group(1)).group(0)


def _in(m, friends, name, amount, **kw):
    c = m.app.test_client()
    r = c.post(friends, data=dict(csrf_token=get_csrf(_html(c, friends)), name=name, amount=amount, **kw))
    return c, r


def test_from_the_link_to_the_order(shop, app_module):  # noqa: F811
    m, org = app_module, app_module.app.test_client()
    mine, friends = _links(org, _start(org, mine="40"))
    c, _r = _in(m, friends, "Sara", "36.50")
    page = _html(c, friends)
    assert "paypal.me/dovidexample/36.50USD" in page and "In so far" in page and "Dovid" in page and "Sara" in page
    assert "$40" not in page                                       # others' amounts are the organizer's business
    c.post(friends, data=dict(csrf_token=get_csrf(page), name="Sara", amount="36.50"))   # sent twice
    assert len(_run("SELECT 1 FROM pool_people")) == 2
    page = _html(org, mine)
    assert "$76.50 of $" in page and page.count('class="tog-paid"') == 1
    who = _run("SELECT id FROM pool_people WHERE name='Sara'")[0]["id"]
    org.post(mine, data=dict(csrf_token=get_csrf(page), do="paid", who=who))
    assert "Dovid has your part" in _html(c, friends)
    c.post(friends, data=dict(csrf_token=get_csrf(page), do="leave"))   # paid: only the organizer takes them off now
    assert len(_run("SELECT 1 FROM pool_people")) == 2
    how = dict(csrf_token=get_csrf(page), give="order", guest_name="Dovid", guest_email="dovid@example.com",
               message=unescape(re.search(r'name="message" value="([^"]*)"', page).group(1)))
    assert how["message"] == "With love from Dovid and Sara"
    r = org.post(mine, data=how)
    assert r.status_code == 307
    to = r.headers["Location"]
    form = org.post(to, data=how).get_data(as_text=True)
    assert "With love from Dovid and Sara" in form and 'value="dovid@example.com"' in form
    assert not _run("SELECT 1 FROM concierge_requests")            # that was the form, not an order
    r = org.post(to, data=dict(csrf_token=get_csrf(form), item=re.findall(r'type="hidden" name="item" value="(\d+)"', form),
                               guest_name="Dovid", guest_email="dovid@example.com", recipient_name="Levi", street="Herzl 1",
                               city="Jerusalem", consent="1", currency="USD", note="x"))
    assert "/concierge/thanks" in r.headers["Location"]
    assert "The gift is ordered" in _html(c, friends) and "Follow the order" in _html(org, mine)
    assert "/o/" not in _html(c, friends)                          # friends don't get the order's own page
    _run("UPDATE concierge_requests SET status='cancelled'")
    assert "Have us order it" in _html(org, mine)                  # called off: it can be ordered again


def test_the_emails_repeat_nothing_anyone_typed_and_enough_is_said_once(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org))
    for name, amount in (("Sara Bad.example", "5000"), ("Late", "5")):
        _in(app_module, friends, name, amount)
    mails = _run("SELECT * FROM mail_outbox WHERE to_addr='dovid@example.com' ORDER BY id")
    assert len(mails) == 2 and all(mine.rsplit("/", 1)[1] in x["body"] for x in mails)
    assert not any("Sara" in x["body"] or "Dovid" in x["body"] or friends in x["body"] for x in mails)
    assert "enough" in mails[1]["subject"]
    assert [p["name"] for p in _run("SELECT name FROM pool_people")] == ["Sara Bad.example"]   # covered: nobody else is asked


@pytest.mark.parametrize("bad", [dict(pay="https://evil.example/paypal.me"), dict(email="nope"), dict(name=" "), dict(mine="-5")])
def test_what_the_start_page_refuses(shop, app_module, bad):  # noqa: F811
    c = app_module.app.test_client()
    d = dict(_form(c, "/together/new?set=baking"), **{**dict(name="Dovid", email="d@example.com", currency="USD", pay=""), **bad})
    r = c.post("/together/new", data=d)
    assert r.status_code == 400 and 'class="set-' not in r.get_data(as_text=True)
    assert not _run("SELECT 1 FROM pools")


def test_amounts_and_robots(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    _mine, friends = _links(org, _start(org))
    for bad in ("", "0", "-5", "abc", "nan", "1e9", "99999999"):
        _c, r = _in(app_module, friends, "Sara", bad)
        assert r.status_code == 400, bad
    _in(app_module, friends, "Bot", "50", website="x")
    assert not _run("SELECT 1 FROM pool_people")
    r = org.get(friends)
    assert "no-store" in r.headers["Cache-Control"] and "noindex" in r.get_data(as_text=True)


def test_links_can_not_be_swapped_or_guessed(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org))
    c = app_module.app.test_client()
    assert c.get("/together/mine/" + friends.rsplit("/", 1)[1]).status_code == 404
    assert c.get("/together/" + mine.rsplit("/", 1)[1]).status_code == 404
    assert c.get("/together/MQ.nope").status_code == 404
    assert mine.rsplit("/", 1)[1] not in _html(c, friends)
    # a person of another page can't be touched from this one
    other = app_module.app.test_client()
    mine2, friends2 = _links(other, _start(other))
    _in(app_module, friends2, "Sara", "5")
    who = _run("SELECT id FROM pool_people")[0]["id"]
    org.post(mine, data=dict(csrf_token=get_csrf(_html(org, mine)), do="remove", who=who))
    assert len(_run("SELECT 1 FROM pool_people")) == 1
    other.post(mine2, data=dict(csrf_token=get_csrf(_html(other, mine2)), do="close"))
    assert len(_run("SELECT 1 FROM pools")) == 1 and not _run("SELECT 1 FROM pool_people")
    _run("UPDATE pools SET created_at=datetime('now', '-181 days')")
    assert c.get(friends).status_code == 404 and org.get(mine).status_code == 404
    _start(other)
    assert len(_run("SELECT 1 FROM pools")) == 1                  # and the old one is gone for good


def test_a_gift_for_a_couple(shop, app_module):  # noqa: F811
    c = app_module.app.test_client()
    slug = shop[1]
    mine, friends = _links(c, _start(c, f"/together/new?set=baking&to={slug}"))
    page = _html(c, friends)
    names = _run("SELECT couple_names FROM registries WHERE slug=?", slug)[0]["couple_names"]
    assert "A gift for " + names in unescape(page)
    to = c.post(mine, data=dict(csrf_token=get_csrf(page), give="order", guest_name="D", guest_email="d@example.com", message="m"))
    assert "to=" + slug in to.headers["Location"]
    _run("UPDATE registries SET closed_at=datetime('now') WHERE slug=?", slug)
    assert "This can&#39;t be ordered any more" in _html(c, friends)


def test_a_gift_on_their_registry(shop, app_module):  # noqa: F811
    guest, slug, ids = shop
    page = _html(guest, f"/r/{slug}")
    start = f"/together/new?gift=t-kettle&reg={slug}&ri={ids['Kettle']}"
    assert start in unescape(page) and "/together/new" not in page.split(f'id="claim-{ids["Lamp"]}"')[1].split("</dialog>")[0]
    c = app_module.app.test_client()
    mine, friends = _links(c, _start(c, start))
    to = c.post(mine, data=dict(csrf_token=get_csrf(_html(c, mine)), give="order", guest_name="D", guest_email="d@example.com",
                                message="m")).headers["Location"]
    assert f"ri={ids['Kettle']}" in to
    form = c.post(to, data=dict(csrf_token=get_csrf(_html(c, mine)), give="order", guest_name="D", guest_email="d@example.com",
                                message="m")).get_data(as_text=True)
    assert 'name="street"' not in form                             # it goes to the couple's own address
    # someone else gives it before they do
    db = _db()
    db.execute("INSERT INTO claims (registry_id, item_id, kind, qty, status, guest_name) SELECT registry_id, id, 'item', qty_wanted,"
               " 'reported', 'Someone' FROM registry_items WHERE id=?", (ids["Kettle"],))
    db.commit()
    assert "Someone else has given this gift" in unescape(_html(c, friends))
    assert "Have us order it" not in _html(c, mine).split("<main")[1].split("</main>")[0]
    assert c.get(start).status_code == 302                         # and no new page for it


def test_a_page_is_deleted_when_we_said(shop, app_module):  # noqa: F811
    import manage
    c = app_module.app.test_client()
    _start(c, mine="20")
    _start(c, mine="30")
    _run("UPDATE pools SET created_at=datetime('now', '-181 days') WHERE id=1")
    _run("INSERT INTO link_asks (registry_id, guest_name, guest_email, created_at) SELECT id, 'A', 'a@example.com', datetime('now', '-31 days')"
         " FROM registries LIMIT 1")
    manage.cmd_forget_old(None)                                         # the daily task, with nobody making a new page
    assert [r["id"] for r in _run("SELECT id FROM pools")] == [2] and len(_run("SELECT 1 FROM pool_people")) == 1
    assert not _run("SELECT 1 FROM link_asks")


def test_mistakes_do_not_use_up_the_limit(shop, app_module):  # noqa: F811
    c = app_module.app.test_client()
    for _ in range(8):
        assert _start(c, mine="abc").status_code == 400
    assert _start(c, mine="20").status_code == 302


def test_another_order_for_the_same_gift_is_not_the_friends_one(shop, app_module):  # noqa: F811
    """They pressed "have us order it", went back, and sent the same gift to several homes instead."""
    m, c = app_module, app_module.app.test_client()
    slug = re.search(r'/send/several/([\w-]+)"', _html(c, "/send/several")).group(1)
    mine, _friends = _links(c, _start(c, "/together/new?gift=" + slug))
    c.post(mine, data=dict(csrf_token=get_csrf(_html(c, mine)), give="order", guest_name="Dovid", guest_email="dovid@example.com"))
    d = dict(csrf_token=get_csrf(_html(c, "/send/several/" + slug)), do="send", list="Levi\tHerzl 1\t\tJerusalem\t\nGold\tHerzl 2\t\tJerusalem\t",
             guest_name="Dovid", guest_email="dovid@example.com", consent="1", form_key="k", currency="ILS")
    assert c.post("/send/several/" + slug, data=d).status_code == 302
    assert _run("SELECT req_id FROM pools")[0]["req_id"] == 0


def test_both_languages():
    new = [k for k in i18n.T_EN if k.startswith(("tog_", "mail_pool_", "privacy_tog_"))]
    assert len(new) > 50 and all(i18n.T_HE.get(k) and i18n.T_HE[k] != i18n.T_EN[k] for k in new)
