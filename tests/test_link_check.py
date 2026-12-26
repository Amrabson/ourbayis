# -*- coding: utf-8 -*-
"""manage.py check-links, ob_linkcheck and /admin/links. NO network: a fake fetcher, fake resolver, fake clock."""
import pytest

from conftest import BASE
from test_p1 import admin_login


class Fake:
    """fetch(url, ips, method, headers, timeout) -> (status, headers). results: url -> status | (status, hdrs)
    | {method: ...}."""
    def __init__(self, results=None):
        self.results = results or {}
        self.calls = []

    def __call__(self, url, ips, method, headers, timeout):
        self.calls.append((url, method))
        r = self.results.get(url, 404)
        if isinstance(r, dict):
            r = r.get(method, r.get("*", 404))
        if isinstance(r, tuple):
            return r
        return r, {}


class Clock:
    def __init__(self):
        self.t = 100.0
        self.slept = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s


PUBLIC = "93.184.216.34"


def resolver_for(m, private=()):
    def resolve(host):
        return ["10.0.0.5"] if host in private else [PUBLIC]
    return lambda url: m.ob_linkinfo.check_url(url, resolver=resolve)


@pytest.fixture
def env(app_module):
    m = app_module
    with m.app.app_context():
        db = m.get_db()
        db.execute("DELETE FROM catalog_items")

        def make(results=None, private=(), delay=0.5):
            fake, clock = Fake(results), Clock()
            ck = m.ob_linkcheck.Checker(fetch=fake, validate=resolver_for(m, private), clock=clock.now,
                                        sleep=clock.sleep, delay=delay)
            return fake, clock, ck
        yield m, db, make


def mk(db, url, image="", name="Pan", active=1):
    cur = db.execute("INSERT INTO catalog_items (name, category, price_nis, store, url, image, active)"
                     " VALUES (?,?,?,?,?,?,?)", (name, "kitchen", 100, "x", url, image, active))
    return cur.lastrowid


def res(db, i, kind):
    return db.execute("SELECT * FROM link_checks WHERE item_id=? AND kind=?", (i, kind)).fetchone()


def test_classification(env):
    m, db, make = env
    fake, clock, ck = make({
        "https://a.example/ok": 200,
        "https://a.example/gone": 404,
        "https://a.example/410": 410,
        "https://a.example/blocked": 403,
        "https://a.example/slow": 503,
        "https://a.example/old": (301, {"location": "https://a.example/new"}),
        "https://a.example/new": 200,
        "https://a.example/https": (301, {"location": "https://a.example/same"}),
        "http://a.example/same": (301, {"location": "https://a.example/same/"}),
        "https://a.example/same/": 200,
    })
    c = ck.check
    assert c("https://a.example/ok")["status"] == "ok"
    assert c("https://a.example/gone")["status"] == "broken"
    assert c("https://a.example/410")["status"] == "broken"
    assert c("https://a.example/blocked")["status"] == "refused"
    assert c("https://a.example/slow")["status"] == "error"
    r = c("https://a.example/old")
    assert r["status"] == "moved" and r["final_url"] == "https://a.example/new"
    assert c("http://a.example/same")["status"] == "ok"        # http -> https, trailing slash: not "moved"


def test_head_refused_falls_back_to_ranged_get(env):
    m, db, make = env
    fake, clock, ck = make({"https://a.example/p": {"HEAD": 405, "GET": 206}})
    assert ck.check("https://a.example/p")["status"] == "ok"
    assert [c[1] for c in fake.calls] == ["HEAD", "GET"]
    fake, clock, ck = make({"https://a.example/p": {"HEAD": 403, "GET": 403}})
    assert ck.check("https://a.example/p")["status"] == "refused"
    assert len(fake.calls) == 2                     # tried once more with GET, never beyond that


def test_429_is_refused_not_retried(env):
    m, db, make = env
    fake, clock, ck = make({"https://a.example/p": 429})
    assert ck.check("https://a.example/p")["status"] == "refused"
    assert len(fake.calls) == 1


def test_image_content_type(env):
    m, db, make = env
    fake, clock, ck = make({
        "https://a.example/a.jpg": (200, {"content-type": "image/jpeg"}),
        "https://a.example/page": (200, {"content-type": "text/html; charset=utf-8"}),
        "https://a.example/b.png": (200, {"content-type": "application/octet-stream"}),
    })
    assert ck.check("https://a.example/a.jpg", "image")["status"] == "ok"
    assert ck.check("https://a.example/page", "image")["status"] == "broken"
    assert ck.check("https://a.example/b.png", "image")["status"] == "ok"
    assert ck.check("https://a.example/page", "url")["status"] == "ok"


def test_dns_failure_is_broken_and_timeout_is_error(env):
    m, db, make = env
    fake, clock, ck = make()

    def dead(url):
        raise m.ob_linkinfo.LinkError("fetch_failed", "dns")
    ck.validate = dead
    assert ck.check("https://nowhere.example/")["status"] == "broken"
    ck.validate = resolver_for(m)

    def boom(*a):
        raise TimeoutError("t")
    ck.fetch = boom
    assert ck.check("https://a.example/")["status"] == "error"


def test_redirect_to_private_ip_refused(env):
    m, db, make = env
    fake, clock, ck = make({"https://a.example/p": (302, {"location": "https://intranet.example/x"})},
                           private=("intranet.example",))
    r = ck.check("https://a.example/p")
    assert r["status"] == "refused"
    assert fake.calls == [("https://a.example/p", "HEAD")]       # the private host was never requested
    fake, clock, ck = make({"https://a.example/p": (302, {"location": "http://127.0.0.1/x"})})
    assert ck.check("https://a.example/p")["status"] == "refused"
    assert len(fake.calls) == 1


def test_redirect_limit(env):
    m, db, make = env
    res_ = {"https://a.example/%d" % i: (302, {"location": "https://a.example/%d" % (i + 1)}) for i in range(10)}
    fake, clock, ck = make(res_)
    r = ck.check("https://a.example/0")
    assert r["status"] == "error" and "redirects" in r["detail"]
    assert len(fake.calls) == 4                                  # start + 3 hops


def test_no_fetch_hosts_never_requested(env):
    m, db, make = env
    mk(db, "https://ksp.co.il/web/item/1", image="https://ksp.co.il/shop/items/512/1.jpg")
    mk(db, "https://www.payngo.co.il/p/1")
    mk(db, "https://www.homecenter.co.il/p/1")
    ok = mk(db, "https://a.example/p")
    fake, clock, ck = make({"https://a.example/p": 200})
    out = m.ob_linkcheck.run(db, checker=ck)
    assert fake.calls == [("https://a.example/p", "HEAD")]
    assert out["not_checked"] == {"ksp.co.il": 2, "payngo.co.il": 1, "homecenter.co.il": 1}
    assert [r["item_id"] for r in out["rows"]] == [ok]
    out = m.ob_linkcheck.run(db, host="ksp.co.il", checker=ck)   # even when asked for explicitly
    assert out["rows"] == [] and len(fake.calls) == 1


def test_per_host_delay_with_fake_clock(env):
    m, db, make = env
    for i in range(3):
        mk(db, "https://a.example/%d" % i)
    mk(db, "https://b.example/0")
    fake, clock, ck = make({"https://a.example/%d" % i: 200 for i in range(3)} | {"https://b.example/0": 200})
    m.ob_linkcheck.run(db, checker=ck)
    assert len(fake.calls) == 4
    # a.example: 3 requests with no time passing between them -> two waits of the full delay; b.example: none
    assert clock.slept == [0.5, 0.5]
    # the delay can't be lowered below the minimum
    assert m.ob_linkcheck.Checker(delay=0.01).delay == 0.5


def test_apply_clears_only_broken_images(env):
    m, db, make = env
    a = mk(db, "https://a.example/gone-page", image="https://img.example/gone.jpg")
    b = mk(db, "https://a.example/ok-page", image="https://img.example/ok.jpg")
    c = mk(db, "https://a.example/blocked-page", image="https://img.example/blocked.jpg")
    fake, clock, ck = make({
        "https://a.example/gone-page": 404,
        "https://a.example/ok-page": 200,
        "https://a.example/blocked-page": 200,
        "https://img.example/gone.jpg": 404,
        "https://img.example/ok.jpg": (200, {"content-type": "image/jpeg"}),
        "https://img.example/blocked.jpg": 403,
    })
    out = m.ob_linkcheck.run(db, apply=True, checker=ck)
    assert len(out["cleared"]) == 1
    row = lambda i: db.execute("SELECT url, image FROM catalog_items WHERE id=?", (i,)).fetchone()
    assert row(a)["image"] == "" and row(a)["url"] == "https://a.example/gone-page"   # url never touched
    assert row(b)["image"] == "https://img.example/ok.jpg"
    assert row(c)["image"] == "https://img.example/blocked.jpg"
    assert res(db, a, "url")["status"] == "broken"
    assert res(db, a, "image")["applied"] == 1
    # without --apply nothing is written to the catalog
    d = mk(db, "https://a.example/x", image="https://img.example/gone.jpg")
    fake.results["https://a.example/x"] = 200
    m.ob_linkcheck.run(db, checker=ck)
    assert row(d)["image"] == "https://img.example/gone.jpg"


def test_latest_row_only_and_limit_rotates(env):
    m, db, make = env
    i = mk(db, "https://a.example/p")
    fake, clock, ck = make({"https://a.example/p": 404})
    m.ob_linkcheck.run(db, checker=ck)
    fake.results["https://a.example/p"] = 200
    m.ob_linkcheck.run(db, checker=ck)
    rows = db.execute("SELECT * FROM link_checks WHERE item_id=?", (i,)).fetchall()
    assert len(rows) == 1 and rows[0]["status"] == "ok"
    # --limit takes never-checked / oldest first
    j = mk(db, "https://a.example/q")
    fake.results["https://a.example/q"] = 200
    out = m.ob_linkcheck.run(db, limit=1, checker=ck)
    assert [r["item_id"] for r in out["rows"]] == [j]


def test_429_stops_host(env):
    m, db, make = env
    for i in range(3):
        mk(db, "https://a.example/%d" % i)
    fake, clock, ck = make({"https://a.example/%d" % i: 429 for i in range(3)})
    out = m.ob_linkcheck.run(db, checker=ck)
    assert len(fake.calls) == 1 and out["not_checked"] == {"a.example": 2}


def test_admin_page_broken_first_and_login(env, app_module):
    m, db, make = env
    ok = mk(db, "https://a.example/ok", name="Okay item")
    moved = mk(db, "https://a.example/old", name="Moved item")
    gone = mk(db, "https://a.example/gone", name="Gone item")
    fake, clock, ck = make({"https://a.example/ok": 200, "https://a.example/gone": 404,
                            "https://a.example/old": (301, {"location": "https://a.example/new"}),
                            "https://a.example/new": 200})
    m.ob_linkcheck.run(db, checker=ck)
    db.commit()
    assert m.ob_linkcheck.broken_count(db) == 1
    client = m.app.test_client()
    assert client.get("/admin/links").status_code in (302, 401, 403)
    admin_login(client)
    html = client.get("/admin/links").get_data(as_text=True)
    assert "Okay item" not in html
    assert html.index("Gone item") < html.index("Moved item")
    only = client.get("/admin/links?broken=1").get_data(as_text=True)
    assert "Gone item" in only and "Moved item" not in only
    home = client.get("/admin").get_data(as_text=True)
    assert "<strong>1</strong> store link is broken" in home and "/admin/links?broken=1" in home


def test_migration_45(app_module):
    m = app_module
    assert len(m.ob_db.MIGRATIONS) >= 45
    assert m.ob_db.MIGRATIONS[44].__name__ == "_m045_link_checks"
    with m.app.app_context():
        cols = {r["name"] for r in m.get_db().execute("PRAGMA table_info(link_checks)")}
    assert {"item_id", "kind", "checked_at", "status", "http_status", "final_url"} <= cols


def test_odd_picture_types_are_not_called_broken():
    import ob_linkcheck as lc
    assert lc.looks_like_image("https://www.heichal.co.il/pics/2534/x.jfif", "application/octet-stream")
    assert lc.looks_like_image("https://cdn.example/p/123", "binary/octet-stream")
    assert lc.looks_like_image("https://cdn.example/p/123", "application/x-unknown")
    assert not lc.looks_like_image("https://cdn.example/p/123.jpg", "text/html; charset=utf-8")
