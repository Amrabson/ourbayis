# -*- coding: utf-8 -*-
"""The couple's keilim: milchig, fleishig or pareve, and what's been toiveled (/registry/keilim, 2026-12-25)."""
import pytest

from conftest import create_registry, get_csrf, signup
from test_p2 import _db


@pytest.fixture
def home(client):
    signup(client)
    create_registry(client)
    db = _db()
    reg = db.execute("SELECT id FROM registries").fetchone()[0]
    for name, he, cat, status in (("Stockpot — 12 L", "סיר", "kitchen", "received"), ("Kiddush cup", "גביע", "judaica", "received"),
                                  ("Shabbos candlesticks", "פמוטים", "judaica", "received"), ("Towels", "מגבות", "bedding", "received"),
                                  ("Frying pan", "מחבת", "kitchen", "reserved")):
        item = db.execute("INSERT INTO registry_items (registry_id, name, name_he, category) VALUES (?,?,?,?)",
                          (reg, name, he, cat)).lastrowid
        db.execute("INSERT INTO claims (registry_id, item_id, guest_name, status, kind, qty) VALUES (?,?,'Rivka',?,'item',1)",
                   (reg, item, status))
    db.execute("INSERT INTO home_records (registry_id, name) VALUES (?, 'Cake plate')", (reg,))
    db.commit()
    return client


def _key(name):
    db = _db()
    r = db.execute("SELECT c.id FROM claims c JOIN registry_items i ON i.id=c.item_id WHERE i.name LIKE ?", (name + "%",)).fetchone()
    return "c%d" % r[0] if r else "r%d" % db.execute("SELECT id FROM home_records WHERE name=?", (name,)).fetchone()[0]


def _save(client, fetch=True, **data):
    page = client.get("/registry/keilim").get_data(as_text=True)
    return client.post("/registry/keilim", data=dict(data, csrf_token=get_csrf(page)),
                       headers={"X-Requested-With": "fetch"} if fetch else {})


def test_only_what_arrived_and_may_be_keilim(home):
    page = home.get("/registry/keilim").get_data(as_text=True)
    for there in ("Stockpot", "Kiddush cup", "Cake plate"):
        assert there in page
    for not_there in ("candlesticks", "Towels", "Frying pan"):
        assert not_there not in page.split("<main")[1]
    assert "3 not checked off yet" in page and "Ask your rav" in page
    he = home.get("/registry/keilim?lang=he").get_data(as_text=True)
    assert "סיר" in he and "גביע" in he and "3 כלים עוד לא סומנו" in he


def test_each_tap_saves_itself(home):
    pot, plate = _key("Stockpot"), _key("Cake plate")
    r = _save(home, **{"side_" + pot: "fleishig"})
    assert r.get_json() == dict(ok=True, left="3 not checked off yet")
    assert _save(home, **{"tevila_" + pot: "done"}).get_json()["left"] == "2 not checked off yet"
    _save(home, **{"tevila_" + plate: "no"})
    rows = {r["name"]: r for r in _db().execute("SELECT * FROM home_records")}
    assert (rows[""]["side"], rows[""]["tevila"], rows["Cake plate"]["tevila"]) == ("fleishig", "done", "no")
    page = home.get("/registry/keilim").get_data(as_text=True)
    assert page.index("Kiddush cup") < page.index("Stockpot") < page.index("Cake plate")   # what's still to do comes first
    assert "One not checked off yet" in page
    # the receipts page still has everything, with what was marked
    receipts = home.get("/registry/receipts").get_data(as_text=True)
    assert "Stockpot" in receipts and "Towels" in receipts


def test_without_the_script_and_with_nonsense(home):
    pot = _key("Stockpot")
    r = _save(home, fetch=False, **{"side_" + pot: "milchig", "tevila_" + pot: "done", "side_c9999": "milchig"})
    assert r.status_code == 302
    _save(home, **{"side_" + pot: "purple"})
    _save(home, **{"tevila_" + pot: "<b>"})
    rows = _db().execute("SELECT side, tevila FROM home_records WHERE claim_id IS NOT NULL").fetchall()
    assert [tuple(r) for r in rows] == [("milchig", "done")]


def test_a_receipt_keeps_the_marks_and_the_export_has_them(home):
    pot = _key("Stockpot")
    _save(home, **{"side_" + pot: "fleishig", "tevila_" + pot: "done"})
    page = home.get("/registry/receipts").get_data(as_text=True)
    home.post("/registry/receipts", data=dict(csrf_token=get_csrf(page), claim_id=pot[1:], note="Drawer"))
    row = _db().execute("SELECT * FROM home_records WHERE claim_id=?", (pot[1:],)).fetchone()
    assert (row["note"], row["side"], row["tevila"]) == ("Drawer", "fleishig", "done")
    assert '"fleishig"' in home.get("/account/export.json").get_data(as_text=True)


def test_for_the_couple_only(home, app_module):
    other = app_module.app.test_client()
    assert "/login" in other.get("/registry/keilim").headers["Location"]
    signup(other, email="other@example.com")
    create_registry(other)
    pot = _key("Stockpot")
    _save(other, **{"side_" + pot: "milchig"})
    assert not _db().execute("SELECT 1 FROM home_records WHERE side != ''").fetchone()
    assert "Nothing here yet" in other.get("/registry/keilim").get_data(as_text=True)
