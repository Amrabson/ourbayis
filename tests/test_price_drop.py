# -*- coding: utf-8 -*-
"""Guest-facing "Lower now" price on /r/<slug>, the "Price dropped first" sort, and the couple's
"Use the new price" button. Real seed catalog, temp DB from conftest."""
from datetime import date, timedelta

import pytest

from conftest import get_csrf, signup
from test_p2 import _couple_with_catalog_items, _db

TODAY = date.today().isoformat()
OLD = (date.today() - timedelta(days=60)).isoformat()
KEYS = ["microwave", "toaster-oven", "kettle", "blender", "mixer"]


def _seed_keys(n=5):
    db = _db()
    rows = db.execute("SELECT seed_key FROM catalog_items WHERE active=1 AND url != '' AND price_nis >= 200"
                      " AND seed_key IS NOT NULL AND seed_key != '' ORDER BY id").fetchall()
    db.close()
    return [r[0] for r in rows[:n]]


@pytest.fixture
def reg5(client, app_module):
    reg, items = _couple_with_catalog_items(client, app_module, _seed_keys())
    return reg, list(items.values())


def _set_catalog(item, price, checked=TODAY, status="verified"):
    db = _db()
    db.execute("UPDATE catalog_items SET price_nis=?, price_status=?, price_checked_at=? WHERE id=?",
               (price, status, checked, item["catalog_id"]))
    db.execute("UPDATE registry_items SET price_checked_at=? WHERE id=?", (OLD, item["id"]))
    db.commit()
    db.close()


def _page(client, reg, lang="en"):
    return client.get(f"/r/{reg['slug']}?lang={lang}").get_data(as_text=True)


def _card(html, item):
    start = html.index(f'id="item-{item["id"]}"')
    return html[start:html.index("</article>", start)]


def test_qualifying_drop_shows_both_prices(client, reg5):
    reg, items = reg5
    it = items[0]
    old = it["price_nis"]
    new = old - max(50, old // 10)
    _set_catalog(it, new)
    en = _card(_page(client, reg, "en"), it)
    assert f"₪{new:,}" in en and f"₪{old:,}" in en
    assert "Lower now" in en and '<s>' in en and 'sr-only">was ' in en
    assert f'data-price="{new}"' in en and 'data-drop="1"' in en
    he = _card(_page(client, reg, "he"), it)
    assert f"₪{new:,}" in he and f"₪{old:,}" in he and "מחיר נמוך יותר עכשיו" in he and "קודם" in he
    # the other items are untouched
    assert "Lower now" not in _card(_page(client, reg, "en"), items[1])
    # nothing was written to the couple's list
    db = _db()
    assert db.execute("SELECT price_nis FROM registry_items WHERE id=?", (it["id"],)).fetchone()[0] == old


@pytest.mark.parametrize("case", ["small_pct", "small_nis", "old_check", "rise", "estimate"])
def test_non_qualifying_changes_show_nothing(client, reg5, case):
    reg, items = reg5
    it = items[0]
    old = it["price_nis"]
    if case == "small_pct":
        _set_catalog(it, old - max(10, int(old * 0.04)))  # under 5%, though at least 10
        old_pct_ok = old * 0.04 < 5 * old / 100
        assert old_pct_ok
    elif case == "small_nis":
        db = _db()
        db.execute("UPDATE registry_items SET price_nis=100 WHERE id=?", (it["id"],))
        db.commit()
        db.close()
        _set_catalog(it, 92)  # 8% but only 8 shekels
    elif case == "old_check":
        _set_catalog(it, old - 100, checked=OLD)
    elif case == "rise":
        _set_catalog(it, old + 100)
    else:
        _set_catalog(it, old - 100, status="estimate")
    html = _page(client, reg)
    assert "Lower now" not in html and "Price dropped first" not in html


def test_no_catalog_id_unchanged(client, reg5):
    reg, items = reg5
    it = items[0]
    _set_catalog(it, it["price_nis"] - 100)
    db = _db()
    db.execute("UPDATE registry_items SET catalog_id=NULL WHERE id=?", (it["id"],))
    db.commit()
    db.close()
    assert "Lower now" not in _page(client, reg)


def test_sort_option_only_when_relevant(client, reg5):
    reg, items = reg5
    assert "Price dropped first" not in _page(client, reg)
    _set_catalog(items[2], items[2]["price_nis"] - 100)
    assert 'value="drop"' in _page(client, reg) and "Price dropped first" in _page(client, reg)
    assert "מחיר שירד קודם" in _page(client, reg, "he")


def test_use_new_price_updates_only_that_item(client, app_module, reg5):
    reg, items = reg5
    a, b = items[0], items[1]
    new_a, new_b = a["price_nis"] - 100, b["price_nis"] - 100
    _set_catalog(a, new_a)
    _set_catalog(b, new_b)
    page = client.get("/registry/items?lang=en").get_data(as_text=True)
    assert "Use the new price" in page
    # no token: refused, nothing changes
    r = client.post(f"/registry/items/{a['id']}/update", data={"use_catalog_price": "1"})
    assert r.status_code == 400
    r = client.post(f"/registry/items/{a['id']}/update", data={
        "csrf_token": get_csrf(page), "use_catalog_price": "1", "price_nis": "1"})
    assert r.status_code == 302
    db = _db()
    got = {r["id"]: r["price_nis"] for r in db.execute("SELECT id, price_nis FROM registry_items")}
    db.close()
    assert got[a["id"]] == new_a and got[b["id"]] == b["price_nis"]
    assert "Lower now" not in _card(_page(client, reg), a)  # now the shown price is the couple's own


def test_use_new_price_refused_for_someone_elses_registry(client, app_module, reg5):
    reg, items = reg5
    it = items[0]
    _set_catalog(it, it["price_nis"] - 100)
    other = app_module.app.test_client()
    signup(other, email="x@y.com", name="Other")
    other.post("/registry/new", data=dict(csrf_token=get_csrf(other.get("/registry/new").get_data(as_text=True)),
                                          title="Other", couple_names="A & B", event_type="wedding",
                                          visibility="public"), follow_redirects=True)
    tok = get_csrf(other.get("/registry/items").get_data(as_text=True))
    r = other.post(f"/registry/items/{it['id']}/update", data={"csrf_token": tok, "use_catalog_price": "1"})
    assert r.status_code == 404
    db = _db()
    assert db.execute("SELECT price_nis FROM registry_items WHERE id=?", (it["id"],)).fetchone()[0] == it["price_nis"]
    anon = app_module.app.test_client()
    assert anon.post(f"/registry/items/{it['id']}/update", data={"use_catalog_price": "1"}).status_code in (302, 400)
