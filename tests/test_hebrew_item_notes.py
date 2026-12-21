# -*- coding: utf-8 -*-
"""Hebrew notes that name a product must not put a gendered verb right after it. "{item} נבחר" reads wrong for every
feminine product ("פלטת שבת נבחר"), so those notes name the product after a colon,
where nothing has to agree with it (fixed 2026-12-22: pick_on_note, pick_off_note, added_note, conc_upd_delivered_subj)."""
import re

import i18n
from conftest import get_csrf

AJAX = {"X-Requested-With": "fetch"}


def test_no_passive_verb_straight_after_a_product_name():
    bad = {k: v for k, v in i18n.T_HE.items()
           if re.search(r"\{(item|name)\} (נ|הו|הו?ת)[א-ת]*(?=[\s.,]|$)", v) and "{item}" in v}
    assert not bad, bad


def test_pick_note_on_a_feminine_product_reads_right(client, app_module):
    with app_module.app.app_context():
        row = app_module.get_db().execute(
            "SELECT id, name_he FROM catalog_items WHERE active=1 AND name_he LIKE 'פלטת%' LIMIT 1").fetchone()
    assert row, "the catalog has a platta"
    tok = get_csrf(client.get("/catalog?lang=he").get_data(as_text=True))
    d = client.post("/registry/items/add", data=dict(csrf_token=tok, catalog_id=str(row["id"])), headers=AJAX).get_json()
    assert d["message"] == "בחרתם: " + row["name_he"]
    d = client.post("/registry/items/add", data=dict(csrf_token=tok, catalog_id=str(row["id"]), off="1"),
                    headers=AJAX).get_json()
    assert d["message"] == "הורדתם מהבחירה: " + row["name_he"]
