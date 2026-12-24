# -*- coding: utf-8 -*-
"""A couple whose only way to get money is a bank account (Israeli or US) or Zelle: guests can send money for a gift
with no store link, so the couple's own pages must not say that it can't be given, and what guests read must not
point them to a payment link that isn't there (fixed 2026-12-22). Chip-in and funds still need a payment link."""
from pathlib import Path

import pytest

import i18n
from conftest import add_item, get_csrf
from test_transfers import FULL, _db, _setup
from test_us_details import US

BASE = Path(__file__).resolve().parent.parent
WAYS = {"israeli": FULL, "us": US}


@pytest.fixture(params=sorted(WAYS))
def bank_only(request, client):
    slug = _setup(client, paypal=False, **WAYS[request.param])
    add_item(client, name="Bath mat", price_nis="120", url="")
    return slug


def test_gifts_page_does_not_ask_for_a_link(client, bank_only):
    html = client.get("/registry/items").get_data(as_text=True)
    assert "Bath mat" in html
    assert i18n.T_EN["needs_link_note"] not in html and i18n.T_EN["items_needs_link_one"] not in html


def test_gifts_page_still_asks_when_there_is_no_way_to_give(client):
    _setup(client, paypal=False)
    add_item(client, name="Bath mat", price_nis="120", url="")
    html = client.get("/registry/items").get_data(as_text=True)
    assert i18n.T_EN["needs_link_note"] in html and i18n.T_EN["items_needs_link_one"] in html


def test_dashboard_counts_the_gifts_as_ready(client, app_module, bank_only):
    for n in range(4):
        add_item(client, name="Towel %d" % n, price_nis="50", url="")
    seen = []
    real = app_module._dashboard_checklist
    app_module._dashboard_checklist = lambda *a: seen.append(dict(real(*a))) or real(*a)
    client.get("/dashboard")
    assert seen[0]["gifts"] and seen[0]["payment"]


def test_list_check_knows_guests_can_send_money(client, app_module, bank_only):
    add_item(client, name="Fridge", price_nis="4000", url="https://ksp.co.il/web/item/1")
    with client.application.test_request_context("/"):
        reg = _db().execute("SELECT * FROM registries").fetchone()
        check = app_module.list_check(app_module.get_db(), reg)
    assert check["pay"] and not check["cant_give"]
    assert check["chip_suggest"]["name"] == "Fridge" and check["fund_suggest"]   # a bank account or Zelle is enough (v13)


def test_guest_is_not_sent_to_a_payment_link(client, app_module, bank_only):
    item_id = _db().execute("SELECT id FROM registry_items WHERE name='Bath mat'").fetchone()[0]
    for lang, word in (("en", "payment link"), ("he", "קישור התשלום")):
        guest = app_module.app.test_client()
        page = guest.get(f"/r/{bank_only}?lang={lang}").get_data(as_text=True)
        dialog = page[page.index(f'id="claim-{item_id}"'):]
        dialog = dialog[:dialog.index("</dialog>")]
        assert word not in dialog
        html = guest.post(f"/r/{bank_only}/claim/{item_id}", follow_redirects=True, data=dict(
            csrf_token=get_csrf(page), guest_name="Rivky", guest_email="rivky@example.com", give="cash",
            form_key="k-" + lang)).get_data(as_text=True)
        assert (i18n.T_HE if lang == "he" else i18n.T_EN)["guest_reserved_note_cash"] in html and word not in html
        body = _db().execute("SELECT body FROM mail_outbox WHERE to_addr='rivky@example.com' ORDER BY id DESC"
                             " LIMIT 1").fetchone()[0]
        assert word not in body and "120" in body
        db = _db()
        db.execute("DELETE FROM claims")
        db.commit()


def test_shared_money_strings_name_no_single_way():
    for key in ("guest_reserved_note_cash", "mail_guest_cash_body", "mail_guest_next_cash", "mail_guest_many_body",
                "claim_cash_opt_note", "claim_cash_only_note", "basket_line_cash", "check_cant_give", "check_pay_ok"):
        assert "payment link" not in i18n.T_EN[key], key
        assert "קישור התשלום" not in i18n.T_HE[key] and "קישור תשלום" not in i18n.T_HE[key], key


def _css():
    return (BASE / "static" / "style.css").read_text(encoding="utf-8")


def test_dashboard_gift_rows_are_one_column_on_a_phone():
    """The phone rule has to come after the wide one (same specificity), or the buttons run off a small screen."""
    css = _css()
    wide = css.rindex(".dash-gifts .gift-row { grid-template-columns: minmax(14rem, 1fr) auto; }")
    assert "@media (max-width: 640px) { .dash-gifts .gift-row { grid-template-columns: minmax(0, 1fr); } }" in css[wide:]


def test_hebrew_examples_in_auto_direction_boxes_are_right_to_left():
    assert 'html[dir="rtl"] [dir="auto"]:placeholder-shown { direction: rtl; }' in _css()
