# -*- coding: utf-8 -*-
"""Scheduled run 2 of 2026-12-22: the share kit's message for family abroad tells US guests they can send dollars
by Zelle or to the couple's US account (without the details themselves), and mentions money at all when the couple
has only an Israeli account. Also: after a guest reveals the US details, the cash form switches to dollars."""
from pathlib import Path

import i18n
from test_transfers import FULL, _db, _setup
from test_us_details import US

BASE = Path(__file__).resolve().parent.parent


def _abroad(client, lang="en"):
    from app import share_messages
    reg = _db().execute("SELECT * FROM registries").fetchone()
    with client.application.test_request_context("/"):
        return next(m["text"] for m in share_messages(reg, lang) if m["kind"] == "abroad")


def test_zelle_is_mentioned_but_not_given(client):
    _setup(client, paypal=False, **US)
    for lang, T in (("en", i18n.T_EN), ("he", i18n.T_HE)):
        text = _abroad(client, lang)
        assert T["share_msg_abroad_zelle"].strip() in text
        assert T["share_msg_abroad_usbank"].strip() not in text
        assert T["share_msg_abroad_cash"].strip() not in text   # no PayPal or Israeli account to point to
        for secret in (US["us_zelle"], US["us_account"], US["us_routing"]):
            assert secret not in text


def test_us_bank_only(client):
    _setup(client, paypal=False, **dict(US, us_zelle=""))
    text = _abroad(client)
    assert i18n.T_EN["share_msg_abroad_usbank"].strip() in text and "Zelle" not in text
    assert US["us_account"] not in text


def test_israeli_account_alone_counts_as_a_way_to_send_money(client):
    _setup(client, paypal=False, **FULL)
    text = _abroad(client)
    assert i18n.T_EN["share_msg_abroad_cash"].strip() in text and "From the US" not in text


def test_nothing_to_send_money_to(client):
    _setup(client, paypal=False)
    text = _abroad(client, "he")
    assert i18n.T_HE["share_msg_abroad_cash"].strip() not in text and "Zelle" not in text


def test_share_page_shows_it(client):
    _setup(client, paypal=True, **US)
    html = client.get("/registry/share").get_data(as_text=True)
    assert "From the US you can send dollars by Zelle" in html and US["us_zelle"] not in html


def test_pay_links_for_an_item_without_its_registry(app_module):
    with app_module.app.test_request_context("/"):
        assert app_module.reg_pay_links_for_item({"registry_id": 999999}) == []


def test_revealing_us_details_switches_the_cash_form_to_dollars():
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8")
    block = js[js.index("data-us-reveal"):js.index('"Add" on a catalog card')]
    assert 'closest(".cash-steps")' in block and 'cur.value = "USD"' in block
