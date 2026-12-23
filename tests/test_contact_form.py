# -*- coding: utf-8 -*-
"""The contact form (2026-12-23): a mistyped address or an empty message comes back with what was typed, and someone who
leaves no address isn't told we'll get back to them."""
import pytest

import i18n
from conftest import get_csrf
from test_find_gift import _db, esc


def _send(client, lang, **data):
    page = client.get(f"/contact?lang={lang}").get_data(as_text=True)
    return client.post("/contact", data=dict(csrf_token=get_csrf(page), **data),
                       follow_redirects=True).get_data(as_text=True)


def _count():
    return _db().execute("SELECT COUNT(*) FROM messages").fetchone()[0]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_bad_address_keeps_what_was_typed(client, lang):
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    page = _send(client, lang, name="Rivka <b>", email="rivka@gmail", topic="partner", body="A long </textarea> question")
    assert esc(T["contact_email_bad"]) in page and _count() == 0
    assert 'value="rivka@gmail"' in page and 'value="Rivka &lt;b&gt;"' in page
    assert "A long &lt;/textarea&gt; question</textarea>" in page and 'value="partner" selected' in page
    assert esc(T["contact_done"]) in _send(client, lang, name="Rivka", email="rivka@gmail.com", body="A question")
    assert _count() == 1


@pytest.mark.parametrize("lang", ["en", "he"])
def test_empty_message_and_no_address(client, lang):
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    page = _send(client, lang, name="Rivka", body="   ")
    assert esc(T["contact_empty"]) in page and 'value="Rivka"' in page and _count() == 0
    page = _send(client, lang, body="Your phone line is down")
    assert esc(T["contact_done_noemail"]) in page and esc(T["contact_done"]) not in page and _count() == 1
