# -*- coding: utf-8 -*-
"""v10 (2026-12-24): PayPal links that carry the amount, gifts remembered on the guest's own device, a dashboard that
lists each gift once, and an About page that says what the site really earns from."""
import os
import re
import sqlite3
from pathlib import Path

import pytest

from conftest import create_registry, get_csrf, get_form_key, signup

BASE = Path(__file__).resolve().parent.parent


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _couple(client, paypal="https://paypal.me/dinayossi", us=False):
    signup(client, email="couple@example.com")
    create_registry(client, couple="Dina & Yossi")
    db = _db()
    db.execute("UPDATE registries SET paypal_url=?, visibility='public'", (paypal,))
    if us:
        db.execute("UPDATE registries SET us_holder='Dina Cohen', us_zelle='dina@example.com'")
    db.execute("INSERT INTO registry_items (registry_id, name, name_he, price_nis, url, store, qty_wanted)"
               " VALUES ((SELECT id FROM registries), 'Kettle', 'קומקום', 150, 'https://ksp.co.il/web/item/1', 'KSP', 1)")
    db.commit()
    return db.execute("SELECT slug FROM registries").fetchone()[0], db.execute("SELECT id FROM registry_items").fetchone()[0]


def _give(app_module, slug, item, give="cash", name="Aunt Rivky"):
    g = app_module.app.test_client()
    page = g.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    r = g.post(f"/r/{slug}/claim/{item}", data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page),
                                                    guest_name=name, give=give))
    return g, r.headers["Location"]


@pytest.mark.parametrize("url,minor,cur,want", [
    ("https://paypal.me/dina", 18000, "USD", "https://paypal.me/dina/180USD"),
    ("https://www.paypal.com/paypalme/dina/", 15050, "ILS", "https://paypal.me/dina/150.50ILS"),
    ("https://paypal.me/dina", None, "USD", "https://paypal.me/dina"),          # no amount: the plain link
    ("https://paypal.me/dina", 0, "USD", "https://paypal.me/dina"),
    ("https://paypal.me/dina/50", 18000, "USD", "https://paypal.me/dina/50"),   # the couple wrote their own amount
    ("https://paypal.me/dina?x=1", 18000, "USD", "https://paypal.me/dina?x=1"),
    ("https://buy.stripe.com/abc", 18000, "USD", "https://buy.stripe.com/abc"),
    ("https://paypal.me.evil.com/dina", 18000, "USD", "https://paypal.me.evil.com/dina"),
    ("https://paypal.me/dina", 18000, "XXX", "https://paypal.me/dina"),
    ("https://paypal.me/dina", 18000, "GBP", "https://paypal.me/dina/180GBP"),
    ("https://paypal.me/dina", 18000, "ZAR", "https://paypal.me/dina"),         # PayPal has no rand
])
def test_pay_url_only_fills_in_a_plain_paypal_link(app_module, url, minor, cur, want):
    assert app_module.pay_url(url, minor, cur) == want


def test_the_guests_page_opens_paypal_with_the_listed_amount(client, app_module):
    slug, item = _couple(client)
    g, where = _give(app_module, slug, item)
    html = g.get(where).get_data(as_text=True)
    assert 'href="https://paypal.me/dinayossi/150ILS"' in html
    assert "paypal.me/dinayossi</small>" in html          # still shows whose account it is


def test_cash_window_keeps_zelle_outside_the_gift_form(client, app_module):
    """The "show Zelle details" button is a form; inside another form the browser drops it and submits the outer one."""
    slug, _ = _couple(client, us=True)
    html = app_module.app.test_client().get(f"/r/{slug}?lang=en").get_data(as_text=True)
    modal = re.search(r'<dialog class="modal" id="cash-modal".*?</dialog>', html, re.S).group(0)
    assert "data-us-reveal" in modal
    depth = 0
    for tag in re.findall(r"<(/?)form\b", modal):
        depth += -1 if tag else 1
        assert depth in (0, 1)
    assert modal.count('form="cash-form"') == 2 and 'id="cash-form"' in modal
    assert 'data-pay-base="https://paypal.me/dinayossi"' in modal


def test_cash_window_knows_which_currencies_paypal_takes(client, app_module):
    """A guest browsing in rand got paypal.me/<name>/36ZAR, which PayPal can't open."""
    app_module.ob_money._apply({"USD": 3.7, "GBP": 4.7, "ZAR": 0.2}, "2026-12-20", "test")
    slug, _ = _couple(client)
    g = app_module.app.test_client()
    for lang, words in (("en", "PayPal doesn&#39;t work in {cur}"), ("he", "ב-PayPal אי אפשר לשלוח ב-{cur}")):
        html = g.get(f"/r/{slug}?lang={lang}").get_data(as_text=True)
        takes = re.search(r'data-pay-cur="([^"]+)"', html).group(1).split()
        assert {"ILS", "USD", "GBP"} <= set(takes) and "ZAR" not in takes
        assert '<option value="ZAR"' in html        # they can still tell the couple the amount in rand
        assert words in html and 'data-zar="' in html


def test_private_pages_say_what_the_device_should_remember(client, app_module):
    slug, item = _couple(client)
    g, where = _give(app_module, slug, item, give="buy")
    html = g.get(where).get_data(as_text=True)
    path = where.split("?")[0].replace("http://localhost", "")
    assert f'data-my-gift="{path}"' in html and re.search(r'data-reg="\d+"', html)
    assert 'data-name="Kettle"' in html and 'data-name-he="קומקום"' in html
    assert "data-gone" not in html and "data-kept hidden" in html
    g.post(path + "/cancel", data=dict(csrf_token=get_csrf(html)))
    assert "data-gone" in g.get(path).get_data(as_text=True)
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8")
    assert r"/^\/(?:[gbqo]|together(?:\/(?:mine|in))?)\/[\w.-]{20,}$/.test(g.u)" in js
    assert re.match(r"^/[gbqo]/[\w.-]{20,}$", path)     # the script only keeps links of this shape


def test_registry_find_and_lost_pages_have_a_place_for_them(client, app_module):
    slug, _ = _couple(client)
    g = app_module.app.test_client()
    # by the registry's number, not its address, which the couple can change (v12)
    assert re.search(r'data-your-gifts="\d+" hidden', g.get(f"/r/{slug}?lang=en").get_data(as_text=True))
    assert 'data-your-gifts="" hidden' in g.get("/find?lang=en").get_data(as_text=True)
    lost = g.get("/g/" + "x" * 43 + "?lang=en")
    assert lost.status_code == 404
    assert "data-lost-gift" in lost.get_data(as_text=True) and 'data-your-gifts="" hidden' in lost.get_data(as_text=True)
    assert "data-lost-gift" not in g.get("/nope").get_data(as_text=True)
    assert "data-your-gifts" not in g.get("/sample").get_data(as_text=True)


def test_dashboard_lists_every_gift_once_under_what_it_waits_for(client, app_module):
    slug, _ = _couple(client)
    db = _db()
    for name, status, thanked in (("Reported Ruth", "reported", 0), ("Received Rena", "received", 0),
                                  ("Reserved Reb", "reserved", 0), ("Thanked Tova", "received", 1),
                                  ("Cancelled Chaim", "cancelled", 0)):
        db.execute("INSERT INTO claims (registry_id, item_id, guest_name, qty, kind, status, thanked, token_hash)"
                   " VALUES ((SELECT id FROM registries), (SELECT id FROM registry_items), ?, 1, 'item', ?, ?, ?)",
                   (name, status, thanked, name))
    db.commit()
    html = client.get("/dashboard?lang=en").get_data(as_text=True)
    order = ["Needs you", "did it arrive?", "Reported Ruth", "still to thank", "Received Rena", "Gifts &amp; reservations",
             "not sent yet", "Reserved Reb", "Arrived and thanked", "Thanked Tova", "Cancelled or run out", "Cancelled Chaim"]
    main = html[html.index('class="dash-main"'):html.index('class="dash-aside"')]
    spots = [main.index(x) for x in order]
    assert spots == sorted(spots)
    for name in ("Reported Ruth", "Received Rena", "Reserved Reb", "Thanked Tova", "Cancelled Chaim"):
        assert main.count(f"<bdi>{name}</bdi>") == 1, name
    row = main[main.index("<bdi>Reported Ruth"):main.index("<bdi>Received Rena")]
    assert row.count("btn btn-") == 1 and "It arrived" in row        # one button; the rest are links
    he = client.get("/dashboard?lang=he").get_data(as_text=True)
    assert "הגיעו, ועוד לא נשלחה תודה" in he


def test_settings_warn_about_unsaved_changes(client):
    signup(client, email="couple@example.com")
    assert "data-guard" not in client.get("/registry/new").get_data(as_text=True)   # one short form: nothing to warn about
    create_registry(client, couple="Dina & Yossi")
    html = client.get("/registry/edit?lang=en").get_data(as_text=True)
    assert "data-guard" in html and "data-unsaved hidden" in html


def test_a_refused_save_still_counts_as_unsaved(client):
    """The page came back with the couple's changes in it and an error, and could then be left without a word."""
    signup(client, email="couple@example.com")
    create_registry(client, couple="Dina & Yossi")
    html = client.get("/registry/edit").get_data(as_text=True)
    back = client.post("/registry/edit?lang=en", data=dict(csrf_token=get_csrf(html), title="Changed", couple_names="Dina",
                                                           paypal_url="https://evil.example/x"))
    html = back.get_data(as_text=True)
    assert back.status_code == 200 and 'value="Changed"' in html
    assert 'data-guard="unsaved"' in html and "data-unsaved hidden" not in html and "changes that aren" in html


def test_about_says_what_the_site_earns_from(client, app_module, monkeypatch):
    en, he = (client.get(f"/about?lang={x}").get_data(as_text=True) for x in ("en", "he"))
    assert "setup service" not in en and "שירות הקמה" not in he
    assert "transfer links" in en and "service fee" in en and "דמי השירות" in he
    assert "Shabbat" not in en and "never passes through us" in en


def test_no_step_numbers_left_on_guest_pages():
    for p in (BASE / "templates").glob("*.html"):
        assert "gift-step-n" not in p.read_text(encoding="utf-8"), p.name


def test_privacy_mentions_what_stays_on_the_device(client):
    assert "links to your gifts, orders and questions" in client.get("/privacy?lang=en").get_data(as_text=True)
    assert "במכשיר שלכם" in client.get("/privacy?lang=he").get_data(as_text=True)
