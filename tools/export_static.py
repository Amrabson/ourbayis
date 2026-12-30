# -*- coding: utf-8 -*-
"""Export a static preview of the site into docs/ (for GitHub Pages): the public pages, and a made-up couple's registry
that a visitor can look around as the couple or as a guest (tools/demo_tour.py).

    python tools/export_static.py            # writes ./docs
    python tools/export_static.py --out /tmp/site

What it does:
- boots the app against a throwaway temp database and fills it with the example couple (no real people, no
  real payment links);
- renders every page in English and Hebrew through the Flask test client, in several processes at once;
- rewrites internal links to relative paths so the export works from a sub-path
  (GitHub project pages live at /<repo>/);
- drops server-only bits (canonical/hreflang/og:image absolute URLs, the currency toggle) and adds a bar and
  tools/demo.js: a form opens an example of the page that follows it, or says that nothing is saved.

Nothing here touches the real ourbayis.db.
"""
import argparse
import functools
import html as html_mod
import json
import multiprocessing
import os
import re
import shutil
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import quote

BASE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(BASE), str(BASE / "tools")]

# --- env must be set before importing app (it opens the DB at import time) ---
_from = os.environ.get("OB_EXPORT_FROM", "")   # set in a worker: the finished database, whose folder is deleted at the end
TMP = Path(tempfile.mkdtemp(prefix="ourbayis-static-", dir=Path(_from).parent if _from else None))
os.environ["OB_DB_PATH"] = str(TMP / "demo.db")
if _from:
    shutil.copyfile(_from, TMP / "demo.db")
os.environ["OB_ENV_FILE"] = str(TMP / "no-such.env")   # never this computer's own settings
os.environ["OB_SECRET_KEY"] = "static-export-only"
os.environ["OB_RATES_DATE"] = os.environ.get("OB_RATES_DATE", "2026-09-01")
os.environ.pop("OB_SMTP_HOST", None)
os.environ["OB_CONCIERGE"] = "1"

import app as A  # noqa: E402
import demo_tour  # noqa: E402
import ob_sets  # noqa: E402

os.environ["OB_BASE_URL"] = A.BASE_URL = demo_tour.SITE
A.app.config["TESTING"] = True
A.app.add_url_rule("/demo", "demo_index", lambda: A.app.jinja_env.from_string(
    (BASE / "tools" / "demo_index.html").read_text(encoding="utf-8")).render(
        **{k: v for f in A.app.template_context_processors[None] for k, v in f().items()}))

PAGES = {  # url -> output dir (relative)
    "/": "",
    "/catalog": "catalog",
    "/how-it-works": "how-it-works",
    "/about": "about",
    "/find": "find",
    "/privacy": "privacy",
    "/terms": "terms",
    "/accessibility": "accessibility",
    "/contact": "contact",
    "/advertise": "advertise",
    "/guides": "guides",
    "/gift-ideas": "gift-ideas",
    "/gift-ideas/under-200": "gift-ideas/under-200",
    "/gift-ideas/200-500": "gift-ideas/200-500",
    "/gift-ideas/500-1500": "gift-ideas/500-1500",
    "/gift-ideas/1500-plus": "gift-ideas/1500-plus",
    "/checklist": "checklist",
    "/send": "send",
    "/send/several": "send/several",
    "/together": "together",
    "/remember": "remember",
    "/card": "card",
    "/build-my-list": "build-my-list",
    "/concierge/link": "order/link",
    "/concierge/find": "order/find",
}
# /catalog/<slug> item pages -> item/<slug>/ and /gifts/<slug> category pages -> gifts/<slug>/ are
# added to the page list in main() (from the demo DB and A.GIFT_CATS) and mapped in page_path().
AUTH_STUBS = ("signup", "login", "forgot", "dashboard", "account", "registry/new", "checklist/", "build-my-list/")


def rel_prefix(out_dir):
    depth = len([p for p in out_dir.split("/") if p])
    return "../" * depth


BAR = {"en": ("Preview: nothing here is saved or sent.", "Couple's side", "Guest's side", "All examples"),
       "he": ("תצוגה מקדימה: שום דבר לא נשמר ולא נשלח.", "הצד של הזוג", "הצד של האורחים", "כל הדוגמאות")}
LOST = set()   # links of the example pages that lead nowhere (printed at the end)
ICS = {}   # lang -> {address of a guest's calendar file the tour links to: its file in demo/}


def rewrite(html, out_dir, lang, go_map, side="", folders=None, nexts=None, answers=None):
    """Turn absolute internal links into relative ones for this page's depth. `folders`, `nexts`, `answers`: see
    demo_tour.tour; `side` is whose page it is, "couple" or "guest" ("" for the ordinary public pages)."""
    folders, nexts, answers = folders or {}, nexts or {}, answers or {}
    pre = rel_prefix(out_dir)
    lang_root = "" if lang == "en" else "he/"
    pre_root = pre  # to the docs root
    pre_lang = pre + lang_root

    def page_path(path, query):
        full = path + ("?" + query if query else "")
        hit = folders.get(full) or folders.get(path)
        if hit:
            return hit + "/"
        if path == "/":
            return ""
        if re.fullmatch(r"/[gb]/[^/]+/card", path):   # the card maker, without the names filled in
            return "card/"
        if path == "/dashboard":
            return "demo/dashboard/"
        if path == "/together/new":   # friends giving one gift: one example for every gift
            return "demo/together/"
        if path.startswith("/send/several/"):   # one gift to several homes, from a gift that isn't on its own page of gifts
            return "demo/homes/"
        if path.startswith("/r/") or path == "/sample":
            return "demo/registry/"
        if path.startswith("/concierge/") and path.count("/") == 2:
            return "order/" + path.rsplit("/", 1)[1] + "/"
        if path.startswith("/catalog/") and path.count("/") == 2:
            return "item/" + path.rsplit("/", 1)[1] + "/"
        if path.startswith("/gifts/") and path.count("/") == 2:
            return "gifts/" + path.rsplit("/", 1)[1] + "/"
        if re.fullmatch(r"/gifts/[a-z-]+/[a-z-]+", path) or re.fullmatch(r"/sets(/[a-z-]+(/order)?)?", path):
            return path[1:] + "/"
        if path == "/send":
            return "send/"
        if path.startswith("/send/for/") and path.count("/") == 3:
            return "send/for/" + path.rsplit("/", 1)[1] + "/"
        if path.startswith("/send/") and path.count("/") == 2:
            return "send/" + path.rsplit("/", 1)[1] + "/"
        if path == "/compare" or (path.startswith("/compare/") and path.count("/") == 2):
            return "compare/" + (path.rsplit("/", 1)[1] + "/" if path != "/compare" else "")
        if path == "/picks":    # kept in the visitor's session
            return "demo-only/"
        if path == "/search":   # needs the server: the preview's magnifier opens the catalog
            return "catalog/"
        if path == "/catalog":
            m = re.search(r"cat=([a-z]+)", query or "")
            pg, band = re.search(r"page=(\d+)", query or ""), re.search(r"price=(\w+)", query or "")
            out = f"catalog/{m.group(1)}/" if m else "catalog/"
            if m and band and (m.group(1), band.group(1)) in in_band():
                out += band.group(1) + "/"
            if pg and int(pg.group(1)) > 1:
                out += f"page-{pg.group(1)}/"
            return out
        if path.startswith("/guides/"):
            return "guides/" + path.rsplit("/", 1)[1] + "/"
        if re.fullmatch(r"/collections/[a-z-]+/pick", path):   # needs an account
            return "demo-only/"
        if path.startswith("/collections/") and path.count("/") == 2:
            return "collections/" + path.rsplit("/", 1)[1] + "/"
        stripped = path.strip("/")
        if stripped in PAGES.values():
            return stripped + "/"
        if side and not stripped.startswith(("signup", "login")):
            return None
        if stripped.startswith(AUTH_STUBS):
            return "demo-only/"
        return None

    def sub(m):
        attr, url = m.group(1), re.sub(r"[?&]lang=(en|he)\b", "", html_mod.unescape(m.group(2)))
        if url.startswith("/static/"):
            return f'{attr}="{pre_root}{url[1:]}"'
        if url == "/favicon.ico":
            return f'{attr}="{pre_root}static/favicon.ico"'
        if url.startswith("/go/"):
            url = go_map.get(url.split("?")[0], "")
            return f'{attr}="{html_mod.escape(url)}"' if url else f'{attr}="#" data-demo-off'
        if url.startswith("/lang/"):
            code = url.rsplit("/", 1)[1]
            here = out_dir.split("/", 1)[1] if out_dir.startswith("he/") else out_dir
            here = (here + "/") if here else ""
            return f'{attr}="{pre_root}{"he/" if code == "he" else ""}{here}"'
        if url.startswith("/currency/"):
            return f'{attr}="#"'
        if url.split("?")[0] == "/dashboard/qr.svg":
            return f'{attr}="{pre_root}demo/qr.svg"'
        if re.fullmatch(r"/r/[^/]+/simcha\.ics", url.split("?")[0]):   # the simcha in a calendar: the example couple's file
            return f'{attr}="{pre_lang}demo/simcha.ics"'
        if re.fullmatch(r"/g/[^/]+/calendar\.ics", url.split("?")[0]):   # a guest's gift in a calendar: the one the tour shows
            name = ICS.setdefault(lang, {}).setdefault(url.split("?")[0], f"gift-{len(ICS.get(lang, {})) + 1}.ics")
            return f'{attr}="{pre_lang}demo/{name}"'
        if url.startswith("/#"):
            return f'{attr}="{pre_lang}{url[1:]}"'
        path, _, query = url.partition("?")
        if url in folders:   # one state of a page that has several ("/dashboard#start")
            return f'{attr}="{pre_lang}{folders[url]}/"'
        path, query = path.split("#")[0], query.split("#")[0]
        frag = ("#" + url.split("#", 1)[1]) if "#" in url else ""
        target = page_path(path, query)
        if target is None:
            LOST.add(re.sub(r"\d+|[A-Za-z0-9_.-]{25,}", "N", path))
            return f'{attr}="#" data-demo-off'
        if attr == "data-my-gift":   # kept in the browser and read from other pages
            return f'{attr}="{demo_tour.SITE[len("https://amrabson.github.io"):]}/{lang_root}{target}"'
        return f'{attr}="{pre_lang}{target}{frag}"'

    def form(m):
        """A form leads to an example of its next page (data-demo-next), a recorded answer, or nowhere."""
        tag = m.group(0)
        url = re.search(r'action="([^"]*)"', tag)
        path = html_mod.unescape(url.group(1)).split("?")[0].split("#")[0] if url else ""
        tag = re.sub(r' ?action="[^"]*"', "", tag)
        if path in answers:
            return tag[:-1] + f' action="{pre_lang}{answers[path]}">'
        to = nexts.get(path) or (nexts.get("/concierge/") if path.startswith("/concierge/") else None)
        if not to:
            return tag[:-1] + ' action="#">'
        ways = {k: f"{pre_lang}{v}/" for k, v in (to.items() if isinstance(to, dict) else [("", to)])}
        return tag[:-1] + f' action="#" data-demo-next="{html_mod.escape(json.dumps(ways))}">'

    html = re.sub(r"<form\b[^>]*>", form, html)
    html = re.sub(r' formaction="/together/new"',
                  ' data-demo-next="%s"' % html_mod.escape(json.dumps({"": f"{pre_lang}demo/together/"})), html)
    html = html.replace('data-add-box="/registry/add"', f'data-add-box="{pre_lang}demo/gifts.json"')   # demo.js looks in it
    html = re.sub(r'(?<![\w-])(href|src|data-art|data-qr|data-conc-base|data-my-gift)="(/[^"]*)"', sub, html)
    # the couple's address in messages, copy buttons and share links; and never a payment link
    reg_url = f"{demo_tour.SITE}/r/{demo_tour.SLUG}"
    for made in (lambda u: u, lambda u: quote(u, safe=""), lambda u: quote(u)):
        for query, root in (("?lang=he", "/he"), ("?lang=en", ""), ("", "" if lang == "en" else "/he")):
            html = html.replace(made(reg_url + query), made(f"{demo_tour.SITE}{root}/demo/registry/"))
    html = re.sub(re.escape(demo_tour.SITE) + r"(/(?:[gqob]|together)/[^\s\"'<&?]+)",
                  lambda m: demo_tour.SITE + "/" + lang_root + (page_path(m.group(1), "") or "demo/"), html)
    html = re.sub(re.escape(quote(demo_tour.SITE)) + r"/together/[\w.-]+(?:%3Flang%3Dhe)?",
                  quote(f"{demo_tour.SITE}/{lang_root}demo/together/friends/"), html)
    html = re.sub(r'href="' + re.escape(demo_tour.FRIEND_PAY) + '[^"]*"', 'href="#" data-demo-pay="friend"', html)
    html = html.replace(f'href="{demo_tour.ORDER_PAY}"', 'href="#" data-demo-pay="order"')
    html = re.sub(r'href="' + re.escape(demo_tour.PAYPAL) + '[^"]*"', 'href="#" data-demo-pay', html)
    # server-only head tags that carry localhost URLs
    html = re.sub(r'<link rel="(canonical|alternate)"[^>]*>\n?', "", html)
    html = re.sub(r'<meta property="og:image"[^>]*>\n?', "", html)
    html = html.replace(" data-search-open>", ">")
    html = re.sub(r' data-suggest="[^"]*"', "", html)
    html = html.replace("http://localhost", "")
    # a static copy can't submit anything, and a fresh token per run rewrote every page on each export
    html = re.sub(r'<meta name="csrf-token"[^>]*>\n?', "", html)
    html = re.sub(r'\s*<input type="hidden" name="(?:csrf_token|form_key)"[^>]*>', "", html)
    # currency toggle is meaningless without a server
    html = re.sub(r'<a class="lang-toggle cur-toggle"[^>]*>.*?</a>\s*', "", html, flags=re.S)
    html = re.sub(r'<form class="(?:cur-form|nav-cur)".*?</form>\s*', "", html, flags=re.S)
    said, couple, guest, every = BAR[lang]
    here = lambda who: ' aria-current="true"' if side == who else ""   # noqa: E731
    bar = (f'<div class="demo-bar"><p>{said}</p><p><a href="{pre_lang}demo/dashboard/"{here("couple")}>{couple}</a> '
           f'<a href="{pre_lang}demo/registry/"{here("guest")}>{guest}</a> <a href="{pre_lang}demo/"{here("list")}>{every}</a></p></div>')
    html = html.replace("<body>", "<body>" + bar, 1)
    if side and 'name="robots"' not in html:
        html = html.replace("</title>", '</title>\n<meta name="robots" content="noindex">', 1)
    # before app.js: the example basket has to be ready when that starts
    html = re.sub(r'(<script src="[^"]*static/app\.js[^"]*"></script>)', rf'<script src="{pre_root}demo.js"></script>\1', html, count=1)
    return html


@functools.lru_cache(1)
def in_band():
    """{(category, budget): how many gifts}: the catalog's pages for them."""
    import sqlite3
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    out = {(cat, band): n for band, (lo, hi) in A.CATALOG_PRICE_BANDS.items() for cat, n in db.execute(
        "SELECT category, COUNT(*) FROM catalog_items WHERE active=1 AND price_nis >= ? AND price_nis < ? GROUP BY category",
        (lo, hi or 10 ** 9))}
    db.close()
    return out


def go_links():
    import sqlite3
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    out = {f"/go/c/{i}": url for i, url in db.execute("SELECT id, url FROM catalog_items WHERE url != ''")}
    out.update({f"/go/i/{i}": url for i, url in db.execute("SELECT id, url FROM registry_items WHERE url != ''")})
    db.close()
    return out


def write(out, folder, lang, html):
    target = Path(out) / ("" if lang == "en" else "he") / folder / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(html, encoding="utf-8")


def export_public(out, lang, pages, folders):
    """One worker's share of the public pages. Returns (how many, links that lead nowhere)."""
    c, go_map, written = A.app.test_client(), go_links(), 0
    demo_tour.quiet(A)
    nexts = {"/signup": "demo/new-registry", "/login": "demo/dashboard", "/find": "demo/find", "/remember": "demo/remember/sent", "/concierge/": "demo/order/sent",
             "/checklist/start": "demo/manage", "/build-my-list/start": "demo/manage"}
    for one in ob_sets.BY_SLUG:
        nexts[f"/sets/{one}/order"] = {"choose": f"sets/{one}/order", "send": "demo/order/sent"}
    nexts.update(dict.fromkeys(folders, "demo/homes/total"))
    for url, folder in pages:
        r = c.get(f"{url}{'&' if '?' in url else '?'}lang={lang}")
        if r.status_code != 200:
            print(f"skip {url} ({lang}): {r.status_code}")
            continue
        out_dir = folder if lang == "en" else ("he/" + folder if folder else "he")
        write(out, folder, lang, rewrite(r.get_data(as_text=True), out_dir, lang, go_map, folders=folders, nexts=nexts))
        written += 1
    return written, LOST


def export_tour(out, lang, state):
    """The example couple's pages in one language."""
    demo_tour.quiet(A)
    go_map = go_links()
    pages, folders, nexts, answers = demo_tour.tour(A, state, lang)
    files = {}
    for n, (action, text) in enumerate(answers.items()):
        files[action] = f"demo/answer-{n}.json"
        target = Path(out) / ("" if lang == "en" else "he") / files[action]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    for p in pages:
        out_dir = p["folder"] if lang == "en" else "he/" + p["folder"]
        write(out, p["folder"], lang, rewrite(p["html"], out_dir, lang, go_map, p["side"], {**folders, **p["folders"]},
                                              {**nexts, **p["nexts"]}, files))
    # the catalog, for the "add a gift" box: name, price, store and picture
    import sqlite3
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    gifts = [[he if lang == "he" and he else name, name if lang == "he" else he or "", price or 0, store or "", A.img_thumb(image or "")]
             for name, he, price, store, image in db.execute(
                 "SELECT name, name_he, price_nis, store, image FROM catalog_items WHERE active=1"
                 " AND COALESCE(availability, '') != 'unavailable' ORDER BY category, sort, id")]
    db.close()
    (Path(out) / ("" if lang == "en" else "he") / "demo" / "gifts.json").write_text(
        json.dumps(gifts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    anyone = A.app.test_client()
    simcha = None
    for url, name in [(f"/r/{demo_tour.SLUG}/simcha.ics", "simcha.ics")] + list(ICS.get(lang, {}).items()):
        r = anyone.get(url + ("?lang=he" if lang == "he" else ""))
        body = r.get_data() if r.status_code == 200 else simcha   # a gift the tour moved on since its page was drawn: the simcha alone
        simcha = simcha or body
        if body:
            (Path(out) / ("" if lang == "en" else "he") / "demo" / name).write_bytes(body)
    if lang == "en":
        qr = demo_tour.Person(A, state["uid"]).c.get("/dashboard/qr.svg").get_data()
        (Path(out) / "demo" / "qr.svg").write_bytes(qr)
    return len(pages), LOST


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(BASE / "docs"))
    ap.add_argument("--only-demo", action="store_true", help="only the example couple's pages (quick, for a look or a test)")
    ap.add_argument("--jobs", type=int, default=min(6, max(1, (os.cpu_count() or 2) - 2)))
    args = ap.parse_args()
    out = Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copytree(BASE / "static", out / "static", ignore=shutil.ignore_patterns("_preview_tmp"))
    (out / ".nojekyll").write_text("")
    shutil.copyfile(BASE / "tools" / "demo.js", out / "demo.js")
    (out / "static" / "style.css").open("a", encoding="utf-8", newline="\n").write(
        "\n" + (BASE / "tools" / "demo.css").read_text(encoding="utf-8"))
    state = demo_tour.seed(A)
    import sqlite3
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    item_slugs = [seed_key or f"item-{cid}" for cid, seed_key in db.execute(
        "SELECT id, seed_key FROM catalog_items WHERE active=1 ORDER BY category, sort, id")]
    send_slugs = [seed_key or f"item-{cid}" for cid, seed_key in db.execute(
        "SELECT id, seed_key FROM catalog_items WHERE active=1 AND url != '' ORDER BY category, sort, id")]
    n_active = db.execute("SELECT COUNT(*) FROM catalog_items WHERE active=1").fetchone()[0]
    per_cat = dict(db.execute(
        "SELECT category, COUNT(*) FROM catalog_items WHERE active=1 GROUP BY category"))
    db.close()

    from i18n import CATEGORIES
    pages = dict(PAGES)
    page_size = A.CATALOG_PAGE_SIZE
    for n in range(2, (n_active + page_size - 1) // page_size + 1):
        pages[f"/catalog?page={n}"] = f"catalog/page-{n}"
    for cat in CATEGORIES:
        pages[f"/catalog?cat={cat}"] = f"catalog/{cat}"
        for n in range(2, (per_cat.get(cat, 0) + page_size - 1) // page_size + 1):
            pages[f"/catalog?cat={cat}&page={n}"] = f"catalog/{cat}/page-{n}"
    for (cat, band), n_in in in_band().items():   # "See all 86" on a budget's page
        pages[f"/catalog?cat={cat}&price={band}"] = f"catalog/{cat}/{band}"
        for n in range(2, (n_in + page_size - 1) // page_size + 1):
            pages[f"/catalog?cat={cat}&price={band}&page={n}"] = f"catalog/{cat}/{band}/page-{n}"
    import guides as _guides
    for _g in _guides.GUIDES:
        pages[f"/guides/{_g['slug']}"] = f"guides/{_g['slug']}"
    import ob_collections as _oc
    for _c in _oc.COLLECTIONS:
        pages[f"/collections/{_c['slug']}"] = f"collections/{_c['slug']}"
    for _slug in item_slugs:
        pages[f"/catalog/{_slug}"] = f"item/{_slug}"
    for _slug in A.GIFT_CATS:
        pages[f"/gifts/{_slug}"] = f"gifts/{_slug}"
    for _occ in A.SEND_OCCASIONS:  # /send/for/<occasion>: the landing page per occasion (a query would not export)
        pages[f"/send/for/{_occ}"] = f"send/for/{_occ}"
    for _slug in send_slugs:
        pages[f"/send/{_slug}"] = f"send/{_slug}"
    with A.app.test_request_context("/"):
        for _slug in send_slugs:
            if A.concierge_ok(A._catalog_by_slug(A.get_db(), _slug)):
                pages[f"/concierge/{_slug}"] = f"order/{_slug}"
        _homes = {}   # the forms of "one gift to several homes": the gifts its page shows
        for _g in A.send_items(A.get_db(), "several", *A.HOMES_NIS):
            if A.concierge_ok(_g):
                _homes[f"/send/several/{A.catalog_slug(_g)}"] = f"send/several/{A.catalog_slug(_g)}"
        pages.update(_homes)
        _cmp = A.compare_groups(A.get_db())
        for _slug, _kind in A.gift_types(A.get_db()):
            pages[f"/gifts/{_slug}/{_kind}"] = f"gifts/{_slug}/{_kind}"
        for _set in A.gift_sets(A.get_db()):
            for _url in (f"/sets/{_set['slug']}", f"/sets/{_set['slug']}/order"):
                pages[_url] = _url[1:]
    pages["/sets"] = "sets"
    pages["/compare"] = "compare"
    for _slug in _cmp:
        pages[f"/compare/{_slug}"] = f"compare/{_slug}"
    pages["/signup"] = "demo-only"

    os.environ["OB_EXPORT_FROM"] = os.environ["OB_DB_PATH"]
    with A.app.app_context():
        A.get_db().execute("PRAGMA wal_checkpoint(TRUNCATE)")
    jobs, every = max(1, args.jobs), [] if args.only_demo else list(pages.items())
    written, lost = 0, set()
    # each worker has its own copy of the database; that needs a fresh start (Linux would share this one's)
    with ProcessPoolExecutor(jobs, mp_context=multiprocessing.get_context("spawn")) as pool:
        tasks = [pool.submit(export_tour, str(out), lang, state) for lang in ("en", "he")]
        tasks += [pool.submit(export_public, str(out), lang, every[n::jobs], _homes) for lang in ("en", "he") for n in range(jobs)
                  if every]
        for task in tasks:
            n, nowhere = task.result()
            written, lost = written + n, lost | nowhere
    # earlier previews had the sample registry at /registry/ and /sample/: keep those addresses alive
    moved = dict(registry="../demo/registry/", sample="../demo/registry/")
    moved["setup-cost"], moved["collections"] = "../checklist/", "../gift-ideas/#collections"   # part of those pages since 2026-12-26
    for old_dir, new_rel in ((lang + old, to) for lang in ("", "he/") for old, to in moved.items()):
        target = out / old_dir / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" '
                          f'content="0; url={new_rel}"><a href="{new_rel}">OurBayis</a>',
                          encoding="utf-8")
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"wrote {written} pages to {out}")
    if lost:
        print("not in the preview:", ", ".join(sorted(lost)))


if __name__ == "__main__":
    main()
