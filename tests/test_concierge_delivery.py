# -*- coding: utf-8 -*-
"""The store's delivery charge in "We'll order it for you" quotes (2026-12-13, SPEC_CONCIERGE_DELIVERY.md)."""
import os
import re
import sqlite3

import i18n
import ob_db
import ob_delivery as D
from conftest import get_csrf
from test_concierge import _catalog, _db, _html, _mails, _post, _rows
from test_p1 import admin_login

OWNER = "owner@example.com"


def _item(category="kitchen", option_group="", price=400):
    return {"category": category, "option_group": option_group, "price_nis": price}


# ------------------------------------------------------------------ rules
def test_flat_and_percentage_rules():
    assert D.delivery_quote("KSP", 399) == (35, True)
    assert D.delivery_quote("KSP", 5) == (35, True)
    assert D.delivery_quote("IKEA", 400) == (290, True)  # 5% = 20, below the 290 minimum
    assert D.delivery_quote("IKEA", 10000) == (500, True)
    assert D.delivery_quote("IKEA", 5800) == (290, True)
    # IKEA's rule already covers furniture
    assert D.delivery_quote("IKEA", 2000, _item("home", "couch", 2000)) == (290, True)


def test_tiers_and_free_thresholds():
    assert [D.delivery_quote("Heichal Menachem", p)[0] for p in (100, 250, 251, 400, 401)] == [35, 35, 30, 30, 22]
    assert [D.delivery_quote("Bug", p)[0] for p in (100, 248, 249, 398, 399, 900)] == [29, 29, 19, 19, 0, 0]
    assert [D.delivery_quote("Golf & Co", p)[0] for p in (100, 198, 199, 348, 349)] == [24, 24, 14, 14, 0]
    assert [D.delivery_quote("Vardinon", p)[0] for p in (298, 299)] == [30, 0]
    assert [D.delivery_quote("Shilav", p)[0] for p in (198, 199)] == [29, 0]
    assert [D.delivery_quote("Fox Home", p)[0] for p in (248, 249)] == [25, 0]
    assert [D.delivery_quote("Hazorfim", p)[0] for p in (398, 399)] == [39, 0]
    assert [D.delivery_quote("Homestyle", p)[0] for p in (298, 299)] == [25, 0]
    assert all(D.delivery_quote("Bug", p)[1] for p in (100, 500))
    assert D.delivery_quote("Bug", 500) == (0, True)  # free is exact


def test_free_threshold_only_stores_estimate_below_it():
    assert D.delivery_quote("Kdusha", 600) == (0, True)
    assert D.delivery_quote("Kdusha", 400) == (D.DELIVERY_ESTIMATE_SMALL, False)
    assert D.delivery_quote("Baby Star", 199) == (29, True)    # its shipping page: ₪29, free from ₪349
    assert D.delivery_quote("Baby Star", 349) == (0, True)
    assert D.delivery_quote("Motsesim", 100) == (D.DELIVERY_ESTIMATE_SMALL, False)


def test_unknown_store_is_an_estimate():
    # checkout-only or per-product stores, and unknown ones (2026-12-14)
    for store in ("ACE", "Cookshop", "Lastprice", "Pomeranz Books", "Home Center", "Hakol LaBait",
                  "Culinartica", "Avi Sofer", "Lev HaBayit", "Never Heard Of It", "", None):
        assert D.delivery_quote(store, 300) == (40, False), store
    assert D.delivery_quote("Judaica Gifts", 300) == (59, True)
    assert D.delivery_quote("Moonled", 300) == (35, True)
    assert D.delivery_quote("Classica Asher", 300) == (35, True) and D.delivery_quote("Classica Asher", 350) == (0, True)
    assert D.delivery_quote("Machsanei Chashmal", 300, _item("appliances", "kettle", 300)) == (40, False)


def test_large_items_use_the_large_estimate_or_the_stores_own_rule():
    big = _item("appliances", "fridge", 3000)
    assert D.is_large(big) and D.is_large(_item("appliances", "", 1000)) and not D.is_large(_item("appliances", "", 999))
    for g in ("washing-machine", "dryer", "dishwasher", "oven", "air-conditioner", "couch", "bed-frame", "wardrobe",
              "mattress", "dining-set", "chest-of-drawers", "baby-crib", "stroller"):
        assert D.is_large(_item("home", g, 500)), g
    assert not D.is_large(_item("kitchen", "kettle", 100)) and not D.is_large(None)
    assert D.delivery_quote("KSP", 3000, big) == (250, False)
    assert D.delivery_quote("Machsanei Chashmal", 3000, big) == (250, False)
    assert D.delivery_quote("Shilav", 1500, _item("home", "couch", 1500)) == (200, False)
    assert D.delivery_quote("Unknown", 1500, _item("home", "couch", 1500)) == (250, False)


def test_foreign_store_note_flag():
    assert D.delivery_quote("Judaica WebStore", 200) == (35, True)
    assert D.is_foreign("Judaica WebStore") and not D.is_foreign("KSP")


def test_every_rule_has_a_source_url():
    for store, rule in D.RULES.items():
        assert rule["source"].startswith("https://"), store


def test_estimates_can_be_overridden_by_env(monkeypatch):
    import importlib
    monkeypatch.setenv("OB_DELIVERY_ESTIMATE_SMALL", "55")
    monkeypatch.setenv("OB_DELIVERY_ESTIMATE_LARGE", "300")
    import sys
    sys.modules.pop("ob_delivery", None)   # other tests' fixtures drop ob_* modules, so import afresh, don't reload
    mod = importlib.import_module("ob_delivery")
    try:
        assert (mod.DELIVERY_ESTIMATE_SMALL, mod.DELIVERY_ESTIMATE_LARGE) == (55, 300)
    finally:
        monkeypatch.undo()
        sys.modules.pop("ob_delivery", None)


# ------------------------------------------------------------------ wording
def test_new_strings_in_both_languages_without_banned_words():
    keys = [k for k in i18n.T_EN if k.startswith(("conc_deliv", "conc_sum_deliv", "conc_box_b", "conc_sum_about"))]
    assert len(keys) >= 8
    for k in keys:
        assert i18n.T_EN.get(k) and i18n.T_HE.get(k), k
        assert sorted(re.findall(r"\{\w+\}", i18n.T_EN[k])) == sorted(re.findall(r"\{\w+\}", i18n.T_HE[k])), k
        for w in ("safe", "secure", "best", "top", "leading", "#1"):
            assert not re.search(r"\b" + w, i18n.T_EN[k].lower()), (k, w)
        for w in ("בטוח", "בטיחות", "מאובטח", "מוביל", "הכי טוב"):
            assert w not in i18n.T_HE[k], (k, w)


# ------------------------------------------------------------------ request page
def test_request_page_shows_delivery_line_and_total_for_a_known_store(client):
    _catalog(store="KSP", price=400)  # delivery 35, fee 35
    page = _html(client, "/concierge/test-kettle")
    assert "Delivery from KSP" in page and "₪35" in page and "₪470" in page
    assert "Delivery (estimate)" not in page
    he = _html(client, "/concierge/test-kettle?lang=he")
    assert "משלוח מ-KSP" in he and "₪470" in he
    # still a definition list for screen readers
    assert re.search(r"<dl>.*<dt>Delivery from KSP</dt><dd[^>]*>₪35</dd>", page, re.S)


def test_free_delivery_reads_free(client):
    _catalog(key="bugbig", store="Bug", price=500)  # free; fee 40
    page = _html(client, "/concierge/bugbig")
    assert "Delivery from Bug" in page and "Free" in page and "₪540" in page
    assert "חינם" in _html(client, "/concierge/bugbig?lang=he")


def test_ikea_line(client):
    _catalog(key="ikea1", store="IKEA", price=400)
    page = _html(client, "/concierge/ikea1")
    assert "Delivery from IKEA" in page and "₪290" in page and "₪725" in page  # 400 + 290 + 35
    he = _html(client, "/concierge/ikea1?lang=he")
    assert "משלוח מ-IKEA" in he and "₪290" in he


def test_unknown_store_shows_estimate_and_hint(client):
    _catalog(store="Some Shop", price=400)
    page = _html(client, "/concierge/test-kettle")
    assert "Delivery (estimate)" in page and "about ₪40" in page and "₪475" in page
    assert "We check the exact delivery charge with the store and tell you before you pay." in page
    he = _html(client, "/concierge/test-kettle?lang=he")
    assert "משלוח (הערכה)" in he and "בערך ₪40" in he and "נבדוק מול החנות" in he


def test_foreign_store_adds_import_line(client):
    _catalog(store="Judaica WebStore", price=400)
    assert "import charges may apply" in _html(client, "/concierge/test-kettle")
    assert "היטלי יבוא" in _html(client, "/concierge/test-kettle?lang=he")
    assert "import charges" not in _html(_catalog_other(client), "/concierge/ksp1")


def _catalog_other(client):
    _catalog(key="ksp1", store="KSP")
    return client


# ------------------------------------------------------------------ stored row, mails, thanks
def test_stored_row_has_delivery_and_ignores_posted_values(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", OWNER)
    _catalog(store="KSP", price=400)
    _post(client, "test-kettle", delivery_nis="0", delivery_exact="0")
    row = _rows()[0]
    assert (row["item_price_nis"], row["delivery_nis"], row["delivery_exact"], row["fee_nis"]) == (400, 35, 1, 35)
    _catalog(key="u", store="Mystery", price=400)
    _post(client, "u")
    row = _rows()[1]
    assert (row["delivery_nis"], row["delivery_exact"]) == (40, 0)


def test_fee_is_still_on_the_item_price_only(client):
    _catalog(key="big", store="IKEA", price=1000)  # fee 80 on 1000, delivery 290
    _post(client, "big")
    row = _rows()[0]
    assert (row["fee_nis"], row["delivery_nis"]) == (80, 290)


def test_emails_and_thanks_show_item_delivery_fee_total(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", OWNER)
    _catalog(store="KSP", price=400)
    _post(client, "test-kettle")
    mails = {m["to_addr"]: m["body"] for m in _mails()}
    guest = mails["dan@example.com"]
    assert "Item price ₪400 + delivery ₪35 + service fee ₪35 = about ₪470" in guest
    assert "Item price ₪400 + delivery ₪35 + fee ₪35 = ₪470" in mails[OWNER]
    thanks = client.get("/concierge/thanks").get_data(as_text=True)
    assert "Delivery from KSP" in thanks and "₪470" in thanks and "<dl>" in thanks


def test_estimate_mentions_estimate_in_guest_mail_and_hebrew(client, app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", OWNER)
    _catalog(store="Some Shop", price=400)
    client.get("/?lang=he")
    _post(client, "test-kettle")
    body = [m["body"] for m in _mails() if m["to_addr"] == "dan@example.com"][0]
    assert "משלוח בערך ₪40 (הערכה)" in body and "בערך ₪475" in body and "נבדוק מול החנות" in body


def test_foreign_note_in_the_guest_mail(client):
    _catalog(store="Judaica WebStore", price=400)
    _post(client, "test-kettle")
    body = [m["body"] for m in _mails() if m["to_addr"] == "dan@example.com"][0]
    assert "import charges may apply" in body


# ------------------------------------------------------------------ admin
def test_admin_detail_quote_and_correction(client, app_module):
    _catalog(store="Some Shop", price=400)
    _post(client, "test-kettle")
    admin = app_module.app.test_client()
    admin_login(admin)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "delivery about ₪40 (estimate)" in detail and "still an estimate" in detail
    assert "Delivery: about ₪40 (estimate)" in detail and "Total: ₪475" in detail
    tok = get_csrf(detail)
    r = admin.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis="62"))
    assert r.status_code == 302
    row = _rows()[0]
    assert (row["delivery_nis"], row["delivery_exact"]) == (62, 1)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Delivery: ₪62" in detail and "Total: ₪497" in detail and "estimate" not in detail.split("Quote email")[1]
    # free, and bad input is refused without changing anything
    admin.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis="0"))
    assert _rows()[0]["delivery_nis"] == 0
    assert "Delivery: Free" in admin.get("/admin/concierge/1").get_data(as_text=True)
    admin.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis="-5"))
    admin.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis="abc"))
    assert _rows()[0]["delivery_nis"] == 0
    assert admin.post("/admin/concierge/99/delivery", data=dict(csrf_token=tok, delivery_nis="5")).status_code == 404


def test_admin_delivery_needs_admin_and_csrf(client, app_module):
    _catalog(store="Some Shop")
    _post(client, "test-kettle")
    tok = get_csrf(client.get("/contact").get_data(as_text=True))
    r = client.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis="1"))
    assert r.status_code in (302, 401, 403) and _rows()[0]["delivery_nis"] == 40
    admin = app_module.app.test_client()
    admin_login(admin)
    assert admin.post("/admin/concierge/1/delivery", data=dict(delivery_nis="1")).status_code in (400, 403)
    assert _rows()[0]["delivery_nis"] == 40


# ------------------------------------------------------------------ migration
def test_migration_47_keeps_old_totals(tmp_path):
    db = sqlite3.connect(str(tmp_path / "old.db"))
    db.row_factory = sqlite3.Row
    ob_db._m041_concierge_requests(db)
    db.execute("INSERT INTO concierge_requests (item_price_nis, fee_nis) VALUES (400, 35)")
    ob_db._m047_concierge_delivery(db)
    ob_db._m047_concierge_delivery(db)  # idempotent
    row = db.execute("SELECT * FROM concierge_requests").fetchone()
    assert (row["delivery_nis"], row["delivery_exact"]) == (0, 1)
    assert ob_db.MIGRATIONS[-1] is ob_db._m047_concierge_delivery and len(ob_db.MIGRATIONS) == 47


def test_old_row_renders_unchanged_total(client, app_module):
    _catalog(store="KSP", price=400)
    cid = _db().execute("SELECT id FROM catalog_items").fetchone()[0]
    db = _db()
    db.execute("INSERT INTO concierge_requests (catalog_id, item_price_nis, fee_nis, currency, lang, guest_name,"
               " guest_email) VALUES (?,?,?,?,?,?,?)", (cid, 400, 35, "USD", "en", "Old", "old@example.com"))
    db.commit()
    admin = app_module.app.test_client()
    admin_login(admin)
    detail = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Total: ₪435" in detail and "Delivery: Free" in detail


# ------------------------------------------------------------------ catalog box
def test_catalog_box_text_in_both_languages(client):
    _catalog(key="k", store="KSP", price=400)
    _catalog(key="b", store="Bug", price=500)
    _catalog(key="u", store="Some Shop", price=400)
    en = _html(client, "/catalog/k")
    assert "delivery from KSP (about ₪35)" in en and "service fee of about ₪35" in en
    he = _html(client, "/catalog/k?lang=he")
    assert "משלוח מ-KSP (בערך ₪35)" in he
    assert "delivery is free from this store at this price" in _html(client, "/catalog/b?lang=en")
    assert "המשלוח מהחנות הזאת חינם במחיר הזה" in _html(client, "/catalog/b?lang=he")
    assert "an estimate of about ₪40" in _html(client, "/catalog/u?lang=en")
    assert "הערכה של כ-₪40" in _html(client, "/catalog/u?lang=he")
