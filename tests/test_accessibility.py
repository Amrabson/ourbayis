# -*- coding: utf-8 -*-
"""Accessibility statement + markup checks for the public pages (SPEC_ACCESSIBILITY.md, 2026-12-10)."""
import os
import re
import subprocess
import sys
from html.parser import HTMLParser

import pytest

from conftest import signup, get_csrf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class _Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.imgs_no_alt = []
        self.h1 = 0
        self.unlabeled = []
        self.labels_for = set()
        self.fields = []
        self._in_label = 0
        self.links = []
        self.in_body = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "body":
            self.in_body = True
        if tag == "a" and self.in_body:
            self.links.append(a)
        if tag == "img" and "alt" not in a:
            self.imgs_no_alt.append(a.get("src"))
        if tag == "h1":
            self.h1 += 1
        if tag == "label":
            self._in_label += 1
            if a.get("for"):
                self.labels_for.add(a["for"])
        if (tag in ("input", "select", "textarea")
                and a.get("type") not in ("hidden", "submit", "button", "image")
                and a.get("aria-hidden") != "true"):
            self.fields.append((a, bool(self._in_label)))

    def handle_endtag(self, tag):
        if tag == "label":
            self._in_label -= 1

    def problems(self):
        out = []
        for a, in_label in self.fields:
            if in_label or a.get("aria-label") or a.get("aria-labelledby") or a.get("title"):
                continue
            if a.get("id") and a["id"] in self.labels_for:
                continue
            out.append((a.get("name"), a.get("id")))
        return out


def _audit(html):
    p = _Page()
    p.feed(html)
    return p


def _login_pages(client):
    signup(client)


PUBLIC = ["/", "/catalog", "/sample", "/send", "/guides", "/signup", "/contact", "/accessibility",
          "/how-it-works", "/login", "/sets", "/sets/shabbos-table", "/sets/baking/order", "/gifts/kitchen", "/gifts/kitchen/baking"]


@pytest.mark.parametrize("lang", ["en", "he"])
@pytest.mark.parametrize("path", PUBLIC)
def test_public_pages_alt_labels_one_h1(client, path, lang):
    html = client.get(path + ("&" if "?" in path else "?") + "lang=" + lang).get_data(as_text=True)
    p = _audit(html)
    assert not p.imgs_no_alt, (path, p.imgs_no_alt)
    assert not p.problems(), (path, p.problems())
    assert p.h1 == 1, (path, p.h1)


def test_catalog_item_guide_and_registry_form(client, app_module):
    with app_module.app.app_context():
        row = app_module.get_db().execute("SELECT * FROM catalog_items WHERE active=1 ORDER BY id LIMIT 1").fetchone()
        slug = app_module.catalog_slug(row)
    import guides
    paths = [f"/catalog/{slug}", f"/guides/{guides.GUIDES[0]['slug']}"]
    for path in paths:
        for lang in ("en", "he"):
            p = _audit(client.get(f"{path}?lang={lang}").get_data(as_text=True))
            assert not p.imgs_no_alt and not p.problems() and p.h1 == 1, (path, lang)
    signup(client)
    for lang in ("en", "he"):
        r = client.get(f"/registry/new?lang={lang}")
        p = _audit(r.get_data(as_text=True))
        assert not p.imgs_no_alt and not p.problems() and p.h1 == 1, ("registry form", lang, p.problems())


def test_statement_page_both_languages_and_sitemap(client):
    en = client.get("/accessibility?lang=en").get_data(as_text=True)
    he = client.get("/accessibility?lang=he").get_data(as_text=True)
    assert "Accessibility statement" in en and "5568" in en and "December 2026" in en
    assert "הצהרת נגישות" in he and "5568" in he
    assert "fully complies" not in en and "מלא" not in re.sub(r"<[^>]+>", " ", he).replace("במלואו", "")
    body_en = re.sub(r"<[^>]+>", " ", en.split("<main", 1)[1].split("</main>", 1)[0])
    assert not re.search(r"\b(safe|safely|safety|secure|best|top|leading)\b", body_en, re.I)
    for bad in ("בטוח", "בטיחות", "מאובטח", "מוביל", "הכי טוב"):
        assert bad not in re.sub(r"<[^>]+>", " ", he)
    sm = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/accessibility</loc>" in sm and "/accessibility?lang=he</loc>" in sm


def test_statement_shows_contact_escaped(client, app_module, monkeypatch):
    monkeypatch.setenv("OB_ACCESSIBILITY_CONTACT", "Dana <b>Levi</b>, 050-0000000")
    html = client.get("/accessibility").get_data(as_text=True)
    assert "Dana &lt;b&gt;Levi&lt;/b&gt;, 050-0000000" in html and "<b>Levi</b>" not in html
    monkeypatch.delenv("OB_ACCESSIBILITY_CONTACT")
    assert "Dana" not in client.get("/accessibility").get_data(as_text=True)


@pytest.mark.parametrize("lang", ["en", "he"])
def test_footer_link_and_skip_link_first(client, lang):
    html = client.get(f"/?lang={lang}").get_data(as_text=True)
    assert 'href="/accessibility"' in html
    p = _audit(html)
    assert p.links[0].get("href") == "#main" and "skip-link" in (p.links[0].get("class") or "")
    assert re.search(r'<main[^>]*\sid="main"', html)
    skip = "Skip to main content" if lang == "en" else "דילוג לתוכן הראשי"
    assert skip in html


def test_flash_container_is_announced(client):
    signup(client)
    html = client.get("/dashboard").get_data(as_text=True)
    # flashes are rendered with role=status/alert, the stack itself is a polite live region
    r = client.post("/login", data=dict(csrf_token=get_csrf(client.get("/login").get_data(as_text=True)),
                                        email="nobody@x.com", password="wrongpass1"), follow_redirects=True)
    page = r.get_data(as_text=True)
    m = re.search(r'<div class="wrap flash-stack"[^>]*>', page)
    if m:
        assert "aria-live" in m.group(0) or "role=" in m.group(0)
        assert 'role="alert"' in page or 'role="status"' in page


def test_viewport_does_not_block_zoom(client):
    html = client.get("/").get_data(as_text=True)
    vp = re.search(r'<meta name="viewport" content="([^"]+)"', html).group(1)
    assert "maximum-scale" not in vp and "user-scalable" not in vp


def test_contact_form_offers_accessibility_topic(client):
    en = client.get("/contact?lang=en").get_data(as_text=True)
    he = client.get("/contact?lang=he").get_data(as_text=True)
    assert 'value="accessibility"' in en and ">Accessibility<" in en
    assert 'value="accessibility"' in he and "נגישות" in he
    assert 'value="accessibility" selected' in client.get("/contact?topic=accessibility").get_data(as_text=True)


def test_new_tab_links_announce_it(client):
    html = client.get("/?lang=en").get_data(as_text=True)
    for m in re.finditer(r'<a [^>]*target="_blank"[^>]*>.*?</a>', html, re.S):
        assert "opens in a new tab" in m.group(0).lower(), m.group(0)[:200]


def test_reduced_motion_rule_exists():
    css = open(os.path.join(BASE, "static", "style.css"), encoding="utf-8").read()
    assert "prefers-reduced-motion: reduce" in css and ":focus-visible" in css


def _check(tmp_path, **env):
    e = {**os.environ, "OB_DB_PATH": os.environ["OB_DB_PATH"], "PYTHONIOENCODING": "utf-8"}
    e.pop("OB_ACCESSIBILITY_CONTACT", None)
    e.update(env)
    return subprocess.run([sys.executable, os.path.join(BASE, "manage.py"), "check"], cwd=BASE, env=e,
                          capture_output=True, text=True, encoding="utf-8")


def test_manage_check_warns_without_accessibility_contact(app_module, tmp_path):
    subprocess.run([sys.executable, os.path.join(BASE, "manage.py"), "create-admin", "owner"], cwd=BASE,
                   env={**os.environ, "OB_DB_PATH": os.environ["OB_DB_PATH"],
                        "OB_ADMIN_PASSWORD": "a-very-long-admin-password"}, capture_output=True)
    r = _check(tmp_path)
    assert "WARNING: OB_ACCESSIBILITY_CONTACT is not set" in r.stdout
    r = _check(tmp_path, OB_ACCESSIBILITY_CONTACT="Dana, 050-0000000")
    assert "OB_ACCESSIBILITY_CONTACT" not in r.stdout


# ---- logged-in (couple-facing) pages, 2026-12-10 ----

class _Deep(_Page):
    """Adds: progress elements with a text alternative, ids that fields point at with aria-describedby."""

    def __init__(self):
        super().__init__()
        self.progress_bad = []
        self.ids = set()
        self.described = []
        self.heading_levels = []

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if a.get("aria-describedby"):
            self.described.append(a["aria-describedby"])
        if tag in ("h1", "h2", "h3", "h4"):
            self.heading_levels.append(int(tag[1]))
        if tag == "progress" or a.get("role") == "progressbar":
            if not (a.get("aria-label") or a.get("aria-labelledby") or a.get("title")):
                self.progress_bad.append(a)
            if a.get("role") == "progressbar" and "aria-valuenow" not in a:
                self.progress_bad.append(a)


def _deep(html):
    p = _Deep()
    p.feed(html)
    return p


def _setup_couple(client, app_module):
    import sqlite3
    from conftest import add_item, create_registry
    signup(client, email="couple@example.com")
    create_registry(client, couple="Dina & Yossi")
    add_item(client, name="Electric kettle", price_nis="64", url="https://ksp.co.il/item/1")
    add_item(client, name="Platta", price_nis="300", url="https://example.com/p")
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    db.execute("UPDATE registries SET delivery_note='Nachal Dolev 12', paypal_url='https://paypal.me/dinayossi', "
               "bank_holder='Dina Cohen', bank_code='12', bank_branch='600', bank_account='123456'")
    db.commit()
    slug = db.execute("SELECT slug FROM registries").fetchone()["slug"]
    item_id = db.execute("SELECT id FROM registry_items ORDER BY id").fetchone()["id"]
    guest = app_module.app.test_client()
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    r = guest.post(f"/r/{slug}/claim/{item_id}", data=dict(
        csrf_token=get_csrf(page), form_key=get_form_key_(page), guest_name="Aunt Malka",
        message="Mazel tov!", give="buy"))
    token = r.headers["Location"].rsplit("/", 1)[-1]
    return guest, token, item_id


def get_form_key_(html):
    from conftest import get_form_key
    return get_form_key(html)


COUPLE_PATHS = ["/dashboard", "/registry/edit", "/registry/items", "/registry/items/starter", "/registry/people",
                "/dashboard/thanks", "/registry/check", "/account", "/registry/share", "/checklist",
                "/dashboard/print"]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_logged_in_pages_alt_labels_one_h1_progress(client, app_module, lang):
    guest, token, item_id = _setup_couple(client, app_module)
    paths = COUPLE_PATHS + [f"/registry/items/{item_id}/edit"]
    for path in paths:
        r = client.get(path + ("&" if "?" in path else "?") + "lang=" + lang, follow_redirects=True)
        assert r.status_code == 200, (path, r.status_code)
        p = _deep(r.get_data(as_text=True))
        assert not p.imgs_no_alt, (path, p.imgs_no_alt)
        assert not p.problems(), (path, p.problems())
        if path != "/dashboard/print":
            assert p.h1 == 1, (path, p.h1)
        assert not p.progress_bad, (path, p.progress_bad)
        for ref in p.described:
            for i in ref.split():
                assert i in p.ids, (path, "aria-describedby points nowhere", i)
        lv = p.heading_levels
        for a, b in zip(lv, lv[1:]):
            assert b <= a + 1, (path, "heading level skipped", lv)
    r = guest.get(f"/g/{token}?lang={lang}")
    p = _deep(r.get_data(as_text=True))
    assert not p.imgs_no_alt and not p.problems() and p.h1 == 1 and not p.progress_bad, ("guest gift page", p.problems())


def test_registry_form_bank_and_chip_in_fields_are_labelled(client, app_module):
    _setup_couple(client, app_module)
    html = client.get("/registry/edit?lang=en").get_data(as_text=True)
    for name in ("bank_holder", "bank_code", "bank_branch", "bank_account", "bank_iban"):
        m = re.search(r'<(?:input|select)[^>]*name="%s"[^>]*>' % name, html)
        assert m, name
        tag = m.group(0)
        i = re.search(r'id="([^"]+)"', tag)
        assert ("aria-label" in tag) or (i and re.search(r'<label[^>]*for="%s"' % re.escape(i.group(1)), html)) \
            or re.search(r'<label[^>]*>[^<]*(?:<[^>]+>[^<]*)*?%s' % re.escape(tag[:30]), html), name


def test_concierge_form_labelled(client, app_module):
    with app_module.app.app_context():
        rows = app_module.get_db().execute("SELECT * FROM catalog_items WHERE active=1").fetchall()
        row = next(r for r in rows if app_module.concierge_ok(r))
        slug = app_module.catalog_slug(row)
    for lang in ("en", "he"):
        r = client.get(f"/concierge/{slug}?lang={lang}")
        assert r.status_code == 200
        p = _deep(r.get_data(as_text=True))
        assert not p.imgs_no_alt and not p.problems() and p.h1 == 1, (lang, p.problems())


def test_hints_are_tied_to_their_fields_and_row_buttons_name_the_gift(client, app_module):
    _setup_couple(client, app_module)
    form = client.get("/registry/edit?lang=en").get_data(as_text=True)
    for hint_id in ("bank-hint", "pay-hint", "delivery-hint", "pw-hint"):
        assert f'id="{hint_id}"' in form and f'aria-describedby="{hint_id}"' in form, hint_id
    items = client.get("/registry/items?lang=en").get_data(as_text=True)
    assert 'aria-label="Save \u2014 Electric kettle"' in items
    assert 'aria-label="Remove \u2014 Electric kettle"' in items
    items = client.get("/registry/items?lang=en&q=kettle").get_data(as_text=True)
    assert 'aria-label="Add \u2014 ' in items  # the catalog "Add" buttons say which gift


def test_focus_ring_and_stamp_contrast_rules_exist():
    css = open(os.path.join(BASE, "static", "style.css"), encoding="utf-8").read()
    assert ".home .dash-next .link-arrow { color: var(--ink); }" in css      # dark on the pale box, not pink on pink
    assert ".home .dash-next .kicker { color: var(--accent-deep); }" in css
    assert ".vis-stamp { opacity: 1; }" in css
    assert ".dash-page .share-ticket .share-more a" in css


def test_the_small_line_on_a_pay_button_is_as_white_as_the_button():
    """Faded to 85%, "paypal.me/..." on the red button was 4.29:1; small text needs 4.5:1 (found with axe, 2026-12-28)."""
    css = open(os.path.join(BASE, "static", "style.css"), encoding="utf-8").read()
    assert "opacity" not in re.search(r"\.pay-btn small \{([^}]*)\}", css).group(1)
