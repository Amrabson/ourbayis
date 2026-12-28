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
    d = dict(_form(c, url), name="Dovid", email="dovid@example.com", currency="USD", **dict(dict(pay="paypal.me/dovidexample"), **kw))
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
    # nobody has paid for it yet, and it's cancelled if nobody does: it isn't "ordered", and there's nothing to announce
    assert "We've been asked to order the gift" in unescape(_html(c, friends)) and "The gift is ordered" not in _html(c, friends)
    page = unescape(_html(org, mine))
    assert "We have your request" in page and "Follow the order" in page and "Tell your friends" not in page and "Remind them" not in page
    _run("UPDATE concierge_requests SET status='paid'")
    assert "The gift is ordered" not in _html(c, friends)
    _run("UPDATE concierge_requests SET status='ordered' WHERE id=1")
    assert "The gift is ordered" in _html(c, friends) and "Tell your friends" in _html(org, mine)
    assert "/o/" not in _html(c, friends)                          # friends don't get the order's own page
    _run("UPDATE concierge_requests SET status='cancelled'")
    assert "Have us order it" in _html(org, mine)                  # called off: it can be ordered again


def test_the_emails_repeat_nothing_anyone_typed_and_enough_is_said_once(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org))
    _c, r = _in(app_module, friends, "Typo", "5000")               # far more than the gift costs
    assert r.status_code == 400 and "is still needed" in r.get_data(as_text=True) and not _run("SELECT 1 FROM pool_people")
    rest = re.findall(r'data-fill-value="([\d.]+)"', _html(org, friends))[-1]
    for name, amount in (("Sara Bad.example", rest), ("Late", "5")):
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


def _main(c, url, lang):
    return unescape(_html(c, f"{url}?lang={lang}")).split("<main")[1].split("</main>")[0]


@pytest.mark.parametrize("why", ["taken", "gone"])
@pytest.mark.parametrize("pay", ["paypal.me/dovidexample", ""])
@pytest.mark.parametrize("lang", ["en", "he"])
def test_nobody_is_told_to_pay_for_a_gift_that_can_not_be_given(shop, app_module, why, pay, lang):  # noqa: F811
    """Found in review (2026-12-27): a friend who was in before the gift was taken still got the button to pay."""
    _guest, slug, ids = shop
    m, org = app_module, app_module.app.test_client()
    start = f"/together/new?gift=t-kettle&reg={slug}&ri={ids['Kettle']}"
    mine, friends = _links(org, org.post("/together/new", data=dict(_form(org, start), name="Dovid", email="dovid@example.com", currency="USD", pay=pay)))
    owes, _r = _in(m, friends, "Sara", "20")
    paid, _r = _in(m, friends, "Leah", "10")
    leah = _run("SELECT id FROM pool_people WHERE name='Leah'")[0]["id"]
    org.post(mine, data=dict(csrf_token=get_csrf(_html(org, mine)), do="paid", who=leah))
    t = i18n.T_EN if lang == "en" else i18n.T_HE
    ask = [t["tog_pay"].format(name="Dovid", amount="$20"), "paypal.me", t["tog_pay_ask"].format(name="Dovid"),
           t["tog_trust"].format(name="Dovid"), t["tog_sub"].format(name="Dovid")]
    before = _main(owes, friends, lang)
    assert (ask[0] in before and ask[1] in before) if pay else ask[2] in before
    assert t["tog_give_back"] not in _main(org, mine, lang)

    if why == "taken":
        _run("INSERT INTO claims (registry_id, item_id, kind, qty, status, guest_name) SELECT registry_id, id, 'item', qty_wanted,"
             " 'reported', 'Someone' FROM registry_items WHERE id=?", ids["Kettle"])
    else:
        _run("UPDATE catalog_items SET availability='unavailable' WHERE seed_key='t-kettle'")
    page = _main(owes, friends, lang)
    assert t["tog_" + why] in page and t["tog_no_pay"].format(name="Dovid") in page
    assert not [a for a in ask if a in page] and t["tog_leave"] in page
    preview = re.search(r'<meta name="description" content="([^"]*)"', _html(owes, f"{friends}?lang={lang}")).group(1)
    assert t["tog_" + why] in unescape(preview) and t["tog_sub"].format(name="Dovid") not in unescape(preview)   # where the link is pasted
    page = _main(paid, friends, lang)
    assert t["tog_back"].format(name="Dovid") in page and t["tog_got_yours"].format(name="Dovid") not in page
    assert t["tog_give_back_or"] in _main(org, mine, lang) or t["tog_give_back"] in _main(org, mine, lang)


def test_once_it_is_ordered_a_friend_can_still_pay_their_part(shop, app_module):  # noqa: F811
    """The person who started it has paid for everyone by then."""
    m, org = app_module, app_module.app.test_client()
    mine, friends = _links(org, _start(org))
    c, _r = _in(m, friends, "Sara", "20")
    req = _run("INSERT INTO concierge_requests (status, guest_name) VALUES ('ordered', 'Dovid') RETURNING id")[0]["id"]
    _run("UPDATE pools SET req_id=?", req)
    page = _main(c, friends, "en")
    assert "The gift is ordered." in page and "paypal.me/dovidexample/20USD" in page
    assert i18n.T_EN["tog_give_back"] not in _main(org, mine, "en")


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


def _post(c, url, **kw):
    return c.post(url, data=dict(csrf_token=get_csrf(_html(c, url)), **kw))


def test_a_friend_says_they_sent_it_or_changes_the_amount(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org))
    c, _r = _in(app_module, friends, "Sara", "18")
    _post(c, friends, do="change", amount="36")
    assert "paypal.me/dovidexample/36USD" in _html(c, friends)
    _post(c, friends, do="change", amount="99999")
    assert _run("SELECT amount_minor FROM pool_people")[0][0] == 3600
    _post(c, friends, do="sent")
    page = _main(c, friends, "en")
    assert "You sent $36" in page and "paypal.me" not in page
    _post(c, friends, do="change", amount="5")                     # they said it's on its way: the amount stands
    assert _run("SELECT amount_minor FROM pool_people")[0][0] == 3600
    assert "Says it's sent" in _main(org, mine, "en") and "Remind them" not in _main(org, mine, "en")
    _post(c, friends, do="unsent")
    assert "paypal.me/dovidexample/36USD" in _html(c, friends) and "Remind them" in _main(org, mine, "en")
    _post(c, friends, do="sent")
    _post(org, mine, do="paid", who=_run("SELECT id FROM pool_people")[0]["id"])
    assert "Dovid has your part" in _html(c, friends)
    for do in ("unsent", "leave", "change"):                       # Dovid has it: only he changes anything now
        _post(c, friends, do=do, amount="5")
    assert [tuple(r) for r in _run("SELECT amount_minor, paid FROM pool_people")] == [(3600, 1)]


def test_the_organizer_adds_someone_and_changes_the_link_and_the_day(shop, app_module):  # noqa: F811
    from datetime import timedelta
    org, today = app_module.app.test_client(), app_module._today()
    mine, friends = _links(org, _start(org))
    _post(org, mine, do="add", name="Zaidy", amount="20", paid="1")
    _post(org, mine, do="add", name="", amount="20")
    _post(org, mine, do="add", name="Typo", amount="9999")
    assert [tuple(r) for r in _run("SELECT name, amount_minor, paid FROM pool_people")] == [("Zaidy", 2000, 1)]
    day = (today + timedelta(days=9)).isoformat()
    _post(org, mine, do="edit", pay="paypal.me/another", by_date=day)
    _post(org, mine, do="edit", pay="https://evil.example/x", by_date=day)
    _post(org, mine, do="edit", pay="paypal.me/another", by_date="2020-01-01")
    row = _run("SELECT pay, by_date FROM pools")[0]
    assert "another" in row["pay"] and row["by_date"] == day
    assert app_module.format_date(day, "en") in _main(app_module.app.test_client(), friends, "en")
    assert _start(org, by_date="2020-01-01").status_code == 400


def _mails(m, day=None):
    with m.app.test_request_context("/", base_url="https://example.org"):
        db = _db()
        m.g.db = db
        return m.pool_mails(db)


def test_one_email_a_day_and_each_reminder_once(shop, app_module, monkeypatch):  # noqa: F811
    from datetime import timedelta
    m, org = app_module, app_module.app.test_client()
    monkeypatch.setattr(m, "il_rest_day", lambda d: False)
    today = m._today()
    mine, friends = _links(org, _start(org, mine="10", by_date=(today + timedelta(days=5)).isoformat()))
    assert _mails(m) == 0                                          # nothing happened yet
    _in(m, friends, "Sara", "10")
    _in(m, friends, "Rivka", "10")
    assert (_mails(m), _mails(m)) == (1, 0)
    monkeypatch.setattr(m, "_today", lambda: today + timedelta(days=4))
    assert (_mails(m), _mails(m)) == (1, 0)                        # the day before the one they chose
    _run("UPDATE catalog_items SET availability='unavailable'")
    assert (_mails(m), _mails(m)) == (1, 0)                        # it can't be ordered any more
    subjects = [r["subject"] for r in _run("SELECT subject, body FROM mail_outbox ORDER BY id")]
    assert subjects[1:] == [i18n.T_EN["mail_pool_%s_subj" % k] for k in ("news", "by", "over")]
    assert not any("Sara" in r["body"] or "Dovid" in r["body"] for r in _run("SELECT body FROM mail_outbox"))
    monkeypatch.setattr(m, "il_rest_day", lambda d: True)
    _run("UPDATE pools SET mailed=''")
    assert _mails(m) == 0                                          # Shabbos


def test_other_guests_hear_that_friends_are_collecting(shop, app_module):  # noqa: F811
    guest, slug, ids = shop
    said = i18n.T_EN["tog_reg_card"]
    assert said not in _html(guest, f"/r/{slug}")
    c = app_module.app.test_client()
    mine, friends = _links(c, _start(c, f"/together/new?gift=t-kettle&reg={slug}&ri={ids['Kettle']}"))
    page = _html(guest, f"/r/{slug}")
    assert page.count(said) == 1 and "dovidexample" not in page and f'id="claim-{ids["Kettle"]}"' in page      # said, not held
    assert f"&amp;ri={ids['Kettle']}" not in page.split(f'id="claim-{ids["Kettle"]}"')[1].split("</dialog>")[0].split("tog-ask")[-1]
    _run("UPDATE pools SET created_at=datetime('now', '-4 days')")                                       # nobody joined
    assert said not in _html(guest, f"/r/{slug}")
    for name in ("Sara", "Rivka"):
        _in(app_module, friends, name, "1")
    assert said in _html(guest, f"/r/{slug}")
    _post(c, mine, do="close")
    assert said not in _html(guest, f"/r/{slug}")


def test_another_gift_instead_when_theirs_is_taken(shop, app_module):  # noqa: F811
    _guest, slug, ids = shop
    c = app_module.app.test_client()
    mine, friends = _links(c, _start(c, f"/together/new?gift=t-kettle&reg={slug}&ri={ids['Kettle']}", mine="5"))
    page = _html(c, mine)
    assert 'value="instead"' not in page
    _post(c, mine, do="instead", gift="1", ri="1")                 # not while theirs can still be given
    before = _run("SELECT goods, ritem_id FROM pools")[0]
    _run("INSERT INTO claims (registry_id, item_id, kind, qty, status, guest_name) SELECT registry_id, id, 'item', qty_wanted,"
         " 'reported', 'Someone' FROM registry_items WHERE id=?", ids["Kettle"])
    page = _html(c, mine)
    gift, ri = re.search(r'name="gift" value="(\d+)"><input type="hidden" name="ri" value="(\d+)"', page).groups()
    assert gift != before["goods"]
    _post(c, mine, do="instead", gift="999999", ri=ri)             # only one of those offered
    assert _run("SELECT goods FROM pools")[0]["goods"] == before["goods"]
    _post(c, mine, do="instead", gift=gift, ri=ri)
    row = _run("SELECT * FROM pools")[0]
    assert row["goods"] == gift and (row["ritem_id"] or 0) == int(ri) and len(_run("SELECT 1 FROM pool_people")) == 1
    assert "Have us order it" in _main(c, mine, "en") and "Someone else has given" not in _main(c, friends, "en")


@pytest.mark.parametrize("lang", ["en", "he"])
def test_finding_a_gift_by_how_many_you_are(shop, app_module, lang):  # noqa: F811
    c = app_module.app.test_client()
    page = _html(c, f"/together?lang={lang}&n=10&each=5000")
    assert dict(en=i18n.T_EN, he=i18n.T_HE)[lang]["tog_idx_h"] in unescape(page)
    cards = re.findall(r'data-goal="(\d+)"( hidden)?', page)
    assert len(cards) > 5 and not any(h for _g, h in cards)
    goals = [int(g_) for g_, _h in cards]
    assert goals == sorted(goals, reverse=True)
    page = _html(c, f"/together?n=2&each=5&lang={lang}")
    assert all(h for _g, h in re.findall(r'data-goal="(\d+)"( hidden)?', page))
    assert c.get("/together?n=abc&each=-4").status_code == 200
    r = c.get("/together/new")
    assert r.status_code == 302 and r.headers["Location"].endswith("/together")
    slug = re.search(r"/together/new\?gift=([\w-]+)", page).group(1)
    assert c.get("/together/new?gift=" + slug).status_code == 200
    assert "/together" in _html(c, "/sitemap.xml")


def test_paying_by_zelle_and_the_like(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    assert _start(org, how="see evil.example/pay").status_code == 400
    mine, friends = _links(org, _start(org, how="Zelle 555-0100"))
    c = app_module.app.test_client()
    assert "555-0100" not in _html(c, friends)                     # only once they're in
    c, _r = _in(app_module, friends, "Sara", "18")
    page = _main(c, friends, "en")
    assert "Or pay Dovid another way: Zelle 555-0100" in re.sub(r"<[^>]+>", "", page) and "paypal.me/dovidexample/18USD" in page
    _post(org, mine, do="edit", pay="", how="Bit 050-0000000")
    page = re.sub(r"<[^>]+>", "", _main(c, friends, "en"))
    assert "Pay Dovid $18: Bit 050-0000000" in page and "will tell you how to pay" not in page
    _post(org, mine, do="edit", pay="", how="www.evil.example")
    assert _run("SELECT how FROM pools")[0]["how"] == "Bit 050-0000000"


def test_the_device_remembers_the_pages_and_the_link_shows_the_gift(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org))
    assert f'data-my-gift="{mine}" data-key="pm1"' in _html(org, mine)
    assert "data-my-gift" not in _html(org, friends)               # looking isn't being in
    c, _r = _in(app_module, friends, "Sara", "18")
    assert 'data-key="p1"' in _html(c, friends)
    pic = _run("SELECT image FROM catalog_items WHERE id=?", int(_run("SELECT goods FROM pools")[0]["goods"].split(",")[0]))[0]["image"]
    assert not pic or f'property="og:image" content="{pic}"' in unescape(_html(c, friends))


def test_everyones_words_go_on_the_card(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org, mine=""))
    sara, _r = _in(app_module, friends, "Sara", "18", words="  Mazal tov \n and  bracha ")
    _in(app_module, friends, "Yossi", "18")
    page = unescape(_html(org, mine))
    assert ">Mazal tov and bracha</q>" in page
    assert "Mazal tov and bracha — Sara\n\nWith love from Dovid, Sara and Yossi" in page   # there's more to go, so Dovid pays too
    _post(sara, friends, do="words", words="Only good things")
    assert _run("SELECT words FROM pool_people WHERE name='Sara'")[0]["words"] == "Only good things"
    _post(app_module.app.test_client(), friends, do="words", words="Not in it")
    assert not _run("SELECT 1 FROM pool_people WHERE words='Not in it'")
    for n in range(6):
        _in(app_module, friends, f"Friend {n}", "1", words="x" * 250)
    page = unescape(_html(org, mine))
    card = re.search(r'name="message" value="([^"]*)"', page).group(1)
    assert len(card) <= app_module.CONCIERGE_NOTE_MAX and card.endswith("Friend 4 and Friend 5")
    assert i18n.T_EN["tog_words_out"] in page and max(len(r["words"]) for r in _run("SELECT words FROM pool_people")) == 200


def test_friends_hear_it_is_ordered_and_read_the_couples_thanks(shop, app_module):  # noqa: F811
    _guest, slug, ids = shop
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org, f"/together/new?gift=t-kettle&reg={slug}&ri={ids['Kettle']}"))
    c, _r = _in(app_module, friends, "Sara", "18")
    assert "Tell your friends" not in _html(org, mine)
    reg = _run("SELECT * FROM registries WHERE slug=?", slug)[0]
    _run("INSERT INTO claims (registry_id, item_id, kind, qty, status, guest_name, thanked, thanks_note) VALUES (?,?,'item',1,'received','Dovid',0,'Dear all, thank you')",
         reg["id"], ids["Kettle"])
    claim = _run("SELECT MAX(id) AS id FROM claims")[0]["id"]
    _run("INSERT INTO concierge_requests (guest_name, guest_email, currency, status, claim_id, registry_id, eta_date) VALUES ('Dovid','d@example.com','USD','ordered',?,?,'2099-01-05')",
         claim, reg["id"])
    _run("UPDATE pools SET req_id=(SELECT MAX(id) FROM concierge_requests)")
    page = _main(c, friends, "en")
    assert "The gift is ordered." in page and "5 January 2099" in page and "Dear all" not in page
    assert "is%20ordered" in _main(org, mine, "en")
    _run("UPDATE claims SET thanked=1 WHERE id=?", claim)
    _run("UPDATE concierge_requests SET status='delivered'")
    assert "Dear all, thank you" in _main(c, friends, "en")
    assert "Dear all" not in _html(app_module.app.test_client(), friends)      # only for those who gave
    assert "has%20arrived" in _main(org, mine, "en")
    with app_module.app.test_request_context("/"):
        assert app_module.pool_givers(app_module.get_db(), claim) == ["Dovid", "Sara"]
        assert app_module.pool_givers(app_module.get_db(), None) == []
        assert app_module._givers_text(list("abcdef"), "en") == "a and friends"


def test_a_venmo_link_opens_with_the_amount(shop, app_module):  # noqa: F811
    m = app_module
    assert m.pay_url("https://venmo.com/u/dovid-example", 1850, "USD") == "https://venmo.com/dovid-example?txn=pay&amount=18.50"
    assert m.pay_url("https://venmo.com/u/dovid-example", 1850, "ILS") == "https://venmo.com/u/dovid-example"
    assert m.pay_url("https://venmo.com/code?user_id=1", 1850, "USD") == "https://venmo.com/code?user_id=1"
    with pytest.raises(ValueError):
        m.ob_security.classify_pay_url("venmo.com/u/dovid-example")            # a couple's own link: not in Israel
    for bad in ("venmo.com.evil.example/u/x", "evil.example/venmo.com"):
        with pytest.raises(ValueError):
            m.ob_security.classify_pay_url(bad, friends=True)
    org = m.app.test_client()
    _mine, friends = _links(org, _start(org, pay="venmo.com/u/dovid-example"))
    c, _r = _in(m, friends, "Sara", "18")
    assert "https://venmo.com/dovid-example?txn=pay&amount=18.00" in unescape(_html(c, friends))


def test_a_thank_you_names_the_gift_the_way_people_do(app_module):
    note = lambda kind, name, he, lang="en": app_module._thanks_note(  # noqa: E731
        {"couple_names": "Chana & Moshe", "couple_names_he": ""},
        dict(kind=kind, item_name=name, item_name_he=he, guest_name="Dovid", givers=["Dovid", "Sara"]), lang)["body"]
    assert "Dear Dovid and Sara" in note("item", "Wall shelf — 60×20 cm, solid oak (IKEA)", "")
    assert "for the wall shelf" in note("item", "Wall shelf — 60×20 cm, solid oak (IKEA)", "") and "60" not in note("item", "Wall shelf — 60×20 cm", "")
    assert "Shabbos hot plate" in note("item", "Shabbos hot plate (platta)", "") and "(" not in note("item", "Shabbos hot plate (platta)", "")
    assert "60" not in note("item", "Wall shelf", "מדף קיר — 60×20 ס״מ", "he") and "מדף קיר" in note("item", "Wall shelf", "מדף קיר — 60×20 ס״מ", "he")
    assert "a bowl — the blue one" in note("outside", "A bowl — the blue one", None)


def _order(org, mine):
    """"Have us order it" on the organizer's page, and the form after it."""
    page = _html(org, mine)
    how = dict(csrf_token=get_csrf(page), give="order", guest_name="Dovid", guest_email="dovid@example.com", currency="USD",
               message=unescape(re.search(r'name="message" value="([^"]*)"', page).group(1)))
    to = org.post(mine, data=how).headers["Location"]
    form = org.post(to, data=how).get_data(as_text=True).split("<main")[1]
    hidden = dict(re.findall(r'type="hidden" name="(to|reg|ri|qty|occasion|form_key|step)" value="([^"]*)"', form))
    return org.post(to, data=dict(hidden, csrf_token=get_csrf(form), item=re.findall(r'type="hidden" name="item" value="(\d+)"', form),
                                  guest_name="Dovid", guest_email="dovid@example.com", consent="1", currency="USD", note="x",
                                  recipient_name="Levi", street="Herzl 1", city="Jerusalem"))


def test_a_set_is_from_all_of_them_and_arrives_when_all_of_it_does(shop, app_module):  # noqa: F811
    """Only the first gift of the set used to count: one that was cancelled opened the page again to collect for all of it, one that
    came was "The gift has arrived", and the couple's note for the others thanked the organizer alone."""
    m, (_guest, slug, _ids) = app_module, shop
    org = m.app.test_client()
    mine, friends = _links(org, _start(org, f"/together/new?set=baking&to={slug}"))
    sara, _r = _in(m, friends, "Sara", "36")
    assert "/concierge/thanks" in _order(org, mine).headers["Location"]
    rows = _run("SELECT id, claim_id FROM concierge_requests ORDER BY id")
    assert len(rows) > 2
    with m.app.test_request_context("/"):
        assert all(m.pool_givers(m.get_db(), r["claim_id"]) == ["Dovid", "Sara"] for r in rows)
    _run("UPDATE concierge_requests SET status='ordered', eta_date='2099-01-05'")
    _run("UPDATE concierge_requests SET status='delivered', eta_date='2099-01-02' WHERE id=?", rows[0]["id"])
    page = _main(sara, friends, "en")
    assert "The gift is ordered." in page and "5 January 2099" in page
    _run("UPDATE concierge_requests SET eta_date='' WHERE id=?", rows[1]["id"])
    assert "It should arrive by" not in _main(sara, friends, "en")             # one of them has no day yet
    _run("UPDATE concierge_requests SET status='cancelled' WHERE id=?", rows[0]["id"])
    assert "The gift is ordered." in _main(sara, friends, "en") and 'name="give"' not in _html(org, mine)
    r = org.get(re.search(r'href="(/o/[^"]+)"', _html(org, mine)).group(1))
    assert r.status_code == 200
    _run("UPDATE concierge_requests SET status='delivered' WHERE status='ordered'")
    assert "The gift has arrived." in _main(sara, friends, "en")
    for i, r in enumerate(rows[1:]):                                           # a note for each, or the same one twice
        _run("UPDATE claims SET status='received', thanked=1, thanks_note=? WHERE id=?", "Thank you for the pan" if i else "We love the bowls", r["claim_id"])
    page = _main(sara, friends, "en")
    assert page.count("Thank you for the pan") == 1 and page.count("We love the bowls") == 1
    _run("UPDATE concierge_requests SET status='cancelled'")
    assert 'name="give" value="order"' in _html(org, mine)                     # none of it is coming: they can go on


def test_another_order_in_the_same_basket_is_not_from_the_friends(shop, app_module):  # noqa: F811
    m, (_guest, slug, ids) = app_module, shop
    org = m.app.test_client()
    mine, friends = _links(org, _start(org, f"/together/new?gift=t-kettle&reg={slug}&ri={ids['Kettle']}"))
    _in(m, friends, "Sara", "18")
    for n in (1, 2):
        _run("INSERT INTO claims (registry_id, item_id, kind, qty, status, guest_name) SELECT registry_id, id, 'item', 1, 'reported', 'Dovid'"
             " FROM registry_items WHERE id=?", ids["Kettle"])
        _run("INSERT INTO concierge_requests (guest_name, guest_email, currency, status, claim_id) VALUES ('Dovid','d@example.com','USD','ordered',?)", n)
    _run("UPDATE concierge_requests SET together=1")
    _run("UPDATE pools SET req_id=1")
    with m.app.test_request_context("/"):
        assert [m.pool_givers(m.get_db(), n) for n in (1, 2)] == [["Dovid", "Sara"], []]


def test_a_friend_finds_their_part_again_after_closing_the_browser(shop, app_module):  # noqa: F811
    """The cookie goes with the browser. The link on their device brings them back; the address stays the one for everybody."""
    m, org = app_module, app_module.app.test_client()
    mine, friends = _links(org, _start(org))
    c, _r = _in(m, friends, "Sara", "36")
    own = re.search(r'data-my-gift="(/together/in/[^"]+)" data-key="p1"', _html(c, friends)).group(1)
    assert "data-tog-key" not in _html(c, friends)
    later = m.app.test_client()
    page = _html(later, friends)
    assert 'data-tog-key="p1"' in page and "tog-join" in page and "/together/in/" not in page
    r = later.get(own)
    assert r.status_code == 302 and r.headers["Location"] == friends + "?in=1"
    assert "You're in for $36" in _main(later, friends, "en")
    _post(later, friends, do="sent")
    assert _run("SELECT said FROM pool_people")[0]["said"]
    # the organizer takes them off: the link on the device leads to the ordinary page, which forgets it (?in=0)
    _run("DELETE FROM pool_people")
    r = m.app.test_client().get(own)
    assert r.headers["Location"] == friends + "?in=0" and "tog-join" in _html(later, friends)
    for bad in (friends, mine):                                    # another link's token isn't one of these
        assert later.get("/together/in/" + bad.rsplit("/", 1)[1]).status_code == 404
    _post(org, mine, do="close")
    assert later.get(own).status_code == 404                       # right there: app.js forgets the address that no longer opens


def test_the_script_keeps_and_follows_that_link():
    js = open("static/app.js", encoding="utf-8").read()
    keeps = re.search(r"return g && /(.+?)/\.test\(g\.u\)", js).group(1).replace("\\/", "/")
    for path in ("/together/", "/together/mine/", "/together/in/", "/g/"):
        assert re.match(keeps, path + "x" * 24), path
    assert not re.match(keeps, "/together/other/" + "x" * 24) and "data-tog-key" in js


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_same_name_twice(shop, app_module, lang):  # noqa: F811
    m, org = app_module, app_module.app.test_client()
    _mine, friends = _links(org, _start(org))
    _in(m, friends, "Sara", "36")
    _html(org, friends + "?lang=" + lang)
    r = org.post(friends, data=dict(csrf_token=get_csrf(_html(org, friends)), name=" sara ", amount="18", words="Mazel tov"))
    page = unescape(r.get_data(as_text=True))
    assert r.status_code == 400 and dict(en=i18n.T_EN, he=i18n.T_HE)[lang]["tog_err_name"].format(name="sara", org="Dovid") in page
    assert ">Mazel tov</textarea>" in page and len(_run("SELECT 1 FROM pool_people")) == 1
    _in(m, friends, "Sara Levi", "18")
    assert len(_run("SELECT 1 FROM pool_people")) == 2


def test_the_organizer_hears_who_left_and_who_paid_after_the_order(shop, app_module, monkeypatch):  # noqa: F811
    m, org = app_module, app_module.app.test_client()
    monkeypatch.setattr(m, "il_rest_day", lambda d: False)
    mine, friends = _links(org, _start(org))
    sara, _r = _in(m, friends, "Sara", "36")
    leah, _r = _in(m, friends, "Leah", "36")
    assert _mails(m) == 1
    _post(leah, friends, do="leave")
    assert (_mails(m), _mails(m)) == (1, 0)
    _in(m, friends, "Rivka", "18")
    assert "/concierge/thanks" in _order(org, mine).headers["Location"]
    assert _mails(m) == 0                                          # they were on the page a minute ago
    _post(sara, friends, do="sent")
    assert (_mails(m), _mails(m)) == (1, 0)
    assert [r["subject"] for r in _run("SELECT subject FROM mail_outbox ORDER BY id DESC LIMIT 1")] == [i18n.T_EN["mail_pool_news_subj"]]


def test_i_got_it_twice_is_still_got_it(shop, app_module):  # noqa: F811
    """The page may be open on the organizer's phone and on their computer."""
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org))
    _in(app_module, friends, "Sara", "36")
    who = _run("SELECT id FROM pool_people")[0]["id"]
    for do, paid in (("paid", 1), ("paid", 1), ("unpaid", 0), ("unpaid", 0)):
        _post(org, mine, do=do, who=who)
        assert _run("SELECT paid FROM pool_people")[0]["paid"] == paid
    _post(org, mine, do="paid", who=who)
    assert 'name="do" value="unpaid"' in _html(org, mine)


def test_a_day_that_passed_does_not_hold_up_the_rest_of_the_form(shop, app_module):  # noqa: F811
    org = app_module.app.test_client()
    mine, _friends = _links(org, _start(org))
    _run("UPDATE pools SET by_date='2026-01-05'")
    assert 'min="2026-01-05"' in _html(org, mine)                  # or the browser won't send it
    _post(org, mine, do="edit", pay="paypal.me/another", how="", by_date="2026-01-05")
    assert [tuple(r) for r in _run("SELECT pay, by_date FROM pools")] == [("https://paypal.me/another", "2026-01-05")]
