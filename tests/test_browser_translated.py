# -*- coding: utf-8 -*-
"""A guest from France or Russia lets the browser translate the page (2026-12-31). It put the delivery address and the couple's names into other
words too. What has to stay as it is says translate="no"; and a choice in a form carries its own value, not the words shown for it."""
import re
from pathlib import Path

import pytest

from conftest import add_item, create_registry, get_csrf, get_form_key, signup
from test_calendar import _db

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
ADDRESS = "רחוב הרב קוק 12, ירושלים"


def _as_is(html, text):
    """Every place the page shows `text` by itself is left alone by a translator."""
    spots = re.findall(r"<(\w+)([^>]*)>\s*%s\s*</\1>" % re.escape(text), html)
    return bool(spots) and all('translate="no"' in attrs for _tag, attrs in spots)


@pytest.mark.parametrize("url", ["https://example.com/x", ""])
def test_the_address_and_the_names_on_a_guests_page(client, app_module, url):
    signup(client)
    create_registry(client, couple="Shira & Uri")
    add_item(client)
    db = _db()
    db.execute("UPDATE registries SET visibility='public', delivery_note=?, delivery_note_he=?", (ADDRESS, ADDRESS))
    db.commit()
    slug, item = db.execute("SELECT r.slug, i.id FROM registries r JOIN registry_items i ON i.registry_id=r.id").fetchone()
    guest = app_module.app.test_client()
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    assert _as_is(page, "Shira &amp; Uri")
    r = guest.post(f"/r/{slug}/claim/{item}", data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page), guest_name="Pierre", give="buy"))
    db.execute("UPDATE registry_items SET url=?", (url,))   # (without a store's page the address stands in another box)
    db.commit()
    db.close()
    page = guest.get(r.headers["Location"]).get_data(as_text=True)
    assert _as_is(page, ADDRESS) and _as_is(page, "Shira &amp; Uri")
    assert _as_is(guest.get("/find?q=shira").get_data(as_text=True), "Shira &amp; Uri")
    assert _as_is(guest.get("/search?q=shira").get_data(as_text=True), "Shira &amp; Uri")


def test_bank_details_and_the_name_of_the_site_stay(client):
    assert '<bdi dir="ltr" translate="no">{{ shown or value }}</bdi>' in (TEMPLATES / "_abroad.html").read_text(encoding="utf-8")
    page = client.get("/?lang=he").get_data(as_text=True)
    assert page.count('<span class="brand-name" translate="no">Our<em>Bayis</em></span>') == 2


def test_a_choice_carries_its_own_value():
    """<option>2</option> sends what's shown, and a translator changes what's shown."""
    bare = [f.name for f in TEMPLATES.rglob("*.html") for tag in re.findall(r"<option\b(?:[^>%]|%(?!})|%})*>", f.read_text(encoding="utf-8"))
            if "value=" not in tag]
    assert not bare
