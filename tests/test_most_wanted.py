# -*- coding: utf-8 -*-
"""The homepage's most-wanted row follows real registries and gifts once there are enough (2026-12-27)."""
import re

import pytest


@pytest.fixture
def db(app_module):
    with app_module.app.app_context():
        yield app_module.get_db()


def _keys(app_module, db):
    return [r["seed_key"] for r in app_module.most_wanted_items(db)]


def _plain(app_module, db, n=2):
    """Buyable gifts far from the hand-picked twelve, each in no option group."""
    shown = set(_keys(app_module, db))
    rows = db.execute("SELECT * FROM catalog_items WHERE active=1 AND image != '' AND url != '' AND option_group=''"
                      " AND COALESCE(availability, '') != 'unavailable' ORDER BY sort DESC, id DESC").fetchall()
    return [r for r in rows if r["seed_key"] not in shown][:n]


def _registry(db, n):
    uid = db.execute("INSERT INTO users (email, name, pw_hash) VALUES (?, 'X', 'x')", (f"w{n}@example.com",)).lastrowid
    return db.execute("INSERT INTO registries (user_id, slug, title, couple_names) VALUES (?, ?, 'T', 'C')", (uid, f"w{n}")).lastrowid


def _want(db, rid, item, when="now"):
    return db.execute("INSERT INTO registry_items (registry_id, catalog_id, name, created_at) VALUES (?, ?, 'x', datetime('now', ?))",
                      (rid, item["id"], "+0 days" if when == "now" else when)).lastrowid


def test_with_nothing_to_go_by_the_picks_are_ours(app_module, db):
    rows = app_module.most_wanted_items(db)
    assert len(rows) == 12 and rows[0]["featured"]
    groups = [r["option_group"] for r in rows if r["option_group"]]
    assert len(groups) == len(set(groups))


def test_a_gift_moves_up_once_three_couples_want_it(app_module, db):
    a, b = _plain(app_module, db)
    before = _keys(app_module, db)
    for n in range(2):
        _want(db, _registry(db, n), a)
    assert _keys(app_module, db) == before
    _want(db, _registry(db, 2), a)
    assert _keys(app_module, db) == [a["seed_key"]] + before[:11]


def test_one_couple_or_an_old_or_removed_line_does_not_count(app_module, db):
    a, b = _plain(app_module, db)
    before = _keys(app_module, db)
    rid = _registry(db, 0)
    for _ in range(5):
        _want(db, rid, a)
    for n in range(1, 5):
        r = _registry(db, n)
        _want(db, r, a, "-400 days")
        db.execute("UPDATE registry_items SET archived=1 WHERE id=?", (_want(db, r, b),))
    assert _keys(app_module, db) == before


def test_given_counts_for_more_than_wanted(app_module, db):
    a, b = _plain(app_module, db)
    for n in range(4):
        r = _registry(db, n)
        _want(db, r, a)
        if n < 3:
            iid = _want(db, r, b)
            db.execute("INSERT INTO claims (registry_id, item_id, guest_name, kind, status) VALUES (?, ?, 'G', 'item', 'received')", (r, iid))
    assert _keys(app_module, db)[:2] == [b["seed_key"], a["seed_key"]]


def test_gifts_we_sent_without_a_registry_count(app_module, db):
    a, b = _plain(app_module, db)
    for n, status in enumerate(("paid", "ordered", "delivered")):
        db.execute("INSERT INTO concierge_requests (catalog_id, status, guest_email) VALUES (?, ?, ?)", (a["id"], status, f"g{n}@example.com"))
        db.execute("INSERT INTO concierge_requests (catalog_id, status, guest_email) VALUES (?, 'new', ?)", (b["id"], f"g{n}@example.com"))
    keys = _keys(app_module, db)
    assert keys[0] == a["seed_key"] and b["seed_key"] not in keys


def test_out_of_stock_never_shows(app_module, db):
    a, b = _plain(app_module, db)
    for n in range(3):
        _want(db, _registry(db, n), a)
    db.execute("UPDATE catalog_items SET availability='unavailable' WHERE id=?", (a["id"],))
    assert a["seed_key"] not in _keys(app_module, db)
