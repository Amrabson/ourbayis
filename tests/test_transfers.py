# -*- coding: utf-8 -*-
"""'Sending from abroad?' (2026-12-08): the couple's optional Israeli bank account, shown in the cash-gift window
with transfer-service links. The site never receives or forwards money."""
import json
import os
import re
import sqlite3

import pytest

from conftest import add_item, create_registry, get_csrf, signup


def make_iban(bank="010", branch="684", account="0000012345678"):
    """A valid Israeli IBAN built with the ISO 13616 mod-97 algorithm (made-up bank/branch/account)."""
    bban = bank + branch + account
    rearranged = bban + "IL" + "00"
    n = int("".join(str(int(c, 36)) for c in rearranged))
    check = 98 - n % 97
    return "IL%02d%s" % (check, bban)


IBAN = make_iban()


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _setup(client, paypal=True, **bank):
    signup(client, email="couple@example.com")
    create_registry(client, couple="Dina & Yossi")
    db = _db()
    db.execute("UPDATE registries SET visibility='public'" + (", paypal_url='https://paypal.me/dinayossi'" if paypal else ""))
    for k, v in bank.items():
        db.execute("UPDATE registries SET %s=?" % k, (v,))
    db.commit()
    return db.execute("SELECT slug FROM registries").fetchone()["slug"]


FULL = dict(bank_holder="Dina Cohen", bank_code="10", bank_branch="684", bank_account="12345678")


def _page(app_module, slug, lang="en"):
    return app_module.app.test_client().get(f"/r/{slug}?lang={lang}").get_data(as_text=True)


# ---------------------------------------------------------------- validation helper
def test_iban_checks(app_module):
    sec = app_module.ob_security
    assert sec.iban_ok(IBAN)
    assert sec.iban_ok(" " + IBAN[:4].lower() + " " + IBAN[4:8] + "-" + IBAN[8:] + " ")
    bad = IBAN[:-1] + str((int(IBAN[-1]) + 1) % 10)
    assert not sec.iban_ok(bad)
    assert not sec.iban_ok("GB" + IBAN[2:])
    assert not sec.iban_ok(IBAN[:-1])


def test_fill_from_iban_and_mismatch(app_module):
    sec = app_module.ob_security
    data, err = sec.validate_bank("Dina Cohen", "", "", "", IBAN)
    assert err is None
    assert (data["bank_code"], data["bank_branch"], data["bank_account"]) == ("10", "684", "12345678")
    data, err = sec.validate_bank("Dina Cohen", "12", "684", "12345678", IBAN)
    assert err == "bank_err_mismatch"
    data, err = sec.validate_bank("Dina Cohen", "0", "", "", IBAN)  # "Other" + IBAN: filled from the IBAN
    assert err is None and data["bank_code"] == "10"


def test_partial_is_an_error_and_empty_is_off(app_module):
    sec = app_module.ob_security
    assert sec.validate_bank("", "", "", "", "")[1] is None
    assert sec.validate_bank("Dina", "", "", "", "")[1] == "bank_err_incomplete"
    assert sec.validate_bank("", "10", "684", "12345678", "")[1] == "bank_err_incomplete"
    assert sec.validate_bank("Dina", "10", "684", "", "")[1] == "bank_err_incomplete"
    assert sec.validate_bank("Dina", "10", "6841", "12345678", "")[1] == "bank_err_incomplete"
    assert sec.validate_bank("Dina", "10", "684", "1", "")[1] == "bank_err_incomplete"
    assert sec.validate_bank("Dina", "0", "684", "12345678", "")[1] == "bank_err_incomplete"
    assert sec.validate_bank("Dina", "10", "684", "12345678", "IL12")[1] == "bank_err_iban"
    assert sec.validate_bank("Dina", "10", "684", "12345678", "")[1] is None


# ---------------------------------------------------------------- the registry form
def _save(client, **extra):
    page = client.get("/registry/edit").get_data(as_text=True)
    assert 'id="rf-bank"' in page
    data = dict(csrf_token=get_csrf(page), title="Our Home", couple_names="Dina & Yossi", event_type="wedding",
                visibility="public", current_password="password1")
    data.update(extra)
    return client.post("/registry/edit", data=data, follow_redirects=True)


def test_form_saves_bank_and_rejects_partial(client, app_module):
    _setup(client, paypal=False)
    r = _save(client, bank_holder="Dina Cohen")
    assert "Bank details need" in r.get_data(as_text=True)
    assert _db().execute("SELECT bank_holder FROM registries").fetchone()[0] in ("", None)
    r = _save(client, bank_holder="Dina Cohen", bank_iban=IBAN)
    row = _db().execute("SELECT * FROM registries").fetchone()
    assert (row["bank_code"], row["bank_branch"], row["bank_account"]) == ("10", "684", "12345678")
    assert row["bank_iban"] == IBAN


def test_changing_bank_needs_the_password(client, app_module):
    _setup(client, paypal=False, **FULL)
    r = _save(client, current_password="wrong", bank_holder="Someone Else", bank_code="10", bank_branch="684",
              bank_account="12345678")
    assert _db().execute("SELECT bank_holder FROM registries").fetchone()[0] == "Dina Cohen"


# ---------------------------------------------------------------- guest side
def test_modal_block_only_with_complete_details(client, app_module):
    slug = _setup(client)
    assert "bank-dl" not in _page(app_module, slug)  # pay link only: no abroad block
    db = _db()
    db.execute("UPDATE registries SET bank_holder='Dina Cohen'")  # partial
    db.commit()
    assert "bank-dl" not in _page(app_module, slug)
    for k, v in FULL.items():
        db.execute("UPDATE registries SET %s=?" % k, (v,))
    db.commit()
    html = _page(app_module, slug)
    modal = re.search(r'<dialog class="modal" id="cash-modal".*?</dialog>', html, re.S).group(0)
    assert "Sending from abroad?" in modal and "Dina Cohen" in modal and "LUMIILIT" in modal
    assert "12345678" in modal and 'data-copy="684"' in modal and "IBAN" not in modal
    assert 'href="/go/transfer/wise"' in modal and 'href="/go/transfer/remitly"' in modal
    assert "nofollow sponsored noopener" in modal and "referral fee" in modal
    assert "<details" in modal and not re.search(r'<details[^>]*open', modal)  # closed while a pay link exists
    he = _page(app_module, slug, "he")
    assert "שולחים מחו״ל?" in he


def test_iban_row_shown_when_given(client, app_module):
    slug = _setup(client, bank_iban=IBAN, **FULL)
    modal = re.search(r'<dialog class="modal" id="cash-modal".*?</dialog>', _page(app_module, slug), re.S).group(0)
    assert f'data-copy="{IBAN}"' in modal


def test_bank_only_shows_cash_card_and_chip_in(client, app_module):
    slug = _setup(client, paypal=False, **FULL)
    html = _page(app_module, slug)
    assert 'class="cash-card"' in html and 'id="cash-modal"' in html
    modal = re.search(r'<dialog class="modal" id="cash-modal".*?</dialog>', html, re.S).group(0)
    assert "<details" in modal and re.search(r'<details[^>]*\bopen\b', modal)  # open when there are no pay links
    assert "pay-btn" not in modal
    app_module_db = _db()
    app_module_db.execute(
        "INSERT INTO registry_items (registry_id, name, price_nis, url, qty_wanted, chip_in) VALUES"
        " ((SELECT id FROM registries), 'Fund', 1000, '', 1, 1)")
    app_module_db.commit()
    html = _page(app_module, slug)
    assert 'name="chip_amount"' in html   # since v13 a bank account is enough for a shared gift


def test_no_details_no_cash_card(client, app_module):
    slug = _setup(client, paypal=False)
    html = _page(app_module, slug)
    assert 'id="cash-modal"' not in html


def test_sample_has_no_bank_block(client, app_module):
    html = app_module.app.test_client().get("/sample?lang=en").get_data(as_text=True)
    assert "bank-dl" not in html and "/go/transfer/" not in html


# ---------------------------------------------------------------- redirect route
def test_transfer_redirects(client, app_module):
    c = app_module.app.test_client()
    r = c.get("/go/transfer/wise")
    assert r.status_code == 302 and r.headers["Location"].startswith("https://wise.com/")
    r = c.get("/go/transfer/remitly?to=https://evil.example")
    assert r.status_code == 302 and r.headers["Location"].startswith("https://www.remitly.com/")
    assert c.get("/go/transfer/evil").status_code == 404


def test_affiliate_wrap_rule_applies(client, app_module):
    with app_module.app.app_context():
        app_module.get_db().execute(
            "INSERT INTO affiliate_rules (host, kind, param, value, active, direct)"
            " VALUES ('wise.com', 'wrap', '', 'https://p.example.com/c?u={url}', 1, 0)")
    r = app_module.app.test_client().get("/go/transfer/wise")
    assert r.status_code == 302 and r.headers["Location"].startswith("https://p.example.com/c?u=")
    assert "wise.com" in r.headers["Location"]


# ---------------------------------------------------------------- export, dashboard, migration
def test_export_includes_bank_fields(client, app_module):
    _setup(client, **FULL)
    data = json.loads(client.get("/account/export.json").get_data(as_text=True))
    for k, v in FULL.items():
        assert data["registry"][k] == v
    assert "bank_iban" in data["registry"]


def test_dashboard_tip_until_bank_added(client, app_module):
    _setup(client)
    add_item(client)
    assert "#rf-bank" in client.get("/dashboard").get_data(as_text=True)
    db = _db()
    for k, v in FULL.items():
        db.execute("UPDATE registries SET %s=?" % k, (v,))
    db.commit()
    assert "#rf-bank" not in client.get("/dashboard").get_data(as_text=True)


def test_migration_42_adds_columns(app_module):
    assert len(app_module.ob_db.MIGRATIONS) >= 42
    cols = {r[1] for r in _db().execute("PRAGMA table_info(registries)")}
    assert {"bank_holder", "bank_code", "bank_branch", "bank_account", "bank_iban"} <= cols


# ---------------------------------------------------------------- strings
NEW_KEYS = ["abroad_h", "abroad_intro", "abroad_disclosure", "bank_legend", "bank_hint", "bank_holder", "bank_bank",
            "bank_branch", "bank_account", "bank_iban", "bank_bic", "bank_copy", "bank_optional", "bank_err_iban",
            "bank_err_mismatch", "bank_err_incomplete", "bank_tip", "mail_bank_line"]


def test_new_keys_in_both_languages_without_banned_words(app_module):
    import i18n
    banned_en = re.compile(r"\b(safe|safely|safety|secure|securely|security|best|top|leading|#1)\b", re.I)
    banned_he = ("בטוח", "בטיחות", "מאובטח", "מוביל", "הכי טוב")
    for k in NEW_KEYS:
        assert k in i18n.T_EN and k in i18n.T_HE, k
        assert not banned_en.search(i18n.T_EN[k]), k
        assert not any(w in i18n.T_HE[k] for w in banned_he), k
        assert "Shabbat" not in i18n.T_EN[k]
    assert "{couple}" in i18n.T_EN["abroad_intro"] and "{couple}" in i18n.T_HE["abroad_intro"]


def test_guest_gift_page_shows_bank_details_for_a_bank_only_registry(client, app_module):
    from conftest import get_form_key
    slug = _setup(client, paypal=False, **FULL)
    g = app_module.app.test_client()
    page = g.get(f"/r/{slug}").get_data(as_text=True)
    r = g.post(f"/r/{slug}/cash", data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page),
                                             guest_name="Cousin Dov", amount="50", currency="USD"))
    assert r.status_code == 302 and "/g/" in r.headers["Location"]
    html = g.get(r.headers["Location"]).get_data(as_text=True)
    assert 'class="he-fields abroad" open' in html and "Dina Cohen" in html
    assert 'class="pay-btn-row"' not in html  # no pay links: no empty button row
    assert "/go/transfer/wise" in html
