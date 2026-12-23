# -*- coding: utf-8 -*-
"""2026-12-24 (v9): a couple's thank-you cards and registry picture, and the rebuilt tick lists."""
import os
import re
import sqlite3

from conftest import create_registry, get_csrf, signup


def _db():
    return sqlite3.connect(os.environ["OB_DB_PATH"])


def _outside(client, name="Cohen family", gift="salad bowl"):
    page = client.get("/dashboard/thanks").get_data(as_text=True)
    r = client.post("/dashboard/thanks/outside", data=dict(csrf_token=get_csrf(page), giver_name=name, gift=gift, lang="en"))
    assert r.status_code == 302
    with _db() as db:
        return db.execute("SELECT MAX(id) FROM outside_gifts").fetchone()[0]


def test_thank_you_card_is_filled_in_from_the_note(client):
    signup(client)
    create_registry(client)
    gid = _outside(client)
    thanks = client.get("/dashboard/thanks?lang=en").get_data(as_text=True)
    assert f'href="/dashboard/thanks/o{gid}/card"' in thanks
    card = client.get(f"/dashboard/thanks/o{gid}/card").get_data(as_text=True)
    assert 'id="card-to"' in card and 'value="Cohen family"' in card and 'value="Thank you!"' in card
    text = re.search(r'<textarea id="card-text"[^>]*>([^<]*)<', card).group(1)
    assert "the salad bowl" in text and "Dear" not in text and "With love" not in text   # the card has its own To and From
    assert 'content="noindex' in card and 'id="card-kind"' not in card
    assert f'href="/dashboard/thanks#thanks-o{gid}"' in card


def test_thank_you_card_escapes_what_a_guest_typed(client):
    signup(client)
    create_registry(client)
    gid = _outside(client, name='"><script>x', gift="</textarea><b>")
    card = client.get(f"/dashboard/thanks/o{gid}/card").get_data(as_text=True)
    assert "<script>x" not in card and "</textarea><b>" not in card


def test_thank_you_card_only_for_the_couple_it_belongs_to(client, app_module):
    signup(client)
    create_registry(client)
    gid = _outside(client)
    for bad in ("o999999", "999999", "x", "o", "o1x", "9" * 40):
        assert client.get(f"/dashboard/thanks/{bad}/card").status_code == 404, bad
    other = app_module.app.test_client()
    assert other.get(f"/dashboard/thanks/o{gid}/card").status_code == 302   # to the login page
    signup(other, email="other@example.com")
    assert other.get(f"/dashboard/thanks/o{gid}/card").status_code == 404
    create_registry(other)
    assert other.get(f"/dashboard/thanks/o{gid}/card").status_code == 404


def test_registry_picture_has_the_link_and_the_code(client):
    signup(client)
    assert client.get("/registry/share/picture").status_code == 302
    create_registry(client)
    with _db() as db:
        db.execute("UPDATE registries SET visibility='unlisted', cover='olive'")
        slug = db.execute("SELECT slug FROM registries ORDER BY id DESC").fetchone()[0]
    assert 'href="/registry/share/picture"' in client.get("/registry/share?lang=en").get_data(as_text=True)
    for lang, words in (("en", "Our registry"), ("he", "הרשימה שלנו")):
        page = client.get("/registry/share/picture?lang=" + lang).get_data(as_text=True)
        assert 'data-qr="/dashboard/qr.svg"' in page and re.search(rf'data-link="https?://[^"]+/r/{slug}(\?lang=he)?"', page)
        assert re.search(rf'id="card-from" value="[^"?]+/r/{slug}"', page)   # the printed link is the short one
        assert f'value="{words}"' in page and 'content="noindex' in page
        assert re.search(r'value="olive"[^>]* checked', page)


def test_no_picture_for_a_draft_nobody_can_open(client):
    signup(client)
    create_registry(client)
    with _db() as db:
        db.execute("UPDATE registries SET visibility='draft'")
    assert client.get("/registry/share/picture").headers["Location"].endswith("/registry/share")
    assert "/registry/share/picture" not in client.get("/registry/share").get_data(as_text=True)


def test_public_card_page_can_say_thank_you(client):
    page = client.get("/card?lang=en").get_data(as_text=True)
    assert '<option value="thanks" data-head="Thank you!"' in page and "data-qr" not in page


def test_tick_lists_show_a_picture_or_a_drawing_for_every_gift(client):
    signup(client)
    create_registry(client)
    for path in ("/setup-cost", "/registry/items/starter", "/build-my-list?start=empty"):
        page = client.get(path).get_data(as_text=True)
        rows = page.split('class="starter-card ')[1:] or page.split('class="starter-card"')[1:]
        assert len(rows) > 10, path
        for row in rows:
            assert 'type="checkbox" name="add_' in row and "#ill-" in row and "starter-price" in row, path


def test_the_sign_up_band_is_only_for_visitors(client):
    assert "footer-signoff" in client.get("/guides").get_data(as_text=True)
    for path in ("/", "/signup", "/login", "/forgot"):
        assert "footer-signoff" not in client.get(path).get_data(as_text=True), path
    signup(client)
    assert "footer-signoff" not in client.get("/guides").get_data(as_text=True)
