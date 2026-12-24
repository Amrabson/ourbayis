"""A gift a guest reserved to buy themselves, handed to us to order (2026-12-24)."""
import argparse
import re

import pytest

import manage
from conftest import get_csrf
from test_basket_order import _post, shop  # noqa: F401  (fixture)
from test_p2 import _db


def _reserve(guest, slug, ids):
    """Reserve these gifts "I'll buy it myself"; the private page's path."""
    r = _post(guest, slug, ids, ["buy"] * len(ids))
    return r.headers["Location"].split("?")[0].replace("http://localhost", "")


def _send(guest, path, **over):
    page = guest.get(path, follow_redirects=True).get_data(as_text=True)
    data = dict(csrf_token=get_csrf(page), claim=re.findall(r'name="claim" value="(\d+)"', page),
                guest_name="Aunt Rivka", guest_email="aunt@example.com", currency="USD", consent="1")
    data.update(over)
    return guest.post(path.split("?")[0], data=data)


def test_one_gift_keeps_its_reservation(shop):
    guest, slug, ids = shop
    page = _reserve(guest, slug, [ids["Kettle"]])
    before = _db().execute("SELECT * FROM claims").fetchone()
    html = guest.get(page).get_data(as_text=True)
    assert page + "/order" in html
    form = guest.get(page + "/order").get_data(as_text=True)
    assert "Mazel tov!" in form and "₪200" in form and 'value="aunt@example.com"' in form and "Your reservation stays yours" in form
    r = _send(guest, page + "/order")
    assert r.status_code == 302 and r.headers["Location"].endswith("/concierge/thanks")
    db = _db()
    after = db.execute("SELECT * FROM claims").fetchall()
    assert len(after) == 1 and after[0]["id"] == before["id"] and after[0]["status"] == "reserved"
    assert after[0]["expires_at"] > before["expires_at"]
    q = db.execute("SELECT * FROM concierge_requests").fetchall()
    assert len(q) == 1 and q[0]["claim_id"] == before["id"] and q[0]["registry_id"] and q[0]["street"] == ""
    # their link now opens the order: nothing to buy, report or cancel by hand, and it can't be sent twice
    r = guest.get(page, follow_redirects=True)
    html = r.get_data(as_text=True)
    assert r.request.path.startswith("/o/") and f'data-was="g{before["id"]}"' in html
    assert page + "/report" not in html and page + "/cancel" not in html and page + "/order" not in html
    assert "ksp.co.il" not in html and "/go/" not in html
    assert guest.get(page + "/order").status_code == 302
    for do in ("report", "cancel"):
        guest.post(page + "/" + do, data=dict(csrf_token=get_csrf(html)))
    assert _db().execute("SELECT status FROM claims").fetchone()[0] == "reserved"
    assert _db().execute("SELECT COUNT(*) FROM concierge_requests").fetchone()[0] == 1


def test_details_are_checked(shop):
    guest, slug, ids = shop
    page = _reserve(guest, slug, [ids["Kettle"]])
    for over in ({"guest_email": "nope"}, {"consent": ""}, {"guest_name": ""}):
        assert _send(guest, page + "/order", **over).status_code == 400
    assert _db().execute("SELECT COUNT(*) FROM concierge_requests").fetchone()[0] == 0
    assert guest.get("/g/nope/order").status_code == 404 and guest.get("/b/nope/order").status_code == 404


def test_not_offered_when_we_cant_or_neednt(shop):
    guest, slug, ids = shop
    page = _reserve(guest, slug, [ids["Lamp"]])   # a store abroad
    assert page + "/order" not in guest.get(page).get_data(as_text=True)
    assert guest.get(page + "/order").status_code == 302
    page = _reserve(guest, slug, [ids["Kettle"]])
    html = guest.get(page).get_data(as_text=True)
    guest.post(page + "/report", data=dict(csrf_token=get_csrf(html)))   # bought it after all
    assert page + "/order" not in guest.get(page).get_data(as_text=True)
    assert _send(guest, page + "/order").status_code == 302
    assert _db().execute("SELECT COUNT(*) FROM concierge_requests").fetchone()[0] == 0


def test_a_hold_that_ran_out_comes_back_only_while_free(shop):
    guest, slug, ids = shop
    page = _reserve(guest, slug, [ids["Kettle"]])
    db = _db()
    db.execute("UPDATE claims SET expires_at='2020-01-01 00:00:00'")
    db.commit()
    assert page + "/order" in guest.get(page).get_data(as_text=True)
    other = _reserve(guest, slug, [ids["Kettle"]])   # someone else takes it
    assert page + "/order" not in guest.get(page).get_data(as_text=True)
    assert _send(guest, page + "/order").status_code == 302
    assert _db().execute("SELECT COUNT(*) FROM concierge_requests").fetchone()[0] == 0
    assert other + "/order" in guest.get(other).get_data(as_text=True)


def test_from_a_basket_all_or_one(shop):
    guest, slug, ids = shop
    page = _reserve(guest, slug, [ids["Kettle"], ids["Platta"], ids["Lamp"]])
    assert page.startswith("/b/")
    kettle = _db().execute("SELECT id FROM claims WHERE item_id=?", (ids["Kettle"],)).fetchone()[0]
    assert f"{page}/order?claim={kettle}" in guest.get(page).get_data(as_text=True)
    assert _send(guest, f"{page}/order?claim={kettle}").status_code == 302
    assert [r[0] for r in _db().execute("SELECT claim_id FROM concierge_requests")] == [kettle]
    html = guest.get(page).get_data(as_text=True)
    assert "We&#39;re ordering this for you" in html and "Platta" in html and "Lamp" in html
    # the gift we order is out of what they buy, report or cancel
    guest.post(page + "/cancel", data=dict(csrf_token=get_csrf(html), claim=kettle))
    guest.post(page + "/report", data=dict(csrf_token=get_csrf(html), claim=kettle))
    assert _db().execute("SELECT status FROM claims WHERE id=?", (kettle,)).fetchone()[0] == "reserved"
    form = guest.get(page + "/order").get_data(as_text=True)
    assert "Platta" in form and "Lamp" not in form and "₪1,000" in form


def test_all_of_a_basket_is_one_order(shop):
    guest, slug, ids = shop
    page = _reserve(guest, slug, [ids["Kettle"], ids["Platta"]])
    assert _send(guest, page + "/order").status_code == 302
    rows = _db().execute("SELECT * FROM concierge_requests ORDER BY id").fetchall()
    assert len(rows) == 2 and {r["together"] for r in rows} == {rows[0]["id"]}
    assert guest.get(page).status_code == 200 and guest.get(page + "?lang=he").status_code == 200
    # the couple still sees two gifts taken, not four
    assert _db().execute("SELECT COUNT(*) FROM claims WHERE status='reserved'").fetchone()[0] == 2


def test_cancelling_the_order_frees_the_gift(shop):
    guest, slug, ids = shop
    page = _reserve(guest, slug, [ids["Kettle"]])
    _send(guest, page + "/order")
    track = guest.get(page).headers["Location"].split("?")[0]
    guest.post(track + "/cancel", data=dict(csrf_token=get_csrf(guest.get(track).get_data(as_text=True))))
    assert _db().execute("SELECT status FROM claims").fetchone()[0] == "cancelled"
    assert "data-gone" in guest.get(page, follow_redirects=True).get_data(as_text=True)


@pytest.mark.parametrize("address", ("", "Rechov Hadugma 8, Jerusalem"))
def test_the_couple_is_asked_for_a_missing_address(shop, app_module, monkeypatch, address):
    guest, slug, ids = shop
    page = _reserve(guest, slug, [ids["Kettle"]])
    db = _db()
    db.execute("UPDATE registries SET delivery_note=?, delivery_note_he=''", (address,))
    db.commit()
    seen = []
    monkeypatch.setattr(app_module, "send_mail", lambda to, subj, body, **k: seen.append(body))
    assert _send(guest, page + "/order").status_code == 302
    assert any("no delivery address on your registry" in b for b in seen) is (not address)


@pytest.mark.parametrize("names,many", ((["Kettle"], False), (["Kettle", "Platta"], True), (["Lamp"], None)))
def test_the_reminder_offers_it(shop, monkeypatch, names, many):
    guest, slug, ids = shop
    _reserve(guest, slug, [ids[n] for n in names])
    db = _db()
    db.execute("UPDATE claims SET created_at=datetime('now','-9 days')")
    db.execute("DELETE FROM mail_queue") if db.execute(
        "SELECT 1 FROM sqlite_master WHERE name='mail_queue'").fetchone() else None
    db.commit()
    monkeypatch.setenv("OB_BASE_URL", "https://ourbayis.example")
    seen = []
    monkeypatch.setattr(manage.ob_mail, "enqueue", lambda d, to, subj, body, html=None, **k: seen.append((body, html)))
    manage.cmd_remind_claims(argparse.Namespace(dry_run=False))
    body, html = seen[0]
    if many is None:
        assert "/order" not in body
        return
    link = re.search(r"https://ourbayis\.example(/[gb]/[^\s?]+/order)", body)
    assert link and link.group(1).startswith("/b/" if many else "/g/") and "/order" in html
    assert body.index("/order") < body.index("Thank you for helping")
    assert guest.get(link.group(1)).status_code == 200
