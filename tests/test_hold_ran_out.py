# -*- coding: utf-8 -*-
"""A reservation that ran out (2026-12-23): the guest's private page used to go on saying "Order it from the store",
and until the daily job also "Nobody else can choose it", with another guest free to take the gift. It now says what
happened, and offers to reserve it again while the gift is free. Same on the several-gifts page."""
import re

import pytest

import i18n
from conftest import get_csrf
from test_find_gift import _basket, _db, _give, esc, shop  # noqa: F401 (shop is a fixture)

STRINGS = ("guest_expired_free", "guest_expired_gone", "guest_again_btn", "guest_again_done", "bpage_over_h",
           "bpage_over_b", "bpage_over_gone", "bpage_again_btn", "mail_guest_again_body")


def _lapse(flipped=False, where="1"):
    _db().execute("UPDATE claims SET expires_at='2020-01-01 00:00:00'%s WHERE %s"
                  % (", status='expired'" if flipped else "", where))


def _claims():
    return {r["guest_name"]: r for r in _db().execute("SELECT * FROM claims")}


def _again(guest, url):
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    return guest.post(url + "/again", data=dict(csrf_token=tok), follow_redirects=True).get_data(as_text=True)


@pytest.mark.parametrize("flipped", [False, True])
@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_free_gift_can_be_reserved_again(app_module, shop, lang, flipped):
    slug, ids = shop
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    guest, url = _give(app_module, slug, ids["Bowl"])
    guest.get(f"/?lang={lang}")
    assert "/go/i/" in guest.get(url).get_data(as_text=True)
    _lapse(flipped)
    page = guest.get(url).get_data(as_text=True)
    assert esc(T["guest_expired_free"]) in page and url + "/again" in page
    assert "/go/i/" not in page and esc(T["guest_reserved_note_steps"]) not in page
    assert url + "/report" in page           # they may have bought it already
    page = _again(guest, url)
    assert "/go/i/" in page and url + "/again" not in page
    row = _claims()["Rivka"]
    assert row["status"] == "reserved" and row["expires_at"] > "2026" and row["reminded_at"]
    with app_module.app.test_request_context("/"):
        assert app_module.item_claim_counts(row["registry_id"]) == {ids["Bowl"]: 1}


def test_a_gift_someone_took_meanwhile_is_not_offered(app_module, shop):
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    _lapse()
    tok = get_csrf(guest.get(url).get_data(as_text=True))    # the page still offered it
    _give(app_module, slug, ids["Bowl"], email="", name="Leah")
    page = guest.post(url + "/again", data=dict(csrf_token=tok), follow_redirects=True).get_data(as_text=True)
    assert esc(i18n.T_EN["guest_expired_gone"]) in page and url + "/again" not in page and "/go/i/" not in page
    rows = _claims()
    assert rows["Rivka"]["expires_at"] < "2021" and rows["Leah"]["expires_at"] > "2026"
    guest.post(url + "/report", data=dict(csrf_token=tok))   # she had bought it after all
    row = _claims()["Rivka"]
    assert (row["status"], row["late"]) == ("reported", 1)


@pytest.mark.parametrize("sql", ["UPDATE registries SET closed_at='2026-01-01 00:00:00'",
                                 "UPDATE registries SET visibility='draft'",
                                 "UPDATE registry_items SET archived=1",
                                 "UPDATE registry_items SET url=''"])
def test_not_when_the_gift_cannot_be_given_any_more(app_module, shop, sql):
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    _lapse()
    _db().execute(sql)
    assert esc(i18n.T_EN["guest_expired_gone"]) in _again(guest, url)
    assert _claims()["Rivka"]["expires_at"] < "2021"


def test_not_a_gift_we_order(app_module, shop):
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    _lapse()
    page = guest.get(url).get_data(as_text=True)
    _db().execute("INSERT INTO concierge_requests (status, claim_id, item_price_nis, fee_nis, guest_name, guest_email,"
                  " recipient_name) SELECT 'quoted', id, 1, 1, 'R', 'r@example.com', 'x' FROM claims")
    # from a page that was still open: nothing is held again, and they land on the order's own page
    r = guest.post(url + "/again", data=dict(csrf_token=get_csrf(page)), follow_redirects=True)
    assert r.request.path.startswith("/o/") and "Your gift order" in r.get_data(as_text=True)
    assert _claims()["Rivka"]["expires_at"] < "2021"


def test_only_a_hold_that_ran_out(app_module, shop):
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"])
    before = _claims()["Rivka"]["expires_at"]
    assert esc(i18n.T_EN["guest_action_invalid"]) in _again(guest, url)
    assert _claims()["Rivka"]["expires_at"] == before
    assert guest.post(url + "/again").status_code == 400     # no form token
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    assert guest.post("/g/nope/again", data=dict(csrf_token=tok)).status_code == 404


def test_money_is_reserved_again_at_the_price_listed_now(app_module, client, shop):
    slug, ids = shop
    _db().execute("UPDATE registries SET paypal_url='https://paypal.me/couple'")
    guest = app_module.app.test_client()
    tok = get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True))
    url = guest.post(f"/r/{slug}/claim/{ids['Bowl']}", data=dict(csrf_token=tok, guest_name="Rivka", give="cash",
                                                               form_key="k")).location
    assert "paypal.me/couple" in guest.get(url).get_data(as_text=True)
    _lapse()
    _db().execute("UPDATE registry_items SET price_nis=150")
    assert "paypal.me/couple" not in guest.get(url).get_data(as_text=True)
    assert "paypal.me/couple" in _again(guest, url)
    row = _claims()["Rivka"]
    assert (row["amount_minor"], row["price_snapshot_minor"]) == (15000, 15000)


def test_a_chip_in_only_while_its_share_is_open(app_module, shop):
    slug, ids = shop
    _db().execute("UPDATE registries SET paypal_url='https://paypal.me/couple'")
    _db().execute("UPDATE registry_items SET chip_in=1 WHERE name='Kettle'")

    def chip(name, amount):
        guest = app_module.app.test_client()
        tok = get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True))
        return guest, guest.post(f"/r/{slug}/claim/{ids['Kettle']}", data=dict(
            csrf_token=tok, guest_name=name, give="chip", chip_amount=str(amount), form_key=name)).location
    guest, url = chip("Rivka", 120)
    _lapse()
    chip("Leah", 100)                                        # 100 of 200 left: too little for her 120
    assert esc(i18n.T_EN["guest_expired_gone"]) in _again(guest, url)
    _db().execute("UPDATE claims SET amount_minor=8000 WHERE guest_name='Leah'")
    assert "Reserved for you until" in _again(guest, url)
    assert _claims()["Rivka"]["amount_minor"] == 12000


@pytest.mark.parametrize("lang", ["en", "he"])
def test_several_gifts(app_module, shop, lang):
    slug, ids = shop
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    _basket(app_module, slug, [ids["Bowl"], ids["Kettle"]])
    with app_module.app.test_request_context("/"):
        url = "/b/" + app_module.gift_page_token(0, _db().execute("SELECT id FROM claim_groups").fetchone()[0])
    guest = app_module.app.test_client()
    page = guest.get(f"{url}?lang={lang}").get_data(as_text=True)
    assert page.count("/go/i/") == 2 and url + "/again" not in page
    _lapse()
    _give(app_module, slug, ids["Bowl"], email="", name="Leah")
    page = guest.get(url).get_data(as_text=True)
    assert "/go/i/" not in page and esc(T["bpage_over_b"]) in page and esc(T["bpage_all_done"]) not in page
    assert page.count(esc(T["bpage_over_gone"])) == 1 and page.count('type="checkbox" name="claim"') == 2
    page = _again(guest, url)
    assert page.count("/go/i/") == 1 and url + "/again" not in page      # the kettle; the bowl is Leah's
    assert esc(T["bpage_over_gone"]) in page
    held = {r["item_id"] for r in _db().execute("SELECT * FROM claims WHERE expires_at > '2026' AND guest_name='Rivka'")}
    assert held == {ids["Kettle"]}


@pytest.mark.parametrize("state", ["status='reported'", "status='expired'", "expires_at='2020-01-01 00:00:00'"])
def test_the_link_sent_later_does_not_call_a_bowl_a_cash_gift(app_module, shop, state):
    slug, ids = shop
    guest, url = _give(app_module, slug, ids["Bowl"], email="")
    _db().execute("UPDATE claims SET " + state)
    tok = get_csrf(guest.get(url).get_data(as_text=True))
    guest.post(url + "/email", data=dict(csrf_token=tok, email="rivka@example.com"))
    body = _db().execute("SELECT body FROM mail_outbox WHERE to_addr='rivka@example.com'").fetchone()[0]
    assert "cash gift" not in body and "We hold it" not in body and "Bowl" in body and url in body


def test_hebrew_emails_open_hebrew_pages(app_module, shop):
    """Opened in a mail app's own browser there is no session yet, and a phone set to English got English pages."""
    slug, ids = shop
    _db().execute("UPDATE users SET lang='he'")
    guest = app_module.app.test_client()
    tok = get_csrf(guest.get(f"/r/{slug}?lang=he").get_data(as_text=True))
    url = guest.post(f"/r/{slug}/claim/{ids['Bowl']}", data=dict(csrf_token=tok, guest_name="רבקה", form_key="h",
                                                               guest_email="rivka@example.com", give="buy")).location
    guest.post(url + "/report", data=dict(csrf_token=tok))
    guest.post("/my-gifts", data=dict(csrf_token=tok, email="rivka@example.com"))
    mails = _db().execute("SELECT * FROM mail_outbox").fetchall()
    links = [u for m in mails for u in re.findall(r"https?://\S+", m["body"]) if "/go/" not in u and "example.com/" not in u]
    assert len(links) >= 4
    for link in links:
        assert link.endswith("lang=he"), link
    fresh = app_module.app.test_client()
    path = re.search(r"/dashboard\S*", " ".join(links)).group(0)
    r = fresh.get(path, headers={"Accept-Language": "en"})      # logged out: to the log-in page, still in Hebrew
    assert 'lang="he"' in fresh.get(r.location, headers={"Accept-Language": "en"}).get_data(as_text=True)


def test_english_emails_keep_plain_links(app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    assert not [m for m in _db().execute("SELECT body FROM mail_outbox") if "lang=" in m["body"]]


def test_strings_in_both_languages():
    for k in STRINGS:
        assert i18n.T_HE[k] != i18n.T_EN[k] and re.search("[א-ת]", i18n.T_HE[k]), k
        assert set(re.findall(r"{\w+}", i18n.T_HE[k])) == set(re.findall(r"{\w+}", i18n.T_EN[k])), k
