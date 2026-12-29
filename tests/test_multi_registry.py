# -*- coding: utf-8 -*-
"""Several registries per account (2026-12-10): switcher, start another, helpers, export, delete, summary."""
import json
import os
import re
import sqlite3

from conftest import add_item, create_registry, get_csrf, signup


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _another(client, title, couple="Dov & Chana"):
    page = client.get("/registry/new?another=1")
    html = page.get_data(as_text=True)
    assert page.status_code == 200 and "<form" in html
    return client.post("/registry/new?another=1", data=dict(
        csrf_token=get_csrf(html), title=title, couple_names=couple, event_type="wedding", is_public="1"))


def _csrf(client):
    return get_csrf(client.get("/account").get_data(as_text=True))


def _rid(title):
    return _db().execute("SELECT id FROM registries WHERE title=?", (title,)).fetchone()["id"]


def _switch(client, rid, **kw):
    return client.post(f"/registry/switch/{rid}", data=dict(csrf_token=_csrf(client), **kw))


def _two(client):
    signup(client)
    create_registry(client, title="First Home")
    r = _another(client, "Baby Registry")
    assert r.status_code == 302
    return _rid("First Home"), _rid("Baby Registry")


def test_second_registry_becomes_active_and_switching_works(client):
    a, b = _two(client)
    dash = client.get("/dashboard").get_data(as_text=True)
    assert "Baby Registry" in dash and "Your registries" in dash
    add_item(client, name="Crib")
    assert "Start another registry" in client.get("/dashboard").get_data(as_text=True)
    db = _db()
    assert db.execute("SELECT COUNT(*) FROM registry_items WHERE registry_id=?", (b,)).fetchone()[0] == 1
    assert _switch(client, a, next="/registry/items").headers["Location"].endswith("/registry/items")
    add_item(client, name="Platta")
    assert db.execute("SELECT name FROM registry_items WHERE registry_id=?", (a,)).fetchone()["name"] == "Platta"
    assert "First Home" in client.get("/dashboard").get_data(as_text=True)
    # unsafe next is ignored
    assert _switch(client, b, next="//evil.com").headers["Location"].endswith("/dashboard")


def test_switching_to_someone_elses_registry_is_404(app):
    c1, c2 = app.test_client(), app.test_client()
    signup(c1)
    create_registry(c1, title="Mine")
    signup(c2, email="x@y.com", name="Other")
    create_registry(c2, title="Theirs")
    assert _switch(c1, _rid("Theirs")).status_code == 404
    assert _switch(c1, 99999).status_code == 404


def test_stale_rid_falls_back(client):
    a, b = _two(client)
    db = _db()
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("DELETE FROM registries WHERE id=?", (b,))
    db.commit()
    html = client.get("/dashboard").get_data(as_text=True)
    assert "First Home" in html and "Baby Registry" not in html
    with client.session_transaction() as s:
        assert s["rid"] == a   # (the browser keeps the one it shows)


def test_cap_of_ten(client):
    signup(client)
    create_registry(client, title="R0")
    for i in range(1, 10):
        assert _another(client, f"R{i}").status_code == 302
    r = client.post("/registry/new?another=1", data=dict(
        csrf_token=_csrf(client), title="R10", couple_names="X", event_type="wedding", is_public="1"))
    assert r.status_code == 302 and r.headers["Location"].endswith("/dashboard")
    assert _db().execute("SELECT COUNT(*) FROM registries").fetchone()[0] == 10
    r = client.get("/registry/new?another=1")
    assert r.status_code == 302 and r.headers["Location"].endswith("/dashboard")


def test_helper_of_one_accepts_invite_to_another_and_can_switch(app):
    owner_a, owner_b, helper = app.test_client(), app.test_client(), app.test_client()
    signup(owner_a, email="a@x.com", name="Alef")
    create_registry(owner_a, title="Alef Home")
    signup(owner_b, email="b@x.com", name="Bet")
    create_registry(owner_b, title="Bet Home")
    signup(helper, email="h@x.com", name="Helper")
    paths = []
    for owner in (owner_a, owner_b):
        html = owner.get("/registry/people").get_data(as_text=True)
        owner.post("/registry/people/invite", data=dict(csrf_token=get_csrf(html), label="H"))
        page = owner.get("/registry/people").get_data(as_text=True)
        link = re.search(r'data-copy="(https?://[^"]+/join/[^"]+)"', page).group(1)
        paths.append("/" + link.split("://", 1)[1].split("/", 1)[1])
    for p in paths:
        html = helper.get(p).get_data(as_text=True)
        assert "Join and start helping" in html
        assert helper.post(p, data=dict(csrf_token=get_csrf(html))).status_code == 302
    assert "Bet Home" in helper.get("/dashboard").get_data(as_text=True)   # the last accepted is active
    _switch(helper, _rid("Alef Home"))
    assert "Alef Home" in helper.get("/dashboard").get_data(as_text=True)
    # an account that owns a registry can also help with another
    html = owner_b.get("/registry/people").get_data(as_text=True)
    owner_b.post("/registry/people/invite", data=dict(csrf_token=get_csrf(html), label="A"))
    link = re.search(r'data-copy="(https?://[^"]+/join/[^"]+)"',
                     owner_b.get("/registry/people").get_data(as_text=True)).group(1)
    html = owner_a.get("/" + link.split("://", 1)[1].split("/", 1)[1]).get_data(as_text=True)
    assert "Join and start helping" in html


def test_export_lists_both_and_delete_removes_both(client):
    a, b = _two(client)
    add_item(client, name="Crib")
    data = json.loads(client.get("/account/export.json").get_data(as_text=True))
    assert [r["registry"]["title"] for r in data["registries"]] == ["First Home", "Baby Registry"]
    assert any(i["name"] == "Crib" for r in data["registries"] for i in r["items"])
    html = client.get("/account").get_data(as_text=True)
    assert "First Home" in html and "Baby Registry" in html and "Switch to it" in html
    client.post("/account/delete", data=dict(csrf_token=get_csrf(html), current_password="password1"))
    db = _db()
    assert db.execute("SELECT COUNT(*) FROM registries").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM registry_items").fetchone()[0] == 0


def test_weekly_summary_one_email_with_a_section_per_registry(client, app_module):
    a, b = _two(client)
    db = _db()
    for rid in (a, b):
        db.execute("INSERT INTO claims (registry_id, guest_name, kind, status, thanked) VALUES (?,?,?,?,?)",
                   (rid, "Aunt", "cash", "reported", 0))
    db.commit()
    with app_module.app.test_request_context("/"):
        assert app_module.send_digests(app_module.get_db()) == 1
    mails = db.execute("SELECT * FROM mail_outbox WHERE subject LIKE '%week%'").fetchall()
    assert len(mails) == 1
    body = mails[0]["body"]
    assert "First Home" in body and "Baby Registry" in body and "2 registries" in mails[0]["subject"]


def test_migration_43_keeps_memberships_and_allows_several(tmp_path):
    import ob_db
    db = ob_db.connect(str(tmp_path / "m.db"))
    ob_db.migrate(db)
    db.execute("DROP TABLE registry_members")
    db.execute("""CREATE TABLE registry_members (
        registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
        added_at TEXT NOT NULL DEFAULT (datetime('now')), notify INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (registry_id, user_id))""")
    for i in (1, 2):
        db.execute("INSERT INTO users (id, email, pw_hash, name) VALUES (?,?,?,?)", (i, f"u{i}@x.com", "x", "U"))
    for i in (1, 2):
        db.execute("INSERT INTO registries (id, user_id, slug, title, couple_names) VALUES (?,?,?,?,?)",
                   (i, 1, f"s{i}", f"T{i}", "C"))
    db.execute("INSERT INTO registry_members (registry_id, user_id, notify) VALUES (1, 2, 1)")
    db.execute("DELETE FROM schema_migrations WHERE version=43")
    ob_db.migrate(db)
    row = db.execute("SELECT * FROM registry_members").fetchall()
    assert len(row) == 1 and row[0]["notify"] == 1 and row[0]["user_id"] == 2
    db.execute("INSERT INTO registry_members (registry_id, user_id) VALUES (2, 2)")   # no longer UNIQUE(user_id)
    assert db.execute("SELECT COUNT(*) FROM registry_members").fetchone()[0] == 2
    assert not ob_db.pending_migrations(db)


def test_double_clicked_create_makes_one_registry(client):
    signup(client)
    create_registry(client, title="First Home")
    _another(client, "Baby Registry", couple="Dov & Chana")
    _another(client, "Baby Registry", couple="Dov & Chana")  # the second click of a double-click
    n = _db().execute("SELECT COUNT(*) FROM registries WHERE couple_names='Dov & Chana'").fetchone()[0]
    assert n == 1


def test_migration_44_indexes_registries_by_owner(app_module):
    db = _db()
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='registries'")}
    assert {"ix_registries_user", "ix_registries_visibility"} <= names
    plan = " ".join(r[-1] for r in db.execute("EXPLAIN QUERY PLAN SELECT * FROM registries WHERE user_id=1"))
    assert "ix_registries_user" in plan
