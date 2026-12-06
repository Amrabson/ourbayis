# -*- coding: utf-8 -*-
"""Send a gift (/send), chessed registries, the Baby & bris category, product requests, deliver-from (2026-12-05)."""
import os
import re
import sqlite3

import i18n
from conftest import add_item, get_csrf, signup
from test_p1 import admin_login

OCCASIONS = ("bris", "girl", "bar", "wedding", "home", "chessed", "any")
NEW_KEYS = [k for k in i18n.T_EN if k.startswith(("send_", "req_", "deliver_from"))] + [
    "nav_send", "event_chessed", "r_event_chessed_hint", "cat_h_baby", "cat_intro_baby", "item_know_baby_1",
    "item_know_baby_2", "item_know_baby_3", "starter_group_baby", "r_deliver_from", "r_deliver_from_hint"]


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _add_baby_item(name="Lightweight stroller", key="test-stroller", **extra):
    cols = dict(name=name, category="baby", price_nis=450, url="https://www.example.com/p/1", store="Example Store",
                seed_key=key, active=1, image="https://www.example.com/p/1.jpg", sort=1)
    cols.update(extra)
    db = _db()
    db.execute("INSERT INTO catalog_items (%s) VALUES (%s)" % (",".join(cols), ",".join("?" * len(cols))),
               list(cols.values()))
    db.commit()
    cid = db.execute("SELECT id FROM catalog_items WHERE seed_key=?", (key,)).fetchone()[0]
    db.close()
    return cid


def _table_counts():
    db = _db()
    names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    counts = {n: db.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] for n in names}
    db.close()
    return counts


def _post_send(client, slug, **over):
    tok = get_csrf(client.get(f"/send/{slug}").get_data(as_text=True))
    data = dict(csrf_token=tok, occasion="bris", recipient="The Levi family", street="Herzl 12", city="Beit Shemesh",
                apt="Floor 2", phone="050-1234567", from_name="Dan Cohen", note="")
    data.update(over)
    return client.post(f"/send/{slug}", data=data)


# ------------------------------------------------------------------ keys and wording
def test_new_strings_exist_in_both_languages_and_avoid_banned_words():
    assert NEW_KEYS
    banned = ("shabbat", "safe", "secure", "best", "top", "#1", "leading")
    for k in NEW_KEYS:
        assert i18n.T_EN.get(k) and i18n.T_HE.get(k), k
        low = i18n.T_EN[k].lower()
        assert not any(re.search(r"\b" + re.escape(w), low) for w in banned), (k, low)
    for o in OCCASIONS:
        assert i18n.T_EN["send_occ_" + o] and i18n.T_HE["send_note_" + o]


# ------------------------------------------------------------------ /send landing
def test_send_landing_has_seven_occasion_chips_in_both_languages(client):
    for lang in ("en", "he"):
        html = client.get(f"/send?lang={lang}").get_data(as_text=True)
        assert (i18n.T_EN if lang == "en" else i18n.T_HE)["send_h1"] in html
        chips = re.findall(r'<a class="chip[^"]*" href="(/send/for/[a-z]+)"', html)
        assert chips == [f"/send/for/{o}" for o in OCCASIONS]
        assert "/catalog" in html and 'id="ask"' in html  # whole catalog link and the request band


def test_occasion_page_lists_baby_items_first_and_cards_link_to_the_gift_page(client):
    _add_baby_item(featured=1)  # the catalog has real baby items now: a featured one leads its category
    html = client.get("/send/for/bris").get_data(as_text=True)
    cards = re.findall(r'class="hx-pcard-name" href="(/send/[^"?]+)\?for=bris"', html)
    assert cards and cards[0] == "/send/test-stroller"
    assert len(cards) <= 24
    for href in cards:
        assert client.get(href).status_code == 200
    # the same view answers /send?for=<occasion>; an unknown one is just "any"
    assert client.get("/send?for=bar").status_code == 200 and client.get("/send?for=nonsense").status_code == 200
    assert client.get("/send/for/nonsense").status_code == 404


# ------------------------------------------------------------------ /send/<slug>
def test_gift_page_form_and_unknown_slug(client):
    _add_baby_item()
    assert client.get("/send/no-such-item").status_code == 404
    assert client.get("/send/test-stroller").status_code == 200
    db = _db()
    db.execute("UPDATE catalog_items SET url='' WHERE seed_key='test-stroller'")
    db.commit()
    db.close()
    assert client.get("/send/test-stroller").status_code == 404   # nothing to order at the store


def test_form_has_csrf_and_honeypot_and_no_value_in_any_href(client):
    _add_baby_item()
    html = client.get("/send/test-stroller?for=bris").get_data(as_text=True)
    form = html.split('id="send-form"', 1)[1].split("</form>", 1)[0]
    assert 'name="csrf_token"' in form and 'name="website"' in form
    for name in ("recipient", "street", "city", "apt", "phone", "from_name", "note", "occasion"):
        assert f'name="{name}"' in form, name
    # the steps panel is there, hidden, until the form is used
    assert 'id="send-steps"' in html and re.search(r'id="send-steps"[^>]*\shidden', html)
    for href in re.findall(r'href="([^"]*)"', html):
        assert "Herzl" not in href and "recipient=" not in href


def test_post_renders_the_steps_and_writes_nothing(client):
    _add_baby_item()
    before = _table_counts()
    r = _post_send(client, "test-stroller")
    after = _table_counts()
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    panel = html.split('id="send-steps"', 1)[1]
    assert "hidden" not in html.split('id="send-steps"', 1)[1].split(">", 1)[0]
    assert "/go/c/" in panel                                   # the store link goes through go_url
    assert "The Levi family" in panel and "Herzl 12, Floor 2" in panel and "Beit Shemesh" in panel
    assert "Phone: 050-1234567" in panel
    assert "Mazel tov on the bris!" in panel and "Dan Cohen" in panel          # note + the sender's name
    assert "https://wa.me/?text=" in panel and "Lightweight%20stroller" in panel
    assert "stays on this page in your browser" in panel
    # nothing about the address was stored: every table keeps its row count (funnel_events is the
    # no-PII daily counter for "steps produced" and is the one allowed to move)
    for table, n in before.items():
        if table != "funnel_events":
            assert after[table] == n, table
    db = _db()
    assert "Herzl" not in "".join(str(tuple(r)) for t_ in ("funnel_events", "rate_events", "messages")
                                  for r in db.execute(f"SELECT * FROM {t_}"))
    db.close()


def test_post_in_hebrew_and_custom_note(client):
    _add_baby_item()
    r = _post_send(client, "test-stroller", note="Wishing you everything good. Dan Cohen")
    assert r.status_code == 200 and "Wishing you everything good. Dan Cohen" in r.get_data(as_text=True)
    client.get("/send/test-stroller?lang=he")
    he = _post_send(client, "test-stroller", occasion="girl").get_data(as_text=True)
    assert i18n.T_HE["send_steps_h"] in he and i18n.T_HE["send_note_girl"] in he


def test_post_needs_the_required_fields_and_csrf_and_honeypot(client):
    _add_baby_item()
    r = _post_send(client, "test-stroller", street="")
    assert r.status_code == 200 and 'class="send-steps"' in r.get_data(as_text=True)
    assert re.search(r'id="send-steps"[^>]*\shidden', r.get_data(as_text=True))
    assert client.post("/send/test-stroller", data=dict(street="x")).status_code == 400   # no CSRF token
    bot = _post_send(client, "test-stroller", website="http://spam.example")
    assert bot.status_code == 302 and "/send/test-stroller" in bot.headers["Location"]


def test_shown_beacon_only_counts(client, app_module):
    _add_baby_item()
    tok = get_csrf(client.get("/send/test-stroller").get_data(as_text=True))
    assert client.post("/send/test-stroller/shown", data=dict(csrf_token=tok)).status_code == 204
    assert client.post("/send/test-stroller/shown", data={}).status_code == 400
    assert client.post("/send/nope/shown", data=dict(csrf_token=tok)).status_code == 404


# ------------------------------------------------------------------ entry points, SEO, export
def test_product_page_header_catbar_and_sitemap_link_to_send(client):
    _add_baby_item()
    html = client.get("/catalog/test-stroller").get_data(as_text=True)
    assert 'href="/send/test-stroller"' in html
    assert html.count('href="/send"') >= 2                                  # header nav + black category bar
    home = client.get("/").get_data(as_text=True)
    assert 'href="/send"' in home
    sitemap = client.get("/sitemap.xml").get_data(as_text=True)
    assert "/send</loc>" in sitemap and "/send/for/bris</loc>" in sitemap


def test_titles(client):
    _add_baby_item()
    assert "<title>Send a gift to a simcha in Israel — OurBayis</title>" in client.get("/send").get_data(as_text=True)
    item = client.get("/send/test-stroller").get_data(as_text=True)
    assert "<title>Send Lightweight stroller as a gift — OurBayis</title>" in item
    assert 'rel="canonical"' in item and 'hreflang="he"' in item


def test_view_counters(client, app_module):
    _add_baby_item()
    ua = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) Chrome/120"}
    client.get("/send", headers=ua)
    client.get("/send/test-stroller", headers=ua)
    db = _db()
    names = {r[0] for r in db.execute("SELECT name FROM funnel_events")}
    db.close()
    assert {"view:send_page", "view:send_item"} <= names


# ------------------------------------------------------------------ chessed registries
def test_chessed_registry_shows_its_label(client):
    signup(client)
    tok = get_csrf(client.get("/registry/new").get_data(as_text=True))
    client.post("/registry/new", data=dict(csrf_token=tok, title="For Rivka", couple_names="Rivka",
                                           event_type="chessed", visibility="public"), follow_redirects=True)
    db = _db()
    reg = db.execute("SELECT * FROM registries").fetchone()
    db.close()
    assert reg["event_type"] == "chessed"
    en = client.get(f"/r/{reg['slug']}?lang=en").get_data(as_text=True)
    he = client.get(f"/r/{reg['slug']}?lang=he").get_data(as_text=True)
    assert i18n.T_EN["event_chessed"] in en and i18n.T_HE["event_chessed"] in he
    import html as _html
    form = _html.unescape(client.get("/registry/edit?lang=en").get_data(as_text=True))
    assert 'value="chessed" selected' in form and i18n.T_EN["r_event_chessed_hint"] in form
    assert 'id="event-chessed-hint" hidden' not in form
    assert i18n.T_EN["event_baby"] == "New baby / bris" and i18n.T_HE["event_baby"] == "תינוק חדש / ברית"


# ------------------------------------------------------------------ baby & bris category
def test_baby_category_page_catbar_and_drawings(client, app_module):
    _add_baby_item()
    _add_baby_item(name="Wooden crib", key="test-crib", image="")
    page = client.get("/gifts/baby-and-bris").get_data(as_text=True)
    assert "Lightweight stroller" in page and "Wooden crib" in page
    assert i18n.T_EN["cat_h_baby"] in page
    home = client.get("/").get_data(as_text=True)
    assert 'href="/gifts/baby-and-bris">Baby &amp; bris</a>' in home
    assert client.get("/catalog?cat=baby").status_code == 200
    base = open(os.path.join(os.path.dirname(__file__), "..", "templates", "base.html"), encoding="utf-8").read()
    for symbol in ("i-baby", "ill-baby", "ill-crib"):
        assert f'id="{symbol}"' in base
    ill = app_module.illustration_for
    assert ill({"name": "City stroller", "seed_key": "", "category": "baby"}) == "baby"
    assert ill({"name": "Wooden crib", "seed_key": "", "category": "baby"}) == "crib"
    assert ill({"name": "Baby bath", "seed_key": "", "category": "baby"}) == "baby"      # the category drawing
    assert app_module.room_of("baby") == "bedroom"
    for n in (1, 2, 3):
        low = i18n.T_EN[f"item_know_baby_{n}"].lower()
        assert "safe" not in low and "secure" not in low and "₪" not in low


def _registry(client, event_type):
    signup(client)
    tok = get_csrf(client.get("/registry/new").get_data(as_text=True))
    client.post("/registry/new", data=dict(csrf_token=tok, title="Our Home", couple_names="Sarah & Dovid",
                                           event_type=event_type, visibility="public"), follow_redirects=True)


def test_starter_page_shows_the_baby_group_only_for_a_baby_registry(client):
    cid = _add_baby_item(starter_group="baby")
    _registry(client, "baby")
    html = client.get("/registry/items/starter").get_data(as_text=True)
    assert f'name="add_{cid}"' in html
    first_group = re.search(r'<h2 class="sub-title"><span class="rail-n">01</span>([^<]+)</h2>', html).group(1)
    assert first_group == "Baby &amp; bris"
    # a wedding registry never sees it, and the public calculator does not count it
    db = _db()
    db.execute("UPDATE registries SET event_type='wedding'")
    db.commit()
    db.close()
    assert f'name="add_{cid}"' not in client.get("/registry/items/starter").get_data(as_text=True)
    assert f'name="add_{cid}"' not in client.get("/setup-cost").get_data(as_text=True)


# ------------------------------------------------------------------ product requests
def test_product_request_is_stored_and_listed_for_the_admin(client, app_module):
    tok = get_csrf(client.get("/catalog").get_data(as_text=True))
    r = client.post("/request-product", data=dict(csrf_token=tok, text="A double stroller", link="https://shop.example/x",
                                                  email="me@example.com", next="/catalog#ask", website=""))
    assert r.status_code == 302 and r.headers["Location"].startswith("/catalog")
    assert "we&#39;ll look for it" in client.get("/catalog").get_data(as_text=True)
    db = _db()
    rows = db.execute("SELECT * FROM product_requests").fetchall()
    db.close()
    assert len(rows) == 1 and rows[0]["text"] == "A double stroller" and rows[0]["status"] == "new"
    assert rows[0]["link"] == "https://shop.example/x" and rows[0]["email"] == "me@example.com"
    for page in ("/catalog", "/send", "/gifts/kitchen"):
        assert 'action="/request-product"' in client.get(page).get_data(as_text=True), page
    admin = app_module.app.test_client()
    admin_login(admin)
    html = admin.get("/admin/requests").get_data(as_text=True)
    assert "A double stroller" in html and "Mark done" in html
    tok = get_csrf(html)
    assert admin.post(f"/admin/requests/{rows[0]['id']}/done", data=dict(csrf_token=tok)).status_code == 302
    assert "Mark new" in admin.get("/admin/requests").get_data(as_text=True)
    assert "Requests" in admin.get("/admin").get_data(as_text=True)


def test_product_request_honeypot_empty_text_and_open_redirect(client):
    tok = get_csrf(client.get("/catalog").get_data(as_text=True))
    bot = client.post("/request-product", data=dict(csrf_token=tok, text="buy pills", website="x"))
    assert bot.status_code == 302
    empty = client.post("/request-product", data=dict(csrf_token=tok, text="   "))
    assert empty.status_code == 302
    away = client.post("/request-product", data=dict(csrf_token=tok, text="thing", next="https://evil.example/"))
    assert away.status_code == 302 and away.headers["Location"].startswith("/catalog")
    db = _db()
    n = db.execute("SELECT COUNT(*) FROM product_requests").fetchone()[0]
    db.close()
    assert n == 1


# ------------------------------------------------------------------ deliver after
def _reg_with_item(client, deliver_from):
    signup(client)
    tok = get_csrf(client.get("/registry/new").get_data(as_text=True))
    client.post("/registry/new", data=dict(csrf_token=tok, title="Our Home", couple_names="Sarah & Dovid",
                                           event_type="wedding", visibility="public", deliver_from=deliver_from),
                follow_redirects=True)
    add_item(client, name="Platta", url="https://example.com/platta")
    db = _db()
    slug = db.execute("SELECT slug FROM registries").fetchone()[0]
    db.close()
    return slug


def test_deliver_from_future_date_shows_in_dialog_and_guest_page(client, app_module):
    slug = _reg_with_item(client, "2099-03-20")
    db = _db()
    assert '"deliver_from": "2099-03-20"' in db.execute("SELECT preferences_json FROM registries").fetchone()[0]
    item_id = db.execute("SELECT id FROM registry_items").fetchone()[0]
    db.close()
    guest = app_module.app.test_client()
    page = guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    assert "Please time the delivery for 20 March 2099" in page and "the couple is not in yet" in page
    he = guest.get(f"/r/{slug}?lang=he").get_data(as_text=True)
    assert "נא לתאם את המשלוח ל-20 במרץ 2099" in he
    html = guest.get(f"/r/{slug}").get_data(as_text=True)
    r = guest.post(f"/r/{slug}/claim/{item_id}", data=dict(csrf_token=get_csrf(html), form_key="k1",
                                                         guest_name="Guest", give="buy"))
    guest_page = guest.get(r.headers["Location"] + "?lang=en").get_data(as_text=True)
    assert "Please time the delivery for 20 March 2099" in guest_page


def test_deliver_from_past_empty_or_garbage_shows_nothing(client, app_module):
    slug = _reg_with_item(client, "2001-01-01")
    guest = app_module.app.test_client()
    assert "time the delivery" not in guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    db = _db()
    db.execute("UPDATE registries SET preferences_json='{\"deliver_from\": \"not a date\"}'")
    db.commit()
    db.close()
    assert "time the delivery" not in guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    tok = get_csrf(client.get("/registry/edit").get_data(as_text=True))
    client.post("/registry/edit", data=dict(csrf_token=tok, title="Our Home", couple_names="Sarah & Dovid",
                                            event_type="wedding", visibility="public", deliver_from="soon"))
    db = _db()
    assert "deliver_from" not in db.execute("SELECT preferences_json FROM registries").fetchone()[0]
    db.close()


# ------------------------------------------------------------------ 2026-12-07: occasion pages + homepage band
def test_each_occasion_page_has_its_own_title_and_heading(client):
    titles = set()
    for o in ("bris", "girl", "bar", "wedding", "home", "chessed"):
        for lang in ("en", "he"):
            html = client.get(f"/send/for/{o}?lang={lang}").get_data(as_text=True)
            title = re.search(r"<title>([^<]*)", html).group(1)
            T = i18n.T_EN if lang == "en" else i18n.T_HE
            assert T["send_h1_" + o] in html and title not in titles
            titles.add(title)
    bris = client.get("/send/for/bris?lang=en").get_data(as_text=True)
    assert 'class="send-guide"' in bris and "/guides/gifts-for-a-bris-in-israel" in bris
    plain = client.get("/send?lang=en").get_data(as_text=True)
    assert i18n.T_EN["send_h1"] in plain and 'class="send-guide"' not in plain


def test_homepage_has_the_send_a_gift_band(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    band = home.split('class="hx-send"', 1)[1].split("</section>", 1)[0]
    assert 'href="/send/for/bris"' in band and 'href="/send"' in band


def test_new_in_the_catalog_row_and_newest_sort(client):
    home = client.get("/?lang=en").get_data(as_text=True)
    row = home.split('id="hx-new-track"', 1)[1].split("</ul>", 1)[0]
    assert 4 <= row.count('class="hx-pcard"') <= 12 and "/catalog?sort=newest" in home
    page = client.get("/catalog?sort=newest&lang=en").get_data(as_text=True)
    assert 'value="newest" selected' in page
