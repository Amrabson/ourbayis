# -*- coding: utf-8 -*-
"""Markup accessibility checks for the logged-in pages (couple + admin), 2026-09-27:
one h1, no skipped heading levels, unique ids, every visible form field labelled,
no unnamed icon-only buttons/links. Public pages are covered in test_p2."""
import collections
import os
import re
import sqlite3
from html.parser import HTMLParser

from conftest import signup, create_registry, add_item
from test_p1 import admin_login


class _Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = collections.Counter()
        self.labels_for = set()
        self.unlabeled = []
        self.heads = []
        self.unnamed = []
        self.nested_labels = 0
        self._in_label = 0
        self._cur = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids[a["id"]] += 1
        if tag == "label":
            if self._in_label:
                self.nested_labels += 1  # a <label> inside a <label> is invalid HTML
            self._in_label += 1
            if a.get("for"):
                self.labels_for.add(a["for"])
        if (tag in ("input", "select", "textarea")
                and a.get("type") not in ("hidden", "submit", "button")
                and "hp" not in (a.get("class") or "")
                and not self._in_label
                and not (a.get("aria-label") or a.get("aria-labelledby") or a.get("title"))):
            self.unlabeled.append((tag, a.get("name"), a.get("id")))
        if len(tag) == 2 and tag[0] == "h" and tag[1] in "123456":
            self.heads.append(int(tag[1]))
        if tag in ("button", "a"):
            self._cur = [tag, a, ""]

    def handle_endtag(self, tag):
        if tag == "label":
            self._in_label -= 1
        if self._cur and self._cur[0] == tag:
            t, a, text = self._cur
            if not text.strip() and not a.get("aria-label") and not a.get("title"):
                self.unnamed.append((t, a.get("href") or a.get("class")))
            self._cur = None

    def handle_data(self, d):
        if self._cur:
            self._cur[2] += d


def _check(path, resp):
    assert resp.status_code == 200, (path, resp.status_code)
    p = _Audit()
    p.feed(resp.get_data(as_text=True))
    assert p.heads.count(1) == 1, (path, p.heads)
    assert not [(a, b) for a, b in zip(p.heads, p.heads[1:]) if b > a + 1], (path, p.heads)
    assert not [k for k, v in p.ids.items() if v > 1], path
    assert not [f for f in p.unlabeled if f[2] not in p.labels_for], (path, p.unlabeled)
    assert not p.unnamed, (path, p.unnamed)
    assert not p.nested_labels, path


def test_logged_in_pages_markup(client, app_module):
    signup(client)
    _check("/registry/new", client.get("/registry/new"))
    create_registry(client)
    add_item(client)
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    iid = db.execute("SELECT id FROM registry_items ORDER BY id").fetchone()[0]
    for path in ["/dashboard", "/dashboard?lang=he", "/registry/items", "/registry/items?lang=he",
                 "/registry/items/starter", f"/registry/items/{iid}/edit", "/registry/edit",
                 "/account", "/dashboard/print"]:
        _check(path, client.get(path))

    admin = app_module.app.test_client()
    admin_login(admin)
    for path in ["/admin", "/admin/messages", "/admin/people", "/admin/password", "/admin/catalog", "/admin/catalog/new", "/admin/catalog/1/edit",
                 "/admin/catalog/import",
                 "/admin/ads", "/admin/outbox"]:
        _check(path, admin.get(path))


def test_admin_password_form_matches_server_minimum(client, app_module):
    """The form used to say 10+ while the server required 12+."""
    admin_login(client)
    html = client.get("/admin/password").get_data(as_text=True)
    assert 'minlength="12"' in html and "10+" not in html


def test_new_public_pages_markup(client, app_module):
    """Calculator, category landing pages, item pages, the homepage tools strip (2026-11-11..13):
    one h1, no skipped levels, unique ids, labelled fields, no unnamed links, lang/dir set."""
    with app_module.app.app_context():
        rows = app_module.get_db().execute("SELECT * FROM catalog_items WHERE active=1 ORDER BY id").fetchall()
        priced = next(r for r in rows if r["url"] and r["price_nis"])
        bare = next((r for r in rows if not r["url"]), rows[-1])
        slugs = [app_module.catalog_slug(priced), app_module.catalog_slug(bare)]
    paths = ["/", "/checklist", "/checklist?start=minimum", "/checklist?start=everything",
             "/gifts/kitchen", "/gifts/shabbos-table", "/gift-ideas"] + [f"/catalog/{s}" for s in slugs]
    for lang in ("en", "he"):
        for path in paths:
            resp = client.get(path + ("&" if "?" in path else "?") + f"lang={lang}")
            _check(path + f" [{lang}]", resp)
            html = resp.get_data(as_text=True)
            assert f'<html lang="{lang}" dir="{"rtl" if lang == "he" else "ltr"}">' in html, path
            assert "<img" not in html or all(" alt=" in tag for tag in re.findall(r"<img\b[^>]*>", html)), path


class _Named(HTMLParser):
    """The links and buttons with an aria-label, each with the words that are seen on it."""

    def __init__(self):
        super().__init__()
        self.found, self._name, self._words, self._hidden = [], None, [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("a", "button") and "aria-label" in a:
            self._name, self._words, self._hidden = a["aria-label"], [], 0
        elif self._name is not None and tag not in ("img", "br", "use", "path", "input"):
            unseen = a.get("aria-hidden") == "true" or "sr-only" in (a.get("class") or "")
            self._hidden += 1 if self._hidden or unseen else 0

    def handle_endtag(self, tag):
        if self._name is not None and tag in ("a", "button"):
            self.found.append((" ".join(" ".join(self._words).split()), self._name))
            self._name = None
        elif self._hidden and tag not in ("img", "br", "use", "path", "input"):
            self._hidden -= 1

    def handle_data(self, data):
        if self._name is not None and not self._hidden:
            self._words.append(data)


def test_what_is_read_out_holds_what_is_seen(client, app_module):
    """Someone who steers by voice says the words on the button (WCAG 2.5.3). "1 of 3 options" and "Open in store" were
    announced as something else."""
    signup(client)
    create_registry(client)
    with app_module.app.app_context():
        row = app_module.get_db().execute("SELECT * FROM catalog_items WHERE active=1 AND url != '' AND price_nis > 0").fetchone()
        slug = app_module.catalog_slug(row)
    page = client.get("/registry/items").get_data(as_text=True)
    client.post("/registry/items/add", data=dict(csrf_token=re.search(r'name="csrf_token" value="([^"]+)"', page).group(1), catalog_id=row["id"]))
    checked = 0
    for lang in ("en", "he"):
        for path in ("/", "/catalog", "/gifts/kitchen", f"/catalog/{slug}", "/dashboard", "/registry/items", "/registry/left", "/registry/check"):
            p = _Named()
            p.feed(client.get(f"{path}?lang={lang}").get_data(as_text=True))
            for seen, name in p.found:
                words = re.sub(r"^\W+|\W+$", "", seen)          # "+ Add", "See all →"
                if len(words) > 1:
                    checked += 1
                    assert words.casefold() in name.casefold(), (path, lang, seen, name)
    assert checked > 40
