# -*- coding: utf-8 -*-
"""ob_feed - read a store's product feed (Google Merchant / Zap XML or CSV) the owner downloaded,
keep matching catalog items current (price + stock) and list the store's other products.

Local files only: this module never opens a socket. It NEVER adds catalog items; `candidates()`
only produces rows for the owner to review by hand. Statuses and rules are ob_pricecheck's
(same / changed / out of stock / back in stock / no price / mismatch), plus "not in feed".
Runs are logged to price_checks (so /admin/prices shows them and the normal apply rules hold).
"""
import csv
import io
import os
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime
from urllib.parse import parse_qsl, unquote, urlsplit

import ob_db
import ob_pricecheck as pc

MAX_BYTES = 200 * 1024 * 1024
G_NS = "http://base.google.com/ns/1.0"
NOT_IN_FEED = "not in feed"
FIELDS = ("id", "title", "link", "image", "price", "sale_price", "currency", "stock", "brand", "gtin")


class FeedError(ValueError):
    pass


# ------------------------------------------------------------------ values
def parse_price(text):
    """'349.90 ILS' / '₪349.90' / '1,299.90' / '349,90' / '349.9' -> (whole shekels or None, currency).
    Non-ILS currency or an unreadable/non-positive amount -> (None, currency)."""
    s = (text or "").strip()
    if not s:
        return None, "ILS"
    cur = "ILS"
    m = re.search(r"[A-Za-z]{3}", s)
    if m:
        cur = m.group(0).upper()
    elif re.search(r"\$", s):
        cur = "USD"
    elif "€" in s:
        cur = "EUR"
    elif "£" in s:
        cur = "GBP"
    m = re.search(r"\d[\d,.\s]*", s)
    if not m:
        return None, cur
    num = m.group(0).strip().replace(" ", "")
    if "," in num and "." in num:
        num = num.replace(",", "")
    elif "," in num:
        num = num.replace(",", ".") if re.search(r",\d{1,2}$", num) else num.replace(",", "")
    try:
        val = int(round(float(num)))
    except ValueError:
        return None, cur
    if cur in ("NIS",):
        cur = "ILS"
    if cur != "ILS" or val <= 0:
        return None, cur
    return val, cur


def parse_stock(text):
    t = re.sub(r"[\s_\-]+", " ", (text or "").strip().lower())
    if t == "in stock":
        return "in_stock"
    if t == "out of stock":
        return "out_of_stock"
    return None            # preorder / backorder / blank / unknown


def _product(raw):
    price, cur = parse_price(raw.get("price"))
    sale, scur = parse_price(raw.get("sale_price"))
    if sale is not None and price is not None and sale >= price:
        sale = None
    return {"id": (raw.get("id") or "").strip(), "title": (raw.get("title") or "").strip(),
            "link": (raw.get("link") or "").strip(), "image": (raw.get("image") or "").strip(),
            "price": price, "sale_price": sale, "currency": cur,
            "stock": parse_stock(raw.get("availability") or raw.get("stock")),
            "brand": (raw.get("brand") or "").strip(), "gtin": (raw.get("gtin") or "").strip()}


# ------------------------------------------------------------------ parsing
def _read_bytes(path):
    if os.path.getsize(path) > MAX_BYTES:
        raise FeedError("feed file is larger than 200 MB")
    with open(path, "rb") as fh:
        data = fh.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise FeedError("feed file is larger than 200 MB")
    return data


def _guard(data):
    probe = data.replace(b"\x00", b"").upper()
    if b"<!DOCTYPE" in probe or b"<!ENTITY" in probe:
        raise FeedError("feed contains a DOCTYPE/ENTITY declaration; refused")


def _local(tag):
    if not isinstance(tag, str):
        return "", False
    if tag.startswith("{"):
        ns, _, name = tag[1:].partition("}")
        return name, ns == G_NS
    return tag, False


def _parse_xml(data):
    _guard(data)
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise FeedError("feed is not valid XML: %s" % e)
    out = []
    for el in root.iter():
        name, _ = _local(el.tag)
        if name not in ("item", "entry"):
            continue
        raw, google = {}, set()
        for ch in el:
            k, is_g = _local(ch.tag)
            if k == "image_link":
                k = "image"
            val = (ch.text or "").strip() or (ch.get("href") or "").strip()
            if not val or (k in raw and not (is_g and k not in google)):
                continue              # first value wins; a g: value overrides a non-g one
            raw[k] = val
            if is_g:
                google.add(k)
        if raw:
            out.append(_product(raw))
    return out


def _decode(data):
    for enc in ("utf-8-sig", "cp1255"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


_ALIAS = {"image_link": "image", "image link": "image", "availability": "availability"}


def _parse_csv(data):
    text = _decode(data)
    head = text.split("\n", 1)[0]
    delim = "\t" if head.count("\t") > head.count(",") else ","
    rd = csv.reader(io.StringIO(text, newline=""), delimiter=delim)
    try:
        header = next(rd)
    except StopIteration:
        return []
    keys = []
    for h in header:
        h = h.strip().lower()
        if h.startswith("g:"):
            h = h[2:]
        keys.append(_ALIAS.get(h, h))
    out = []
    for rec in rd:
        if not any(c.strip() for c in rec):
            continue
        raw = {}
        for k, v in zip(keys, rec):
            if k and v.strip() and k not in raw:
                raw[k] = v
        out.append(_product(raw))
    return out


def parse_feed(path):
    """Read a feed file (Google Merchant RSS/Atom XML, or CSV/TSV) -> list of product dicts."""
    data = _read_bytes(path)
    probe = data[:4096].lstrip(b"\xef\xbb\xbf \t\r\n")
    if probe.startswith(b"<") or probe.startswith(b"\xff\xfe") or probe.startswith(b"\xfe\xff"):
        return _parse_xml(data)
    return _parse_csv(data)


# ------------------------------------------------------------------ urls
def norm_url(url):
    """host (no www, lowercase) + path (no trailing slash, lowercase); query and fragment dropped."""
    try:
        p = urlsplit((url or "").strip())
    except ValueError:
        return ""
    host = pc.norm_host(p.hostname or "")
    if not host:
        return ""
    return host + unquote(p.path or "").rstrip("/").lower()


def _ids(url):
    """Numeric product ids (4+ digits) in the path or query values of a URL."""
    try:
        p = urlsplit(url or "")
    except ValueError:
        return set()
    found = set(re.findall(r"(?<!\d)\d{4,}(?!\d)", unquote(p.path or "")))
    for _, v in parse_qsl(p.query or ""):
        if re.fullmatch(r"\d{4,}", v.strip()):
            found.add(v.strip())
    return found


def _index(products, store_host):
    host = pc.norm_host(store_host)
    by_key, by_id = {}, {}
    for pr in products:
        if pc.norm_host(pc.url_host(pr["link"])) != host:
            continue
        by_key.setdefault(norm_url(pr["link"]), []).append(pr)
        for i in _ids(pr["link"]):
            by_id.setdefault(i, []).append(pr)
    return by_key, by_id


def _find(url, by_key, by_id):
    cands = by_key.get(norm_url(url)) or []
    if len(cands) == 1:
        return cands[0]
    ids = _ids(url)
    pool = cands or None
    hits = []
    for i in sorted(ids):
        for pr in by_id.get(i, []):
            if (pool is None or any(pr is c for c in pool)) and not any(pr is h for h in hits):
                hits.append(pr)
    return hits[0] if len(hits) == 1 else None


# ------------------------------------------------------------------ matching
def _as_lookup(pr):
    return {"ok": True, "name": pr["title"], "price": pr["price"], "currency": pr["currency"],
            "image": pr["image"], "brand": pr["brand"], "stock": pr["stock"]}


def match(db, products, store_host, log=True):
    """One row per active catalog item whose link is on `store_host` (row layout of
    ob_pricecheck._row, plus 'product' and 'sale'). Items the feed lacks get "not in feed".
    With log=True the matched rows are written to price_checks (like check-prices) so they
    can be applied, and show on /admin/prices; "not in feed" rows are not logged."""
    host = pc.norm_host(store_host)
    by_key, by_id = _index(products, host)
    rows = []
    for it in db.execute("SELECT * FROM catalog_items WHERE active=1 AND url!='' ORDER BY id").fetchall():
        if pc.norm_host(pc.url_host(it["url"])) != host:
            continue
        prod = _find(it["url"], by_key, by_id)
        if prod is None:
            r = pc._row(it, host, NOT_IN_FEED, None, "no product with this link in the feed")
            r["product"], r["sale"] = None, None
            rows.append(r)
            continue
        status, new, detail = pc.classify(it, _as_lookup(prod))
        if prod["currency"] != "ILS" and status == "no price":
            detail = "currency %s, not compared" % prod["currency"]
        stock = prod["stock"] if status not in ("failed", "mismatch") else None
        r = pc._row(it, host, status, new, detail, stock)
        r["product"], r["sale"] = prod, prod["sale_price"]
        rows.append(r)
    if log:
        run_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with ob_db.write_txn(db):
            for r in rows:
                if r["status"] == NOT_IN_FEED:
                    continue
                cur = db.execute(
                    "INSERT INTO price_checks (run_at, item_id, host, old_minor, new_minor, status, applied, detail, stock)"
                    " VALUES (?,?,?,?,?,?,0,?,?)",
                    (run_at, r["item"]["id"], host, (r["old"] or 0) * 100,
                     None if r["new"] is None else r["new"] * 100, r["status"],
                     ("product feed; " + r["detail"]).strip("; "), r["stock"]))
                r["check_id"] = cur.lastrowid
    return rows


def apply(db, rows, store, today=None):
    """Apply the applicable rows exactly like check-prices --apply (ob_pricecheck.apply_check), but
    with price_source 'product feed from <store>, <date>' (sale price named when the feed has one).
    Returns (counts, [(seed_key, fields)])."""
    today = today or date.today()
    iso = today.isoformat()
    counts = {"applied": 0, "already": 0, "not-applicable": 0, "stale": 0}
    seed = []
    store = pc.norm_host(store) or store
    for r in rows:
        if not r.get("check_id") or r["status"] not in pc.APPLICABLE:
            continue
        outcome, fields = pc.apply_check(db, r["check_id"], today)
        counts[outcome] += 1
        if outcome != "applied":
            continue
        if r["status"] != "same":
            src = "product feed from %s, %s" % (store, iso)
            if r["status"] == "out of stock":
                src += ": out of stock"
            elif r["status"] == "back in stock":
                src += ": back in stock"
            if r.get("sale"):
                src += " (sale price ₪%s shown; regular price used)" % r["sale"]
            fields["price_source"] = src
            with ob_db.write_txn(db):
                db.execute("UPDATE catalog_items SET price_source=? WHERE id=?", (src, r["item"]["id"]))
        if fields.get("seed_key"):
            seed.append((fields["seed_key"], {k: v for k, v in fields.items() if k != "seed_key"}))
    return counts, seed


# ------------------------------------------------------------------ candidates
_SKIP_RE = re.compile(
    r"\btvs?\b|television|טלוויזי|טלויזי|\btablets?\b|טאבלט|game\s*console|\bconsoles?\b|playstation|xbox|nintendo"
    r"|קונסול|smart\s*speaker|רמקול\s*חכם|\bradios?\b|רדיו|\bmonitors?\b|\bscreens?\b|מסך|מסכים"
    r"|\bsafe\b|\bsafety\b|\bsecure[ds]?\b|בטיחות",
    re.I)


def skipped_title(title):
    return bool(_SKIP_RE.search(title or ""))


def candidates(products, db):
    """Feed products not yet in the catalog (any host, active or not), minus the skip list."""
    keys, ids = set(), {}
    for it in db.execute("SELECT url FROM catalog_items WHERE url!=''").fetchall():
        keys.add(norm_url(it["url"]))
        h = pc.norm_host(pc.url_host(it["url"]))
        for i in _ids(it["url"]):
            ids.setdefault(h, set()).add(i)
    out = []
    for pr in products:
        if not pr["link"] or skipped_title(pr["title"]):
            continue
        if norm_url(pr["link"]) in keys:
            continue
        h = pc.norm_host(pc.url_host(pr["link"]))
        if _ids(pr["link"]) & ids.get(h, set()):
            continue
        out.append(pr)
    return out


def write_candidates_csv(path, products):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["title", "brand", "price", "sale_price", "stock", "link", "image"])
        for p in products:
            w.writerow([p["title"], p["brand"], "" if p["price"] is None else p["price"],
                        "" if p["sale_price"] is None else p["sale_price"], p["stock"] or "",
                        p["link"], p["image"]])
