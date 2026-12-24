"""Easier for guests (2026-12-25): one question for the basket, given gifts folded, asking a couple for their link, and a
gift that isn't on the registry (migration 67)."""
import re

import pytest

from conftest import create_registry, get_csrf, signup
from test_basket_order import _open, _post, shop  # noqa: F401  (fixture)
from test_p2 import _db


@pytest.fixture
def mail_on(app_module, monkeypatch):
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    monkeypatch.setattr(app_module, "_mail_host_trusted", lambda: True)


def _mails():
    return _db().execute("SELECT * FROM mail_outbox ORDER BY id").fetchall()


# ---- the basket asks once
def test_one_answer_for_the_whole_basket(shop):
    guest, slug, ids = shop
    picked = [ids["Kettle"], ids["Platta"], ids["Lamp"]]
    page = _open(guest, slug, picked)
    assert re.search(r'name="give_all" value="buy" checked', page) and 'name="give_all" value="order"' in page
    assert page.count("only-if-order") == 1   # the lamp's store isn't one we order from
    r = _post(guest, slug, picked, ["buy"] * 3, give_all="cash")
    assert r.status_code == 302
    assert [c["kind"] for c in _db().execute("SELECT kind FROM claims")] == ["cash"] * 3


def test_order_them_all_goes_to_the_full_price_and_leaves_the_rest_to_the_guest(shop):
    guest, slug, ids = shop
    picked = [ids["Kettle"], ids["Platta"], ids["Lamp"]]
    page = _post(guest, slug, picked, ["buy"] * 3, give_all="order").get_data(as_text=True)
    assert 'name="step" value="order"' in page and "The rest you" in page
    assert re.search(r'name="give_%d" value="order"' % ids["Kettle"], page)
    assert re.search(r'name="give_%d" value="buy"' % ids["Lamp"], page)
    assert not _db().execute("SELECT 1 FROM claims").fetchone()   # nothing yet


def test_choosing_for_each_gift_still_works_and_comes_back_as_it_was(shop):
    guest, slug, ids = shop
    picked = [ids["Kettle"], ids["Lamp"]]
    back = _post(guest, slug, picked, ["order", "cash"], give_all="each", back="1").get_data(as_text=True)
    assert re.search(r'name="give_all" value="each" checked', back)
    back = _post(guest, slug, picked, ["order", "buy"], back="1").get_data(as_text=True)
    assert re.search(r'name="give_all" value="order" checked', back)   # what every gift has already
    assert 'name="give_all"' not in _open(guest, slug, picked[:1])


# ---- given gifts are folded
def test_given_gifts_are_folded_under_the_open_ones(shop):
    guest, slug, ids = shop
    assert "reg-taken" not in guest.get(f"/r/{slug}").get_data(as_text=True)
    _post(guest, slug, [ids["Lamp"]], ["cash"])
    page = guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    still_open, given = page.split('id="reg-taken"')
    assert f'id="item-{ids["Lamp"]}"' in given and f'id="item-{ids["Kettle"]}"' in still_open
    assert "Already given (1)" in given and '<span class="list-count">3</span>' in still_open
    assert 'id="only-available"' not in page


# ---- the couple's link
def _ask(c, q, name="Faigy Brown", email="faigy@example.com"):
    tok = get_csrf(c.get("/find?q=zzz&lang=en").get_data(as_text=True))
    return c.post("/find/ask", data=dict(csrf_token=tok, q=q, guest_name=name, guest_email=email), follow_redirects=True)


@pytest.fixture
def couple(client, app_module, mail_on):
    signup(client)
    create_registry(client)   # Sarah & Dovid, unlisted
    db = _db()
    db.execute("UPDATE registries SET couple_names='Sarah & Dovid', couple_names_he='שרה ודוד', visibility='unlisted'")
    db.commit()
    db.execute("DELETE FROM mail_outbox")
    db.commit()
    return client, app_module.app.test_client()


@pytest.mark.parametrize("names", ["Sarah Dovid", "dovid & sara", "שרה ודוד"])
def test_a_guest_asks_and_the_couple_sends_the_link(couple, names):
    client, guest = couple
    assert "find-ask" in guest.get("/find?q=Sarah+Dovid&lang=en").get_data(as_text=True)
    said = _ask(guest, names).get_data(as_text=True)
    assert "We don&#39;t show whether they do" in said and "/r/" not in said
    asks = _db().execute("SELECT * FROM link_asks").fetchall()
    assert len(asks) == 1 and len(_mails()) == 1 and "Faigy Brown" in _mails()[0]["subject"]
    _ask(guest, names)                                    # asking again writes to them once
    assert len(_mails()) == 1
    dash = client.get("/dashboard?lang=en").get_data(as_text=True)
    assert "Looking for your registry" in dash and "faigy@example.com" in dash
    client.post("/registry/looking", data=dict(csrf_token=get_csrf(dash), id=asks[0]["id"], do="send"))
    to_guest = _mails()[-1]
    slug = _db().execute("SELECT slug FROM registries").fetchone()[0]
    assert to_guest["to_addr"] == "faigy@example.com" and f"/r/{slug}" in to_guest["body"]
    assert "Sarah" not in to_guest["body"] + to_guest["subject"]   # nothing the couple typed
    assert not _db().execute("SELECT 1 FROM link_asks").fetchone()


def test_the_answer_is_the_same_when_there_is_no_such_couple(couple):
    _client, guest = couple
    strip = lambda h: re.sub(r'value="[^"]*"|\?v=\w+', "", h)  # noqa: E731
    hit, miss = _ask(guest, "Sarah Dovid"), _ask(guest, "Yocheved Zalman")
    assert strip(hit.get_data(as_text=True)) == strip(miss.get_data(as_text=True))
    assert len(_db().execute("SELECT * FROM link_asks").fetchall()) == 1


def test_one_name_or_a_bad_address_is_sent_back(couple):
    _client, guest = couple
    assert _ask(guest, "Sarah").status_code == 400
    assert _ask(guest, "Sarah Dovid", email="nope").status_code == 400
    assert not _db().execute("SELECT 1 FROM link_asks").fetchone()


def test_drafts_and_closed_registries_are_never_told(couple):
    _client, guest = couple
    db = _db()
    for state in ("visibility='draft'", "visibility='unlisted', closed_at='2026-01-01'"):
        db.execute("UPDATE registries SET " + state)
        db.commit()
        _ask(guest, "Sarah Dovid")
    assert not _db().execute("SELECT 1 FROM link_asks").fetchone() and not _mails()


def test_another_couple_cannot_answer(couple, app_module):
    _client, guest = couple
    _ask(guest, "Sarah Dovid")
    other = app_module.app.test_client()
    signup(other, email="other@example.com")
    create_registry(other)
    aid = _db().execute("SELECT id FROM link_asks").fetchone()[0]
    n = len(_mails())
    other.post("/registry/looking", data=dict(csrf_token=get_csrf(other.get("/dashboard").get_data(as_text=True)), id=aid, do="send"))
    assert _db().execute("SELECT 1 FROM link_asks").fetchone() and len(_mails()) == n


# ---- something that isn't on the registry
def _add_catalog(name="Wall clock", key="t-clock", url="https://ksp.co.il/web/item/9", price=300):
    db = _db()
    cid = db.execute("INSERT INTO catalog_items (seed_key, name, category, store, url, price_nis, active)"
                     " VALUES (?,?,'home','KSP',?,?,1)", (key, name, url, price)).lastrowid
    db.commit()
    return cid


def _order(guest, slug, key="t-clock"):
    page = guest.get(f"/concierge/{key}?to={slug}&lang=en").get_data(as_text=True)
    assert f'name="to" value="{slug}"' in page and 'name="street"' not in page
    return guest.post(f"/concierge/{key}", data=dict(csrf_token=get_csrf(page), to=slug, guest_name="Aunt Rivka",
                                                     guest_email="aunt@example.com", currency="USD", consent="1"))


def test_a_gift_from_outside_the_registry_is_ordered_to_the_couple(shop, client):
    guest, slug, ids = shop
    cid = _add_catalog()
    assert f"/r/{slug}/something-else" in guest.get(f"/r/{slug}").get_data(as_text=True)
    page = guest.get(f"/r/{slug}/something-else?q=clock").get_data(as_text=True)
    assert f"/concierge/t-clock?to={slug}" in page
    assert "/concierge/t-kettle?" not in guest.get(f"/r/{slug}/something-else?q=kettle").get_data(as_text=True)   # it's on it
    assert _order(guest, slug).headers["Location"].endswith("/concierge/thanks")
    db = _db()
    row = db.execute("SELECT * FROM registry_items WHERE catalog_id=?", (cid,)).fetchone()
    claim = db.execute("SELECT * FROM claims").fetchone()
    req = db.execute("SELECT * FROM concierge_requests").fetchone()
    assert row["archived"] == 3 and claim["item_id"] == row["id"] and claim["status"] == "reserved"
    assert req["claim_id"] == claim["id"] and req["registry_id"] == claim["registry_id"] and req["street"] == ""
    # never on the registry, nor among the gifts the couple removed; on their dashboard it says what it is
    assert "Wall clock" not in guest.get(f"/r/{slug}").get_data(as_text=True)
    assert "Wall clock" not in client.get("/registry/items").get_data(as_text=True)
    dash = client.get("/dashboard?lang=en").get_data(as_text=True)
    assert "Wall clock" in dash and "Not from your registry" in dash
    assert "t-clock?" not in guest.get(f"/r/{slug}/something-else?q=clock").get_data(as_text=True)   # nobody gives a second


def test_the_same_gift_twice_is_refused_and_free_again_after_a_cancel(shop):
    guest, slug, _ids = shop
    _add_catalog()
    _order(guest, slug)
    _order(guest, slug)
    assert _db().execute("SELECT COUNT(*) FROM concierge_requests").fetchone()[0] == 1
    db = _db()
    db.execute("UPDATE claims SET status='cancelled'")
    db.commit()
    assert _order(guest, slug).headers["Location"].endswith("/concierge/thanks")


def test_an_order_past_its_hold_can_still_be_paid_unless_they_have_one_by_now(shop, client, app_module):
    guest, slug, _ids = shop
    _add_catalog()
    _order(guest, slug)
    db = _db()
    db.execute("UPDATE claims SET expires_at=datetime('now','-1 day')")
    db.commit()

    def gone():
        with app_module.app.test_request_context():
            conn = app_module.get_db()
            return app_module._concierge_hold_gone(conn, conn.execute("SELECT * FROM concierge_requests").fetchone())
    assert not gone()
    _order(app_module.app.test_client(), slug)   # someone else picks the same thing meanwhile
    assert gone()


def test_a_gift_that_is_on_the_registry_is_given_from_there(shop):
    guest, slug, ids = shop
    r = guest.get(f"/concierge/t-kettle?to={slug}")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/r/{slug}#item-{ids['Kettle']}")


def test_a_couple_can_keep_to_their_registry(shop):
    guest, slug, _ids = shop
    _add_catalog()
    db = _db()
    db.execute("UPDATE registries SET preferences_json='{\"no_else\": \"1\"}'")
    db.commit()
    assert "something-else" not in guest.get(f"/r/{slug}").get_data(as_text=True)
    assert guest.get(f"/r/{slug}/something-else").status_code == 302
    assert 'name="street"' in guest.get(f"/concierge/t-clock?to={slug}").get_data(as_text=True)   # an ordinary order


# ---- the couple's side
def test_list_check_spells_out_only_what_would_help(shop, client):
    page = client.get("/registry/check?lang=en").get_data(as_text=True)
    assert "gifts are open to guests now" in page and "check-score" not in page
    assert "Only a few" in page or "Nothing open" in page
    assert "Plenty" not in page
