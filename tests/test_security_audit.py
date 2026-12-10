# -*- coding: utf-8 -*-
"""Pre-launch security audit (2026-12-11): one regression test per fix."""
import hashlib
import os
import sqlite3
import time

from conftest import add_item, create_registry, get_csrf, signup


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _tok(client, path="/login"):
    return get_csrf(client.get(path).get_data(as_text=True))


def test_headers_csp_extras_and_no_hsts_off_https(client):
    r = client.get("/")
    csp = r.headers["Content-Security-Policy"]
    assert "object-src 'none'" in csp and "form-action 'self'" in csp and "script-src 'self'" in csp
    assert "Permissions-Policy" in r.headers and "Strict-Transport-Security" not in r.headers


def test_hsts_only_with_secure_cookies(app):
    app.config["SESSION_COOKIE_SECURE"] = True
    r = app.test_client().get("/", base_url="https://localhost")
    assert r.headers["Strict-Transport-Security"].startswith("max-age=")


def test_non_ascii_csrf_token_is_400_not_500(client):
    client.get("/login")
    r = client.post("/login", data={"csrf_token": "é☃", "email": "a@b.c", "password": "x"})
    assert r.status_code == 400


def test_private_pages_are_no_store(client):
    signup(client)
    create_registry(client)
    for path in ("/account", "/registry/share"):
        assert client.get(path).headers["Cache-Control"] == "no-store"


def test_draft_registry_takes_no_stranger_reservations_or_cash(app):
    owner, guest = app.test_client(), app.test_client()
    signup(owner)
    create_registry(owner)
    add_item(owner)
    db = _db()
    db.execute("UPDATE registries SET visibility='draft'")
    db.commit()
    reg = db.execute("SELECT * FROM registries").fetchone()
    item = db.execute("SELECT id FROM registry_items").fetchone()
    tok = _tok(guest, "/")
    r = guest.post(f"/r/{reg['slug']}/claim/{item['id']}", data=dict(csrf_token=tok, guest_name="G"))
    assert r.status_code == 404
    r = guest.post(f"/r/{reg['slug']}/cash", data=dict(csrf_token=tok, guest_name="G"))
    assert r.status_code == 404
    assert db.execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0


def test_other_accounts_item_and_claim_are_404(app):
    c1, c2 = app.test_client(), app.test_client()
    signup(c1)
    create_registry(c1, title="Mine")
    add_item(c1)
    signup(c2, email="x@y.com", name="Other")
    create_registry(c2, title="Theirs")
    db = _db()
    item = db.execute("SELECT id FROM registry_items").fetchone()["id"]
    tok = _tok(c2, "/account")
    assert c2.post(f"/registry/items/{item}/update", data=dict(csrf_token=tok, delete="1")).status_code == 404
    assert c2.get(f"/registry/items/{item}/edit").status_code == 404
    assert c2.post("/claim/1/confirm", data=dict(csrf_token=tok)).status_code == 404
    assert db.execute("SELECT COUNT(*) FROM registry_items").fetchone()[0] == 1


def test_login_locks_one_account_across_addresses(client):
    signup(client)
    client.post("/logout", data=dict(csrf_token=_tok(client, "/account")))
    db = _db()
    key = hashlib.sha256(b"a@b.com").hexdigest()[:32]
    for _ in range(10):
        db.execute("INSERT INTO rate_events (bucket, key, ts) VALUES ('login_fail', ?, ?)", (key, time.time()))
    db.commit()
    r = client.post("/login", data=dict(csrf_token=_tok(client), email="a@b.com", password="password1"))
    assert r.status_code == 429


def test_failed_login_is_counted_per_account(client):
    client.post("/login", data=dict(csrf_token=_tok(client), email="nobody@x.com", password="x"))
    n = _db().execute("SELECT COUNT(*) FROM rate_events WHERE bucket='login_fail'").fetchone()[0]
    assert n == 1


def _forgot_setup(app_module, monkeypatch, secure, base_url):
    monkeypatch.setenv("OB_SMTP_HOST", "h")
    monkeypatch.setenv("OB_SMTP_USER", "u")
    monkeypatch.setenv("OB_SMTP_PASS", "p")
    monkeypatch.setattr(app_module, "send_mail", lambda *a, **k: 1)
    c = app_module.app.test_client()
    signup(c)
    c.post("/logout", data=dict(csrf_token=_tok(c, "/account")))
    app_module.app.config["SESSION_COOKIE_SECURE"] = secure
    monkeypatch.setattr(app_module, "BASE_URL", base_url)
    return c


def test_reset_link_never_built_from_untrusted_host(app_module, monkeypatch):
    c = _forgot_setup(app_module, monkeypatch, secure=True, base_url="")
    r = c.post("/forgot", data=dict(csrf_token=_tok(c, "/forgot"), email="a@b.com"))
    assert r.status_code == 302 and "/contact" in r.headers["Location"]
    assert _db().execute("SELECT COUNT(*) FROM password_resets").fetchone()[0] == 0


def test_reset_works_with_pinned_base_url(app_module, monkeypatch):
    c = _forgot_setup(app_module, monkeypatch, secure=True, base_url="https://ourbayis.com")
    c.post("/forgot", data=dict(csrf_token=_tok(c, "/forgot"), email="a@b.com"))
    assert _db().execute("SELECT COUNT(*) FROM password_resets").fetchone()[0] == 1


def test_forgot_rate_key_is_hashed_and_bounded(app_module, monkeypatch):
    c = _forgot_setup(app_module, monkeypatch, secure=False, base_url="")
    c.post("/forgot", data=dict(csrf_token=_tok(c, "/forgot"), email="x" * 5000 + "@b.com"))
    keys = [r["key"] for r in _db().execute("SELECT key FROM rate_events")]
    assert keys and all(len(k) <= 64 for k in keys)


def test_contact_subject_and_fields_are_capped(app_module, monkeypatch):
    sent = []
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", "owner@x.com")
    monkeypatch.setattr(app_module, "send_mail", lambda to, subj, body, **k: sent.append((subj, body, k)))
    c = app_module.app.test_client()
    c.post("/contact", data=dict(csrf_token=_tok(c, "/contact"), body="hi", name="N" * 900,
                                 topic="t\r\nBcc: evil@x.com" + "z" * 500, email="a@b.com"))
    subj, body, _k = sent[0]
    assert "\n" not in subj and len(subj) < 80 and len(body.split("\n")[0]) < 200


def test_account_delete_password_guess_is_rate_limited(client):
    signup(client)
    codes = []
    for _ in range(10):
        r = client.post("/account/delete", data=dict(csrf_token=_tok(client, "/account"), current_password="nope"))
        codes.append(r.status_code)
    assert 429 in codes
    assert _db().execute("SELECT COUNT(*) FROM users").fetchone()[0] == 1
