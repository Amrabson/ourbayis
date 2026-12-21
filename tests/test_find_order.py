# -*- coding: utf-8 -*-
"""Find a registry (2026-12-21): the simcha nearest today comes first, closed registries last."""
import os
import sqlite3
from datetime import date, timedelta

from conftest import create_registry, signup


def _registries(app_module, rows):
    """rows: (couple, days from today or None, closed). Created in this order, so the last is the newest."""
    for i, (couple, _d, _c) in enumerate(rows):
        c = app_module.app.test_client()
        signup(c, email=f"o{i}@example.com")
        create_registry(c, couple=couple)
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.execute("UPDATE registries SET visibility='public'")
    for i, (couple, days, closed) in enumerate(rows):
        when = (date.today() + timedelta(days=days)).isoformat() if days is not None else ""
        db.execute("UPDATE registries SET event_date=?, closed_at=?, created_at=? WHERE couple_names=?",
                   (when, "2026-01-01 10:00:00" if closed else None, f"2026-01-{10 + i:02d} 10:00:00", couple))
    db.commit()
    db.close()


def _order(html, names):
    pos = {n: html.find(n) for n in names}
    assert all(p >= 0 for p in pos.values()), pos
    return sorted(names, key=pos.get)


ROWS = [("Rivka & Avi Levi", -400, False), ("Chana & Moshe Levi", 9, False), ("Leah & Dov Levi", None, False),
        ("Tamar & Eli Levi", 2, True), ("Miri & Yossi Levi", -20, False), ("Dina & Shmuel Levi", 60, False)]
NAMES = [r[0].replace("&", "&amp;") for r in ROWS]


def test_nearest_simcha_first_then_undated_then_closed(client, app_module):
    _registries(app_module, ROWS)
    html = client.get("/find?q=Levi&lang=en").get_data(as_text=True)
    assert _order(html, NAMES) == ["Chana &amp; Moshe Levi", "Miri &amp; Yossi Levi", "Dina &amp; Shmuel Levi",
                                   "Rivka &amp; Avi Levi", "Leah &amp; Dov Levi", "Tamar &amp; Eli Levi"]


def test_names_that_sound_the_same_keep_the_same_order(client, app_module):
    _registries(app_module, ROWS)
    html = client.get("/find?q=Levy&lang=he").get_data(as_text=True)
    assert "שנשמעים אותו דבר" in html
    assert _order(html, NAMES)[:2] == ["Chana &amp; Moshe Levi", "Miri &amp; Yossi Levi"]
    assert _order(html, NAMES)[-1] == "Tamar &amp; Eli Levi"


def test_two_words_and_wildcards_still_bind(client, app_module):
    _registries(app_module, ROWS)
    html = client.get("/find", query_string={"q": "Chana Levi"}).get_data(as_text=True)
    assert "Chana &amp; Moshe Levi" in html and "Rivka" not in html
    assert "No registries found" in client.get("/find", query_string={"q": "Le_i %"}).get_data(as_text=True)


def test_one_letter_asks_for_more_instead_of_listing_everyone(client, app_module):
    _registries(app_module, ROWS)
    html = client.get("/find?q=L&lang=en").get_data(as_text=True)
    assert "Type at least two letters" in html and "Levi" not in html
    he = client.get("/find", query_string={"q": "ל", "lang": "he"}).get_data(as_text=True)
    assert "הקלידו לפחות שתי אותיות" in he and "Levi" not in he
    assert "Chana &amp; Moshe Levi" in client.get("/find?q=Le&lang=en").get_data(as_text=True)
