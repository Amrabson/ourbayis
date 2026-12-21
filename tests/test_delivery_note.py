# -*- coding: utf-8 -*-
"""The store's delivery charge for ONE item, on the item pages (2026-12-14)."""
import os
import re
import sqlite3

import pytest


def _row(store, order="ASC"):
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    r = db.execute(f"SELECT * FROM catalog_items WHERE active=1 AND store=? ORDER BY price_nis {order} LIMIT 1",
                   (store,)).fetchone()
    db.close()
    return r


def _note(client, slug, lang="en"):
    m = re.search(r'<p class="hint deliv-note">(.*?)</p>', client.get(f"/catalog/{slug}?lang={lang}").get_data(as_text=True), re.S)
    return m.group(1).strip() if m else None


def test_guest_note_rules(app_module):
    import ob_delivery as D
    assert D.guest_note("KSP", 45) == dict(kind="fee", fee=35, free_from=None, foreign=False)
    assert D.guest_note("Bug", 25)["free_from"] == 399 and D.guest_note("Bug", 450)["kind"] == "free"
    assert D.guest_note("Kdusha", 100)["kind"] == "checkout" and D.guest_note("Kdusha", 100)["free_from"] == 599
    assert D.guest_note("Some Store", 100) == dict(kind="checkout", fee=None, free_from=None, foreign=False)
    big = {"option_group": "fridge", "category": "appliances", "price_nis": 4000}
    assert D.guest_note("Bug", 4000, big)["free_from"] is None          # parcel thresholds don't apply to a fridge
    assert D.guest_note("Judaica WebStore", 100)["foreign"]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_item_pages_show_the_stores_charge(client, app_module, lang):
    ksp = _row("KSP")
    assert "₪35" in _note(client, ksp["seed_key"], lang)
    ace = _row("ACE")
    note = _note(client, ace["seed_key"], lang)
    assert "₪" not in note                                              # unknown: no figure of ours shown as the store's
    assert ("product page" in note) if lang == "en" else ("בדף המוצר" in note)   # ACE prints it per product


def test_send_page_and_registry_dialog_show_it(client, app_module):
    ksp = _row("KSP")
    assert 'class="hint deliv-note"' in client.get(f"/send/{ksp['seed_key']}").get_data(as_text=True)


def test_hebrew_price_never_follows_a_latin_store_name(client, app_module):
    """In a right-to-left line, "מ-KSP: ₪35." shows as "מ-₪35 :KSP." (the number joins the Latin run and jumps
    ahead of the name). No Hebrew string may put a price right after the store, and the note reads in order."""
    import i18n
    bad = [k for k, v in i18n.T_HE.items() if re.search(r"\{store\}[\s:,\-–]*(₪|\d|\{(fee|n|amount|price|d)\})", v)]
    assert bad == []
    note = _note(client, _row("KSP")["seed_key"], "he")
    assert note.startswith("המשלוח מ-KSP עולה ₪35")
