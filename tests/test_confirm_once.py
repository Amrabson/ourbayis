# -*- coding: utf-8 -*-
"""Small answers a visitor gets (fixed 2026-12-22): a form that asks "are you sure?" asks once, and a product request with
a mistyped email says that no answer can come."""
from pathlib import Path

import pytest

import i18n
from conftest import get_csrf

BASE = Path(__file__).resolve().parent.parent


def test_clicks_inside_a_form_do_not_ask():
    """`closest("[data-confirm]")` also found the form around the click, so the password box of "Delete account" asked
    on every click, and the button asked twice (once for the click, once for the submit)."""
    js = (BASE / "static/app.js").read_text(encoding="utf-8")
    assert 'closest("[data-confirm]")' not in js
    assert 'closest("button[data-confirm], a[data-confirm], input[data-confirm]")' in js
    assert 'form.hasAttribute("data-confirm")' in js


@pytest.mark.parametrize("lang", ["en", "he"])
def test_product_request_with_a_bad_email_says_so(client, lang):
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    said = T["req_email_bad"].replace("'", "&#39;")
    for email, bad in (("rivka@gmail", True), ("", False), ("rivka@example.com", False)):
        tok = get_csrf(client.get(f"/catalog?lang={lang}").get_data(as_text=True))
        page = client.post("/request-product", data=dict(csrf_token=tok, text="A bread bin", email=email),
                           follow_redirects=True).get_data(as_text=True)
        assert (said in page) is bad and T["req_done"].replace("'", "&#39;") in page
