# -*- coding: utf-8 -*-
"""Guests in the US (2026-12-21): the couple's own Zelle / US bank account, shown on request, and the
transfer-service links for couples. The site never receives or forwards money."""
import re

import i18n
from conftest import get_csrf
from test_transfers import FULL, _db, _page, _save, _setup

AJAX = {"X-Requested-With": "fetch"}
US = dict(us_holder="Dina Cohen", us_zelle="dina@example.com", us_routing="021000021", us_account="99887766551",
          us_kind="savings")


def _modal(html):
    return re.search(r'<dialog class="modal" id="cash-modal".*?</dialog>', html, re.S).group(0)


def _ask(app_module, slug, headers=None, lang="en"):
    c = app_module.app.test_client()
    tok = get_csrf(c.get(f"/r/{slug}?lang={lang}").get_data(as_text=True))
    return c.post(f"/r/{slug}/us", data=dict(csrf_token=tok), headers=headers or {})


def test_validation(app_module):
    v = app_module.ob_security.validate_us
    assert v("", "", "", "", "checking") == (dict.fromkeys(app_module.US_COLS, ""), None)
    assert v("Dina", "dina@example.com", "", "", "")[1] is None
    assert v("Dina", "+1 (212) 555-0147", "", "", "")[0]["us_zelle"] == "(212) 555-0147"
    assert v("Dina", "050-1234567", "", "", "")[1] == "us_err_zelle"        # an Israeli mobile can't take Zelle
    assert v("Dina", "dina@nowhere", "", "", "")[1] == "us_err_zelle"
    data, err = v("Dina", "", "0210-0002-1", "99 8877", "bogus")
    assert err is None and (data["us_routing"], data["us_account"], data["us_kind"]) == ("021000021", "998877", "checking")
    assert v("Dina", "", "021000022", "998877", "")[1] == "us_err_routing"
    assert v("Dina", "", "000000000", "998877", "")[1] == "us_err_routing"
    for partial in (("Dina", "", "", ""), ("", "dina@example.com", "", ""), ("Dina", "", "021000021", ""),
                    ("Dina", "", "", "998877"), ("Dina", "", "021000021", "12")):
        assert v(*partial, "checking")[1] == "us_err_incomplete", partial


def test_form_saves_needs_password_and_masks_the_email(client, app_module):
    _setup(client, paypal=False)
    assert "US details need" in _save(client, us_holder="Dina Cohen").get_data(as_text=True)
    _save(client, current_password="wrong", **US)
    assert not _db().execute("SELECT us_account FROM registries").fetchone()[0]
    _save(client, **US)
    row = _db().execute("SELECT * FROM registries").fetchone()
    assert {k: row[k] for k in US} == US
    body = _db().execute("SELECT body FROM mail_outbox ORDER BY id DESC LIMIT 1").fetchone()[0]
    assert "ending in 6551" in body and US["us_account"] not in body
    page = client.get("/registry/edit").get_data(as_text=True)
    assert US["us_account"] in page and 'value="savings" selected' in page


def test_the_page_offers_them_but_never_holds_them(client, app_module):
    slug = _setup(client, paypal=False, **US)
    for lang in ("en", "he"):
        html = _page(app_module, slug, lang)
        modal = _modal(html)
        assert (i18n.T_HE if lang == "he" else i18n.T_EN)["us_h"] in modal and "data-us-reveal" in modal
        for secret in (US["us_zelle"], US["us_routing"], US["us_account"]):
            assert secret not in html
    assert re.search(r"<details[^>]*\bopen\b", _modal(_page(app_module, slug)))


def test_reveal(client, app_module):
    slug = _setup(client, **US)
    r = _ask(app_module, slug, AJAX)
    assert r.status_code == 200 and r.headers["Cache-Control"] == "no-store"
    html = r.get_json()["html"]
    for k in ("us_holder", "us_zelle", "us_routing", "us_account"):
        assert 'data-copy="%s"' % US[k] in html
    assert "Savings" in html
    r = _ask(app_module, slug, lang="he")                       # without JavaScript: a page of its own
    assert US["us_account"] in r.get_data(as_text=True) and "<html" in r.get_data(as_text=True)
    assert r.headers["X-Robots-Tag"] == "noindex"


def test_reveal_is_guarded(client, app_module):
    slug = _setup(client, **US)
    c = app_module.app.test_client()
    r = c.get(f"/r/{slug}/us")   # a page it is not: back to the registry
    assert r.status_code == 302 and r.headers["Location"] == f"/r/{slug}"
    c.get(f"/r/{slug}")
    assert c.post(f"/r/{slug}/us").status_code == 400           # no form token
    assert _ask(app_module, slug).status_code == 200
    codes = [_ask(app_module, slug).status_code for _ in range(21)]
    assert codes[0] == 200 and codes[-1] == 429
    db = _db()
    db.execute("DELETE FROM rate_events"), db.execute("UPDATE registries SET visibility='draft'"), db.commit()
    c = app_module.app.test_client()
    tok = get_csrf(c.get("/login").get_data(as_text=True))
    assert c.post(f"/r/{slug}/us", data=dict(csrf_token=tok)).status_code == 404
    db.execute("UPDATE registries SET visibility='public', us_account='12'"), db.commit()   # a bad row never shows
    assert _ask(app_module, slug).status_code == 404


def test_zelle_alone_makes_cash_gifts_possible(client, app_module):
    slug = _setup(client, paypal=False, us_holder="Dina Cohen", us_zelle="dina@example.com")
    html = _page(app_module, slug)
    assert 'id="cash-modal"' in html and "Zelle" in _modal(html)
    assert "Routing" not in _ask(app_module, slug, AJAX).get_json()["html"]
    c = app_module.app.test_client()
    page = c.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    r = c.post(f"/r/{slug}/cash", data=dict(csrf_token=get_csrf(page), guest_name="Aunt Rivka", amount="180",
                                            currency="USD", form_key="k1"), follow_redirects=True)
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "dina@example.com" not in html and "data-us-reveal" in html


def test_israeli_and_us_accounts_side_by_side(client, app_module):
    slug = _setup(client, paypal=False, **FULL, **US)
    modal = _modal(_page(app_module, slug))
    assert modal.index("Sending from the US?") < modal.index("Sending from abroad?")
    assert len(re.findall(r"<details[^>]*\bopen\b", modal)) == 1


def test_couple_gets_the_transfer_links_and_clicks_are_counted(client, app_module):
    _setup(client, paypal=False)
    assert "for=couple" not in client.get("/dashboard?lang=en").get_data(as_text=True)
    db = _db()
    for k, v in US.items():
        db.execute("UPDATE registries SET %s=?" % k, (v,))
    db.commit()
    assert "for=couple" not in client.get("/dashboard?lang=en").get_data(as_text=True)      # no money yet
    db.execute("INSERT INTO claims (registry_id, guest_name, kind, status, amount_minor, currency)"
               " SELECT id, 'Aunt Rivka', 'cash', 'reported', 18000, 'USD' FROM registries")
    db.commit()
    dash = client.get("/dashboard?lang=en").get_data(as_text=True)
    assert 'href="/go/transfer/wise?for=couple"' in dash and "referral fee" in dash
    r = client.get("/go/transfer/wise?for=couple", headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) Chrome/120"})
    assert r.status_code == 302 and r.headers["Location"].startswith("https://wise.com/")
    names = {x["name"] for x in db.execute("SELECT name FROM funnel_events WHERE n>0")}
    assert {"transfer_click", "transfer_click_couple"} <= names
