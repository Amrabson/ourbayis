# -*- coding: utf-8 -*-
"""What a first home costs: on the checklist since 2026-12-26 (a starting point ticked, the total), and "turn this into my registry"."""
import json
import re

import i18n
import pytest

from conftest import get_csrf, signup, create_registry


def _lines(html):
    """[(group, price, ticked)] of the checklist's lines."""
    out = []
    for tag in re.findall(r'<input type="checkbox" id="ck-[^>]*>', html):
        g = re.search(r'data-group="([^"]*)"', tag)
        out.append((g.group(1) if g else "", int(re.search(r'data-nis="(\d+)"', tag).group(1)), " checked" in tag))
    return out


def _starter_ids(app_module, limit=None):
    with app_module.app.app_context():
        rows = app_module.get_db().execute(
            "SELECT id FROM catalog_items WHERE active=1 AND starter_group != '' ORDER BY id").fetchall()
    ids = [r[0] for r in rows]
    return ids[:limit] if limit else ids


def _tally(html):
    return re.search(r'id="ck-count"[^>]*>([^<]*)<', html).group(1)


def _post(client, ids, **extra):
    client.get("/checklist")
    with client.session_transaction() as s:
        tok = s.get("_csrf")
    data = {f"add_{i}": "1" for i in ids}
    data.update(csrf_token=tok, **extra)
    return client.post("/checklist/start", data=data)


def test_the_old_address_leads_to_the_checklist(client):
    for url, to in (("/setup-cost", "/checklist?start=home"), ("/setup-cost?start=bogus", "/checklist?start=home"),
                    ("/setup-cost?start=minimum&lang=he", "/checklist?start=minimum&lang=he")):
        r = client.get(url)
        assert r.status_code == 301 and r.headers["Location"].endswith(to), url


def test_nothing_is_ticked_without_a_starting_point(client):
    for url in ("/checklist?lang=en", "/checklist?start=bogus&lang=en"):
        html = client.get(url).get_data(as_text=True)
        assert not [ln for ln in _lines(html) if ln[2]] and _tally(html) == "Nothing selected yet"
        assert "data-start=" not in html


@pytest.mark.parametrize("key", ["minimum", "home", "everything"])
def test_a_starting_point_ticks_its_lines_and_adds_them_up(client, app_module, key):
    html = client.get(f"/checklist?start={key}&lang=en").get_data(as_text=True)
    lines, groups = _lines(html), app_module.SETUP_PRESETS[key]
    assert [ln for ln in lines if ln[2]] == [ln for ln in lines if ln[0] in groups] and any(ln[2] for ln in lines)
    ticked = [ln for ln in lines if ln[2]]
    assert "₪{:,}".format(sum(ln[1] for ln in ticked)) in _tally(html) and "%d items" % len(ticked) in _tally(html)
    assert re.search(r'class="chip active" href="/checklist\?start=%s"' % key, html)


def test_each_line_adds_the_price_it_was_counted_at(client, app_module):
    """The total is of the very items "turn this into my registry" adds."""
    html = client.get("/checklist").get_data(as_text=True)
    with app_module.app.app_context():
        price = dict(tuple(r) for r in app_module.get_db().execute("SELECT id, price_nis FROM catalog_items"))
    pairs = re.findall(r'data-nis="(\d+)"[^>]*name="add_(\d+)"', html)
    assert len(pairs) > 60 and all(int(n) == (price[int(i)] or 0) for n, i in pairs)


def test_a_starting_point_is_not_indexed(client):
    plain = client.get("/checklist").get_data(as_text=True)
    assert 'content="noindex' not in plain and re.search(r'rel="canonical" href="[^"]*/checklist"', plain)
    assert 'content="noindex' in client.get("/checklist?start=minimum").get_data(as_text=True)
    assert "/setup-cost" not in client.get("/sitemap.xml").get_data(as_text=True)


def test_faq_jsonld_parses(client):
    html = client.get("/checklist").get_data(as_text=True)
    data = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]
    assert len([d for d in data if d.get("@type") == "FAQPage"][0]["mainEntity"]) == 3


def test_logged_out_post_queues_then_applies_after_signup(client, app_module):
    ids = _starter_ids(app_module, 3)
    r = _post(client, ids)
    assert r.status_code == 302 and r.headers["Location"].endswith("/signup")
    with client.session_transaction() as s:
        assert s["pending_add"] == ids
    signup(client, email="setup@example.com")
    create_registry(client, couple="Setup Couple")
    with app_module.app.app_context():
        got = {r[0] for r in app_module.get_db().execute("SELECT catalog_id FROM registry_items")}
    assert set(ids) <= got


def test_logged_in_post_adds_without_duplicates(client, app_module):
    signup(client, email="li@example.com")
    create_registry(client)
    ids = _starter_ids(app_module, 4)
    r = _post(client, ids[:2])
    assert r.status_code == 302 and "/registry/items" in r.headers["Location"]
    r = _post(client, ids)
    assert r.status_code == 302
    with app_module.app.app_context():
        rows = app_module.get_db().execute(
            "SELECT catalog_id, COUNT(*) FROM registry_items WHERE catalog_id IS NOT NULL GROUP BY catalog_id").fetchall()
    assert sorted(r[0] for r in rows) == sorted(ids)
    assert all(r[1] == 1 for r in rows)


def test_invalid_ids_ignored(client, app_module):
    with app_module.app.app_context():
        db = app_module.get_db()
        gone = db.execute("SELECT id FROM catalog_items WHERE active=1 AND starter_group != '' LIMIT 1").fetchone()[0]
        db.execute("UPDATE catalog_items SET active=0 WHERE id=?", (gone,))
        db.commit()
    good = [i for i in _starter_ids(app_module, 2)]
    client.get("/checklist")
    with client.session_transaction() as s:
        tok = s.get("_csrf")
    data = {f"add_{gone}": "1", "add_abc": "1", "add_-5": "1", "add_": "1", "add_999999": "1", "csrf_token": tok}
    data.update({f"add_{i}": "1" for i in good})
    r = client.post("/checklist/start", data=data)
    assert r.status_code == 302
    with client.session_transaction() as s:
        assert s["pending_add"] == good


def test_pending_cap_respected(client, app_module):
    cap = app_module.ob_checklist.START_CAP
    with app_module.app.app_context():
        db = app_module.get_db()
        for i in range(cap):
            db.execute("INSERT INTO catalog_items (name, name_he, category, price_nis, active, starter_group)"
                       " VALUES (?,?,?,?,1,'kitchen')", (f"Cap {i}", f"קאפ {i}", "kitchen", 10))
        db.commit()
    ids = _starter_ids(app_module)
    assert len(ids) > cap
    _post(client, ids)
    with client.session_transaction() as s:
        assert len(s["pending_add"]) == cap


def test_csrf_enforced(client, app_module):
    client.get("/checklist")
    r = client.post("/checklist/start", data={f"add_{_starter_ids(app_module, 1)[0]}": "1", "csrf_token": "nope"})
    assert r.status_code == 400
    with client.session_transaction() as s:
        assert not s.get("pending_add")


def test_honeypot_and_empty_selection_store_nothing(client, app_module):
    ids = _starter_ids(app_module, 2)
    _post(client, ids, website="http://spam.example")
    _post(client, [])
    with client.session_transaction() as s:
        assert not s.get("pending_add")


def test_no_banned_words_in_new_en_strings():
    banned = re.compile(r"shabbat|\bsafe|secure|cheapest|cheaper|best value|saving", re.I)
    for key, val in i18n.T_EN.items():
        if key.startswith("setup_"):
            assert not banned.search(val), key
    assert set(k for k in i18n.T_EN if k.startswith("setup_")) == set(k for k in i18n.T_HE if k.startswith("setup_"))


def test_out_of_stock_starter_items_show_their_in_stock_stand_in(client, app_module):
    """2026-11-25: an unavailable starter item with an option group is replaced, in the starter picker, by the group's available member closest in price; without an alternative it stays."""
    with app_module.app.app_context():
        db = app_module.get_db()
        row = db.execute("SELECT * FROM catalog_items WHERE active=1 AND starter_group='appliances'"
                         " AND option_group != '' ORDER BY id").fetchone()
        alts = db.execute("SELECT * FROM catalog_items WHERE active=1 AND option_group=? AND id != ? AND url != ''"
                          " AND COALESCE(availability,'') != 'unavailable' AND COALESCE(starter_group,'') = ''",
                          (row["option_group"], row["id"])).fetchall()
        want = min(alts, key=lambda a: (abs(a["price_nis"] - row["price_nis"]), a["price_nis"], a["id"]))
        old = row["availability"]
        db.execute("UPDATE catalog_items SET availability='unavailable' WHERE id=?", (row["id"],))
        db.commit()
        try:
            got = {r["id"] for r in app_module.starter_groups(db)["appliances"]}
            assert want["id"] in got and row["id"] not in got
            # no available alternative: the item itself stays
            db.execute("UPDATE catalog_items SET availability='unavailable' WHERE option_group=?", (row["option_group"],))
            db.commit()
            assert row["id"] in {r["id"] for r in app_module.starter_groups(db)["appliances"]}
        finally:
            db.execute("UPDATE catalog_items SET availability=? WHERE id=?", (old, row["id"]))
            for a in alts:
                db.execute("UPDATE catalog_items SET availability=? WHERE id=?", (a["availability"], a["id"]))
            db.commit()
