# -*- coding: utf-8 -*-
"""Running the site with someone else (2026-12-26): one menu, a front page of what needs doing, a helper's login, who has an
order and who did what."""
import re

from test_concierge import _catalog, _post  # noqa: F401
from test_p1 import admin_login, get_csrf
from test_p2 import _db

PW = "a-helpers-long-password"


def _run(sql, *args):
    db = _db()
    try:
        return db.execute(sql, args).fetchall()
    finally:
        db.commit()
        db.close()


def _html(c, url):
    return c.get(url).get_data(as_text=True)


def _link(owner, name="Dovid"):
    tok = get_csrf(_html(owner, "/admin/people"))
    page = owner.post("/admin/people", data=dict(csrf_token=tok, do="invite", name=name), follow_redirects=True).get_data(as_text=True)
    return re.search(r"/admin/join/[\w-]+", page).group(0)


def _join(m, link, username="dovid"):
    c = m.app.test_client()
    page = _html(c, link)
    r = c.post(link, data=dict(csrf_token=get_csrf(page), username=username, password=PW))
    if r.status_code == 302:
        tok = get_csrf(_html(c, "/admin/login"))
        c.post("/admin/login", data=dict(csrf_token=tok, username=username, password=PW))
    return c, r


def _pair(m):
    owner = m.app.test_client()
    admin_login(owner)
    helper, r = _join(m, _link(owner))
    assert r.status_code == 302
    return owner, helper


def test_the_link_is_shown_once_works_once_and_can_be_cancelled(client, app_module):
    owner = app_module.app.test_client()
    admin_login(owner)
    link = _link(owner)
    assert link not in _html(owner, "/admin/people")          # only its hash is kept
    assert "Hasn't opened the link yet" in _html(owner, "/admin/people")
    _c, r = _join(app_module, link)
    assert r.status_code == 302
    assert app_module.app.test_client().get(link).status_code == 404
    other = _link(owner, "Sara")
    tok = get_csrf(_html(owner, "/admin/people"))
    n = re.search(r'name="id" value="(\d+)">\s*<button[^>]*value="uninvite"', _html(owner, "/admin/people")).group(1)
    owner.post("/admin/people", data=dict(csrf_token=tok, do="uninvite", id=n))
    assert app_module.app.test_client().get(other).status_code == 404
    old = _link(owner, "Late")
    _run("UPDATE admin_invites SET created_at=datetime('now', '-8 days')")
    assert app_module.app.test_client().get(old).status_code == 404


def test_a_bad_name_or_password_keeps_the_link(client, app_module):
    owner = app_module.app.test_client()
    admin_login(owner)
    link = _link(owner)
    c = app_module.app.test_client()
    tok = get_csrf(_html(c, link))
    for name, pw in (("root", PW), ("ROOT", PW), ("two words", PW), ("dovid", "short")):
        assert c.post(link, data=dict(csrf_token=tok, username=name, password=pw)).status_code == 200, name
    assert c.post(link, data=dict(csrf_token=tok, username="dovid", password=PW)).status_code == 302


def test_a_helper_opens_only_what_is_named(client, app_module):
    """Every admin page, also one added later: the owner's unless HELPER_PAGES names it."""
    m = app_module
    _catalog()
    _post(client, "test-kettle")
    _owner, helper = _pair(m)
    tok = get_csrf(_html(helper, "/admin/password"))
    open_ = {"admin_login", "admin_logout", "admin_join"}
    shut = 0
    for rule in m.app.url_map.iter_rules():
        if not rule.endpoint.startswith("admin_") or rule.endpoint in open_ | m.HELPER_PAGES:
            continue
        url = re.sub(r"<(?:int:)?[^>]+>", "1", rule.rule)
        for r in ([helper.get(url)] if "GET" in rule.methods else []) + (
                [helper.post(url, data=dict(csrf_token=tok))] if "POST" in rule.methods else []):
            assert r.status_code == 302 and r.headers["Location"].endswith("/admin"), (url, r.status_code)
            shut += 1
    assert shut > 15
    assert m.HELPER_PAGES <= set(m.app.view_functions)
    for url in ("/admin", "/admin/messages", "/admin/requests", "/admin/concierge", "/admin/concierge/1", "/admin/password"):
        page = _html(helper, url)
        assert helper.get(url).status_code == 200, url
        for theirs in ("/admin/backup", "/admin/affiliates", "/admin/insights", "/admin/people", "/admin/catalog", "concierge.csv"):
            assert theirs not in page, (url, theirs)


def test_every_admin_page_needs_a_login(client, app_module):
    for rule in app_module.app.url_map.iter_rules():
        if rule.endpoint.startswith("admin_") and rule.endpoint not in ("admin_login", "admin_join", "admin_logout") and "GET" in rule.methods:
            url = re.sub(r"<(?:int:)?[^>]+>", "1", rule.rule)
            r = client.get(url)
            assert r.status_code == 302 and "/admin/login" in r.headers["Location"], url


def test_removing_someone_ends_their_session_and_frees_their_orders(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    owner, helper = _pair(app_module)
    tok = get_csrf(_html(helper, "/admin/concierge/1"))
    helper.post("/admin/concierge/1/take", data=dict(csrf_token=tok))
    assert _run("SELECT taken_by FROM concierge_requests")[0]["taken_by"] == "dovid"
    page = _html(owner, "/admin/people")
    n = re.search(r'name="id" value="(\d+)">\s*<button[^>]*value="remove"', page).group(1)
    root = _run("SELECT id FROM admins WHERE username='root'")[0]["id"]
    owner.post("/admin/people", data=dict(csrf_token=get_csrf(page), do="remove", id=root))   # the owner can't be removed here
    owner.post("/admin/people", data=dict(csrf_token=get_csrf(page), do="remove", id=n))
    assert [r["username"] for r in _run("SELECT username FROM admins")] == ["root"]
    assert _run("SELECT taken_by FROM concierge_requests")[0]["taken_by"] == ""
    assert "/admin/login" in helper.get("/admin").headers["Location"]
    # someone new with the same name doesn't revive the old browser's login
    _join(app_module, _link(owner))
    assert "/admin/login" in helper.get("/admin").headers["Location"]


def test_who_has_an_order_and_who_did_what(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    owner = app_module.app.test_client()
    admin_login(owner)
    assert "/take" not in _html(owner, "/admin/concierge/1")      # alone, there's nothing to say
    helper, _r = _join(app_module, _link(owner))
    page = _html(helper, "/admin/concierge/1")
    assert "I&#39;ll handle this one" in page
    helper.post("/admin/concierge/1/take", data=dict(csrf_token=get_csrf(page)))
    assert "dovid</strong> is handling this one" in _html(owner, "/admin/concierge/1") and "with dovid" in _html(owner, "/admin")
    assert "Mine (1)" in _html(helper, "/admin/concierge?mine=1") and "Mine (0)" in _html(owner, "/admin/concierge?mine=1")
    helper.post("/admin/concierge/1/status", data=dict(csrf_token=get_csrf(page), status="paid"))
    assert {r["who"] for r in _run("SELECT who FROM concierge_log WHERE kind LIKE 'status:%'")} == {"dovid"}
    assert '<span class="hint">dovid</span>' in _html(owner, "/admin/concierge/1")
    helper.post("/admin/concierge/1/take", data=dict(csrf_token=get_csrf(page), drop="1"))
    assert _run("SELECT taken_by FROM concierge_requests")[0]["taken_by"] == ""


def test_messages_are_answered_and_marked(client, app_module):
    tok = get_csrf(_html(client, "/contact"))
    client.post("/contact", data=dict(csrf_token=tok, name="Sara", email="sara@example.com", topic="Other", body="Is it free?"))
    _owner, helper = _pair(app_module)
    home = _html(helper, "/admin")
    assert "Is it free?" in home and "mailto:sara@example.com" in home and "What needs you" in home
    n = _run("SELECT id FROM messages")[0]["id"]
    helper.post(f"/admin/message/{n}/resolve", data=dict(csrf_token=get_csrf(home)))
    page = _html(helper, "/admin/messages")
    assert "Done by dovid" in page and "No open messages" in page and "Nothing needs you right now" in _html(helper, "/admin")
    helper.post(f"/admin/message/{n}/resolve", data=dict(csrf_token=get_csrf(home), undo="1"))
    assert "No open messages" not in _html(helper, "/admin/messages")
