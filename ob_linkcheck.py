# -*- coding: utf-8 -*-
"""ob_linkcheck - weekly check that catalog store links and product pictures still work.

Driven by `manage.py check-links`; the web app only READS the link_checks table (/admin/links) and never
fetches anything. Network access is injected (`fetch`, `validate`, `clock`, `sleep`) so tests use a fake.

Politeness: one request at a time, >= MIN_DELAY seconds between requests to the same host, 10 s timeout,
HEAD first and a 1-byte ranged GET when HEAD is refused, at most MAX_REDIRECTS redirects, every hop
re-validated with ob_linkinfo.check_url (http/https only, no private addresses). Hosts in
ob_pricecheck.NO_FETCH_HOSTS are never requested. A 403/429 is "refused" (the store blocks scripts), never retried;
a 429 also stops the host for the rest of the run.
"""
import http.client
import socket
import time
from datetime import datetime
from urllib.parse import urljoin, urlsplit

import ob_db
import ob_linkinfo
import ob_pricecheck

MIN_DELAY = 0.5
TIMEOUT = 10
MAX_REDIRECTS = 3
HOST_STOP_AFTER = 5            # consecutive refused/error results stop a host for the rest of the run
STATUSES = ("ok", "moved", "broken", "refused", "error")
ORDER = ("broken", "moved", "refused", "error", "ok")
IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".svg", ".bmp", ".ico")
HEAD_RETRY_WITH_GET = (403, 405, 501)
REFUSED_CODES = (401, 403, 429, 451, 999)


# ------------------------------------------------------------------ real fetcher
def default_fetch(url, ips, method, headers, timeout):
    """One request, no redirect following, socket pinned to a validated IP. Returns (status, headers)."""
    parts = urlsplit(url)
    https = parts.scheme == "https"
    port = parts.port or (443 if https else 80)
    cls = ob_linkinfo._PinnedHTTPSConnection if https else ob_linkinfo._PinnedHTTPConnection
    conn = cls(parts.hostname, ips[0], port=port, timeout=timeout)
    try:
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        conn.request(method, path, headers=headers)
        resp = conn.getresponse()
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        if method != "HEAD":
            resp.read(2)      # at most a couple of bytes; the connection is closed right after
        return resp.status, hdrs
    finally:
        try:
            conn.close()
        except Exception:
            pass


def default_headers(method):
    h = {"User-Agent": ob_linkinfo.USER_AGENT, "Accept": "*/*", "Accept-Language": "en,he;q=0.8",
         "Accept-Encoding": "identity", "Connection": "close"}
    return h


# ------------------------------------------------------------------ helpers
def _key(url):
    """Host (no www) + path (no trailing slash): what "moved" compares. Scheme, query, fragment are ignored."""
    try:
        p = urlsplit(url or "")
    except ValueError:
        return ("", "")
    host = ob_pricecheck.norm_host(p.hostname or "")
    return (host, (p.path or "/").rstrip("/") or "/")


def is_moved(start, final):
    return _key(start) != _key(final)


def looks_like_image(url, content_type):
    ct = (content_type or "").split(";")[0].strip().lower()
    if ct.startswith("image/"):
        return True
    try:
        path = urlsplit(url).path.lower()
    except ValueError:
        path = ""
    if path.endswith(IMAGE_EXTS) and ct in ("", "application/octet-stream", "binary/octet-stream"):
        return True
    # Only a page or text where a picture should be means it is gone (stores answer a deleted picture with their
    # HTML 404/home page). Anything else - octet-stream, an odd binary type, a missing type, a .jfif - may still
    # display, and --apply would wrongly clear it, so it counts as a picture.
    return not (ct.startswith("text/") or ct in ("application/json", "application/xml", "application/xhtml+xml"))


def _host(url):
    return ob_pricecheck.norm_host(ob_pricecheck.url_host(url))


class Checker:
    """check(url, kind) -> dict(status, http_status, final_url, detail). Keeps per-host timing."""

    def __init__(self, fetch=None, validate=None, clock=time.monotonic, sleep=time.sleep, delay=MIN_DELAY):
        self.fetch = fetch or default_fetch
        self.validate = validate or ob_linkinfo.check_url
        self.clock = clock
        self.sleep = sleep
        self.delay = max(MIN_DELAY, float(delay))
        self.last = {}          # host -> clock() of the last request started
        self.requests = 0

    def _wait(self, host):
        prev = self.last.get(host)
        if prev is not None:
            left = prev + self.delay - self.clock()
            if left > 0:
                self.sleep(left)
        self.last[host] = self.clock()

    def _request(self, url, ips, method):
        self._wait(_host(url))
        h = default_headers(method)
        if method == "GET":
            h["Range"] = "bytes=0-0"
        self.requests += 1
        return self.fetch(url, ips, method, h, TIMEOUT)

    def check(self, url, kind="url"):
        cur, hops = url, 0
        method_used = "HEAD"
        while True:
            try:
                norm, ips = self.validate(cur)
            except ob_linkinfo.LinkError as e:
                if e.code == "blocked_host":
                    return _res("refused", None, cur, "blocked address (%s)" % e)
                if e.code == "fetch_failed":
                    return _res("broken", None, cur, "DNS failure" if "dns" in str(e) else str(e))
                return _res("error", None, cur, "bad URL (%s)" % e)
            try:
                status, hdrs = self._request(norm, ips, "HEAD")
                method_used = "HEAD"
                if status in HEAD_RETRY_WITH_GET:
                    status, hdrs = self._request(norm, ips, "GET")
                    method_used = "GET"
            except (socket.timeout, TimeoutError):
                return _res("error", None, norm, "timeout")
            except (OSError, http.client.HTTPException) as e:
                return _res("error", None, norm, "%s" % (type(e).__name__,))
            if status in (301, 302, 303, 307, 308):
                loc = (hdrs.get("location") or "").strip()
                if not loc:
                    return _res("error", status, norm, "redirect without Location")
                hops += 1
                if hops > MAX_REDIRECTS:
                    return _res("error", status, norm, "too many redirects")
                cur = urljoin(norm, loc)
                if urlsplit(cur).scheme.lower() not in ("http", "https"):
                    return _res("refused", status, cur, "redirect to a non-http address")
                continue
            return self._finish(url, norm, status, hdrs, kind)

    def _finish(self, start, final, status, hdrs, kind):
        if 200 <= status < 300:
            if kind == "image" and not looks_like_image(final, hdrs.get("content-type")):
                return _res("broken", status, final, "not an image (%s)" % (hdrs.get("content-type") or "?"))
            if is_moved(start, final):
                return _res("moved", status, final, "")
            return _res("ok", status, final, "")
        if status in (404, 410):
            return _res("broken", status, final, "")
        if status in REFUSED_CODES:
            return _res("refused", status, final, "the store blocks scripts")
        return _res("error", status, final, "HTTP %s" % status)


def _res(status, http_status, final_url, detail):
    return {"status": status, "http_status": http_status, "final_url": final_url, "detail": detail}


# ------------------------------------------------------------------ selection and run
def _targets(db, host=None):
    """[(item_id, kind, url, last_checked)] for active catalog items, oldest/never checked first."""
    out = []
    rows = db.execute(
        "SELECT c.id, c.url, c.image, u.checked_at AS cu, i.checked_at AS ci FROM catalog_items c"
        " LEFT JOIN link_checks u ON u.item_id=c.id AND u.kind='url'"
        " LEFT JOIN link_checks i ON i.item_id=c.id AND i.kind='image' WHERE c.active=1").fetchall()
    for r in rows:
        for kind, val, last in (("url", r["url"], r["cu"]), ("image", r["image"], r["ci"])):
            val = (val or "").strip()
            if not val:
                continue
            if urlsplit(val).scheme.lower() not in ("http", "https"):
                continue
            if host and _host(val) != ob_pricecheck.norm_host(host):
                continue
            out.append((r["id"], kind, val, last or ""))
    out.sort(key=lambda t: (t[3], t[0], t[1]))
    return out


def run(db, limit=None, host=None, apply=False, checker=None, now=None):
    """Check and store results. Returns {'rows': [...], 'not_checked': {host: n}, 'cleared': [...], 'requests': n}.
    Row: dict(item_id, kind, url, name, status, http_status, final_url, detail)."""
    checker = checker or Checker()
    stamp = (now or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    not_checked, todo = {}, []
    for t in _targets(db, host):
        h = _host(t[2])
        if h in ob_pricecheck.NO_FETCH_HOSTS:
            not_checked[h] = not_checked.get(h, 0) + 1
        else:
            todo.append(t)
    if limit is not None and limit > 0:
        todo = todo[:limit]
    by_host = {}
    for t in todo:
        by_host.setdefault(_host(t[2]), []).append(t)
    names = {r["id"]: r["name"] for r in db.execute("SELECT id, name FROM catalog_items")}
    rows, cleared = [], []
    for h in sorted(by_host):
        streak = 0
        stopped = False
        for item_id, kind, url, _ in by_host[h]:
            if stopped:
                not_checked[h] = not_checked.get(h, 0) + 1
                continue
            r = checker.check(url, kind)
            r.update(item_id=item_id, kind=kind, url=url, name=names.get(item_id, ""))
            rows.append(r)
            streak = streak + 1 if r["status"] in ("refused", "error") else 0
            if r["http_status"] == 429 or streak >= HOST_STOP_AFTER:
                stopped = True
    with ob_db.write_txn(db):
        for r in rows:
            db.execute(
                "INSERT OR REPLACE INTO link_checks (item_id, kind, checked_at, status, http_status, final_url,"
                " url, detail, applied) VALUES (?,?,?,?,?,?,?,?,0)",
                (r["item_id"], r["kind"], stamp, r["status"], r["http_status"], r["final_url"], r["url"],
                 r["detail"]))
        if apply:
            for r in rows:
                if r["kind"] == "image" and r["status"] == "broken":
                    cur = db.execute("UPDATE catalog_items SET image='' WHERE id=? AND image=?",
                                     (r["item_id"], r["url"]))
                    if cur.rowcount:
                        db.execute("UPDATE link_checks SET applied=1, detail=? WHERE item_id=? AND kind='image'",
                                   ((r["detail"] + "; " if r["detail"] else "") + "picture cleared by --apply",
                                    r["item_id"]))
                        r["applied"] = True
                        cleared.append(r)
    return {"rows": rows, "not_checked": not_checked, "cleared": cleared, "requests": checker.requests}


# ------------------------------------------------------------------ reading (admin)
def latest(db, broken_only=False):
    """Latest result per (item, kind) for active items whose link/picture is still the one that was checked
    (or whose picture was cleared by --apply). 'ok' rows are left out. Broken first, then moved, refused, error."""
    rows = db.execute(
        "SELECT lc.*, c.name AS item_name FROM link_checks lc JOIN catalog_items c ON c.id=lc.item_id"
        " WHERE c.active=1 AND lc.status!='ok' AND (lc.applied=1 OR (lc.kind='url' AND c.url=lc.url)"
        " OR (lc.kind='image' AND c.image=lc.url))").fetchall()
    if broken_only:
        rows = [r for r in rows if r["status"] == "broken"]
    return sorted(rows, key=lambda r: (ORDER.index(r["status"]) if r["status"] in ORDER else 9,
                                       (r["item_name"] or "").lower(), r["kind"]))


def counts(db):
    d = {s: 0 for s in STATUSES}
    for r in db.execute("SELECT status, COUNT(*) n FROM link_checks lc JOIN catalog_items c ON c.id=lc.item_id"
                        " WHERE c.active=1 GROUP BY status"):
        d[r["status"]] = r["n"]
    return d


def broken_count(db):
    """Broken links/pictures still needing attention (pictures already cleared by --apply are not counted)."""
    return len(latest_unapplied_broken(db))


def latest_unapplied_broken(db):
    return [r for r in latest(db, broken_only=True) if not r["applied"]]


def last_run(db):
    r = db.execute("SELECT MAX(checked_at) FROM link_checks").fetchone()
    return r[0] if r else None
