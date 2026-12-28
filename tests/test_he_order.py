# -*- coding: utf-8 -*-
"""A number after a name in English letters, in a Hebrew line (2026-12-28).

In "סט קערות — Cory, 6 קערות" the browser takes ", 6" as part of the English name, and shows the 6 before the name instead of beside
"קערות". An invisible right-to-left mark after the name puts it right, and a left-to-right one keeps the plus of
"IKEA 365+" in its place: he_order(), which pick() applies to every Hebrew text."""
import json
import re
import time
from pathlib import Path

import pytest

from conftest import add_item, create_registry, signup
from test_p2 import _db

ROOT = Path(__file__).resolve().parent.parent
RLM, LRM = "\u200f", "\u200e"   # drawn below as | and <
# a Latin letter, then no Hebrew up to: a separator, a number, and Hebrew after the number
APART = re.compile(r"[A-Za-z][^\u0590-\u05FF\u200f]*?[,;:·|—–(]\s*[₪$~≈×]?\d[\d.,×x/%+\s-]*[\u05D0-\u05EA]")


@pytest.mark.parametrize("text, want", [
    ("סט קערות — פוקס הום Cory, 6 קערות מרק", "סט קערות — פוקס הום Cory|, 6 קערות מרק"),
    ("מדיח כלים 60 ס״מ, Midea (14 מערכות)", "מדיח כלים 60 ס״מ, Midea| (14 מערכות)"),
    ("Chromex CHS-1055-B — 6.5 ל׳, 320 וואט", "Chromex CHS-1055-B| — 6.5 ל׳, 320 וואט"),
    ("מגבות (Zero Twist), 550 גרם", "מגבות (Zero Twist)|, 550 גרם"),
    ("Sharp R-703Z(K) — 23 ל׳", "Sharp R-703Z(K)| — 23 ל׳"),
    ("מחבת IKEA 365+, 28 ס״מ", "מחבת IKEA 365+<|, 28 ס״מ"),
    ("סיר, נירוסטה, IKEA 365+", "סיר, נירוסטה, IKEA 365+<"),
    ("מחבת — 28 ס״מ, IKEA 365+ נירוסטה", "מחבת — 28 ס״מ, IKEA 365+< נירוסטה"),
    ("קופה XL, 27×18×9 ס״מ", "קופה XL|, 27×18×9 ס״מ"),
    ("מנוע DC 300W, 60 סל״ד, Mira PTC, 2000 / 1300 וואט", "מנוע DC 300W|, 60 סל״ד, Mira PTC|, 2000 / 1300 וואט"),
])
def test_the_number_stays_with_its_hebrew(app_module, text, want):
    got = app_module.he_order(text)
    assert got == want.replace("|", RLM).replace("<", LRM)
    assert not APART.search(got)


@pytest.mark.parametrize("text", [
    "", None, "Kettle, 6 cups", "סיר בישול איטי 6.5 ליטר, Gold Line ATL-066 (לצ׳ולנט)",
    "מיקסר KitchenAid (5 L) אדום", "סכין Global G-2, 20", "סיר לחץ 6.5 ליטר + 3 ליטר", "IKEA 365+, 28 cm"])
def test_other_texts_are_left_alone(app_module, text):
    assert app_module.he_order(text) == text


@pytest.mark.parametrize("text", ["x,1" * 2000 + "!א", "Our story, 5 years of it. " * 240 + "שלום", "a" + " " * 6000 + "א", "a+" * 3000 + "א"])
def test_a_long_message_takes_no_time(app_module, text):
    """2,000 letters like the first one, the most a couple's message can be, held a page up for two seconds."""
    start = time.perf_counter()
    app_module.he_order(text)
    assert time.perf_counter() - start < 1


def test_every_product_reads_in_order(app_module):
    seed = json.loads((ROOT / "seed_catalog.json").read_text(encoding="utf-8"))["items"]
    texts = [it[f] for it in seed for f in ("name_he", "model_he") if it.get(f)]
    assert sum(bool(APART.search(x)) for x in texts) > 40          # the catalog itself is kept as typed
    for x in texts:
        assert not APART.search(app_module.he_order(x)), x
        assert app_module.he_order(x).replace(RLM, "").replace(LRM, "") == x


def test_on_the_pages(client, app_module):
    name = "סט קערות — פוקס הום Cory, 6 קערות מרק מקרמיקה לבנה"
    slug = _db().execute("SELECT seed_key FROM catalog_items WHERE name_he=?", (name,)).fetchone()[0]
    page = client.get(f"/catalog/{slug}?lang=he").get_data(as_text=True)
    assert "Cory" + RLM + ", 6 קערות" in re.search(r"<h1.*?</h1>", page, re.S).group(0)
    assert RLM not in client.get(f"/catalog/{slug}?lang=en").get_data(as_text=True)


def test_the_couples_gifts_and_their_emails(client, app_module):
    """The store is in English letters and "1 שוריין" comes after it; the gift's own name is a couple's copy."""
    signup(client)
    create_registry(client)
    add_item(client, "Bowls", "139")
    db = _db()
    db.execute("UPDATE registry_items SET store='Fox Home', name_he='קערות Cory, 6 יחידות'")
    db.execute("INSERT INTO claims (registry_id, item_id, guest_name, message, qty, kind, status) SELECT registry_id, id, 'Dov', 'Mazel tov', 1, 'item', 'received'"
               " FROM registry_items")
    db.commit()
    row = re.search(r'<span class="gift-meta bdi">.*?</em>', client.get("/registry/items?lang=he").get_data(as_text=True), re.S).group(0)
    assert " · <bdi>Fox Home</bdi>" in row and "1 התקבל" in row
    for path in ("/dashboard", "/dashboard/thanks", "/dashboard/keepsake", "/registry/receipts"):
        page = client.get(path + "?lang=he").get_data(as_text=True)
        assert "Cory" + RLM + ", 6 יחידות" in page and "Cory, 6" not in page, path
    item, reg = db.execute("SELECT * FROM registry_items").fetchone(), db.execute("SELECT * FROM registries").fetchone()
    with app_module.app.test_request_context("/"):
        app_module.notify_owner(app_module.get_db(), reg, "mail_reported", "he", qty=1, name="Dov", item=item)
        app_module.get_db().commit()
    assert "Cory" + RLM + ", 6 יחידות" in db.execute("SELECT body FROM mail_outbox ORDER BY id DESC").fetchone()[0]


def test_pages_choose_the_language_with_pick():
    """A text taken by hand (`x['name_he'] if rtl and x['name_he'] else x['name']`) misses the mark."""
    for path in sorted((ROOT / "templates").glob("*.html")):
        assert not re.search(r"_he'\] if rtl", path.read_text(encoding="utf-8")), path.name
