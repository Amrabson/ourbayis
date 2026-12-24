# -*- coding: utf-8 -*-
"""v11 (2026-12-24): swap a gift for another model, what's left to buy, out-of-stock gifts on the dashboard, the ready
lists on an empty registry, the product page's facts."""
import os
import re
import sqlite3

import pytest

from conftest import create_registry, get_csrf, signup


def _db():
    con = sqlite3.connect(os.environ["OB_DB_PATH"])
    con.row_factory = sqlite3.Row
    return con


def _one(sql, *a):
    with _db() as d:
        return d.execute(sql, a).fetchone()


def _run(sql, *a):
    with _db() as d:
        d.execute(sql, a)


def _models(n=3):
    """`n` buyable catalog rows of one option group."""
    with _db() as d:
        for (grp,) in d.execute("SELECT option_group FROM catalog_items WHERE active=1 AND option_group != '' AND url != ''"
                                " AND price_nis > 0 GROUP BY option_group HAVING COUNT(*) >= ? ORDER BY 1", (n,)).fetchall():
            rows = d.execute("SELECT * FROM catalog_items WHERE active=1 AND option_group=? AND url != '' AND"
                             " COALESCE(availability, '') != 'unavailable' ORDER BY id", (grp,)).fetchall()
            if len(rows) >= n:
                return rows[:n]


def _post(client, path, page="/dashboard", **data):
    tok = get_csrf(client.get(page).get_data(as_text=True))
    return client.post(path, data=dict(csrf_token=tok, **data))


@pytest.fixture
def couple(client):
    signup(client)
    create_registry(client)
    models = _models()
    _post(client, "/registry/items/add", catalog_id=models[0]["id"])
    item = _one("SELECT * FROM registry_items")
    _run("UPDATE registry_items SET qty_wanted=2, priority=1, position=4, note='for the porch', variant='white' WHERE id=?", item["id"])
    return client, item["id"], models


def _reserve(app, item_id, qty=1):
    slug = _one("SELECT slug FROM registries")["slug"]
    guest = app.test_client()
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    return guest.post(f"/r/{slug}/claim/{item_id}", data=dict(csrf_token=get_csrf(page), guest_name="Aunt Rivka",
                                                             kind="buy", qty=qty))


def test_swap_keeps_the_couples_own_settings(couple):
    client, iid, m = couple
    page = client.get(f"/registry/items/{iid}/swap?lang=en").get_data(as_text=True)
    assert m[1]["name"].split("—")[0].strip() in page.replace("&amp;", "&") and "Use this one" in page
    r = _post(client, f"/registry/items/{iid}/swap", catalog_id=m[1]["id"])
    new = _one("SELECT * FROM registry_items WHERE archived=0")
    assert r.status_code == 302 and r.headers["Location"].endswith(f"#item-{new['id']}")
    assert (new["catalog_id"], new["name"], new["url"], new["price_nis"]) == (m[1]["id"], m[1]["name"], m[1]["url"], m[1]["price_nis"])
    assert (new["qty_wanted"], new["priority"], new["position"], new["note"], new["variant"]) == (2, 1, 4, "for the porch", "white")
    assert _one("SELECT COUNT(*) FROM registry_items WHERE archived=0")[0] == 1


def test_no_swap_once_a_guest_reserved_it(app, couple):
    client, iid, m = couple
    assert _reserve(app, iid).status_code == 302
    page = client.get(f"/registry/items/{iid}/swap?lang=en").get_data(as_text=True)
    assert "Use this one" not in page and "already reserved or given" in page
    _post(client, f"/registry/items/{iid}/swap", catalog_id=m[1]["id"])      # an old page, still open
    row = _one("SELECT * FROM registry_items WHERE id=?", iid)
    assert row["archived"] == 0 and row["catalog_id"] == m[0]["id"]


def test_a_cancelled_reservation_keeps_its_gift_name(app, couple):
    client, iid, m = couple
    _reserve(app, iid)
    _run("UPDATE claims SET status='cancelled'")
    _post(client, f"/registry/items/{iid}/swap", catalog_id=m[1]["id"])
    assert _one("SELECT ri.name FROM claims c JOIN registry_items ri ON ri.id=c.item_id")["name"] == m[0]["name"]
    assert _one("SELECT archived FROM registry_items WHERE id=?", iid)["archived"] == 1     # kept, not swept after an hour


def test_swap_only_to_a_model_of_the_same_thing(couple):
    client, iid, m = couple
    other = _one("SELECT id FROM catalog_items WHERE active=1 AND url != '' AND option_group != ? LIMIT 1", m[0]["option_group"])["id"]
    for bad in (other, m[0]["id"], "", "x"):
        _post(client, f"/registry/items/{iid}/swap", catalog_id=bad)
    assert _one("SELECT catalog_id FROM registry_items WHERE archived=0")["catalog_id"] == m[0]["id"]


def test_someone_elses_gift_cannot_be_swapped_or_bought(app, couple):
    _client, iid, m = couple
    other = app.test_client()
    signup(other, email="other@b.com")
    create_registry(other, couple="Leah & Moshe")
    assert other.get(f"/registry/items/{iid}/swap").status_code == 404
    assert _post(other, f"/registry/items/{iid}/swap", catalog_id=m[1]["id"]).status_code == 404
    assert _post(other, f"/registry/items/{iid}/bought").status_code == 404
    assert app.test_client().get("/registry/left").status_code == 302


@pytest.mark.parametrize("lang,title", [("en", "What&#39;s left to buy"), ("he", "מה נשאר לקנות")])
def test_whats_left_counts_only_what_nobody_gave(app, couple, lang, title):
    client, iid, m = couple
    _reserve(app, iid)
    page = client.get(f"/registry/left?lang={lang}").get_data(as_text=True)
    price = "₪{:,}".format(m[0]["price_nis"])
    assert title in page and (f"/go/i/{iid}" in page or m[0]["url"] in page)
    assert f'<p class="left-cost bdi">{price}</p>' in page          # one of the two is still open
    _reserve(app, iid)
    assert "left-store" not in client.get("/registry/left").get_data(as_text=True)


def test_bought_ourselves_takes_the_open_ones_off(app, couple):
    client, iid, _m = couple
    _reserve(app, iid)
    _post(client, f"/registry/items/{iid}/bought")
    row = _one("SELECT * FROM registry_items WHERE id=?", iid)
    assert (row["archived"], row["qty_wanted"]) == (0, 1)            # the guest's one stays
    assert _one("SELECT status FROM claims")["status"] == "reserved"


def test_bought_ourselves_can_be_put_back(couple):
    client, iid, _m = couple
    _post(client, f"/registry/items/{iid}/bought")
    _run("UPDATE registry_items SET removed_at='2020-01-01 00:00:00'")
    page = client.get("/registry/items?lang=en").get_data(as_text=True)
    assert "Removed gifts (1)" in page                               # not deleted after an hour like a plain removal
    _post(client, f"/registry/items/{iid}/restore")
    assert _one("SELECT archived FROM registry_items WHERE id=?", iid)["archived"] == 0


def test_a_chipped_in_gift_costs_only_the_rest(app_module, app, couple):
    client, iid, _m = couple
    _run("UPDATE registry_items SET qty_wanted=1, chip_in=1, price_nis=500 WHERE id=?", iid)
    _run("INSERT INTO claims (registry_id, item_id, guest_name, qty, kind, status, amount_minor, currency)"
         " VALUES (1, ?, 'Bubby', 0, 'chip', 'received', 12050, 'ILS')", iid)
    with app.test_request_context("/"):
        rows = [r for grp in app_module.gifts_left(app_module.get_db(), _one("SELECT * FROM registries")) for r in grp["rows"]]
    assert [r["cost"] for r in rows] == [380]                         # 379.50, rounded up
    assert "Use this one" not in client.get(f"/registry/items/{iid}/swap?lang=en").get_data(as_text=True)


def test_out_of_stock_shows_on_the_dashboard(app_module, app, couple):
    client, iid, m = couple
    assert "dash-soldout" not in client.get("/dashboard").get_data(as_text=True)
    _run("UPDATE catalog_items SET availability='unavailable' WHERE id=?", m[0]["id"])
    page = client.get("/dashboard?lang=en").get_data(as_text=True)
    assert "Out of stock at the store" in page and f"/registry/items/{iid}/swap" in page
    with app.test_request_context("/"):
        reg, db = _one("SELECT * FROM registries"), app_module.get_db()
        assert app_module.digest_lines(db, reg, "en", "2999-01-01")[0] == []     # never a reason to write by itself
        _reserve(app, iid)
        assert any("out of stock" in line for line in app_module.digest_lines(db, reg, "en", "2000-01-01")[0])
    _run("UPDATE registry_items SET overrides='url' WHERE id=?", iid)            # their own store link: not ours to judge
    assert "dash-soldout" not in client.get("/dashboard").get_data(as_text=True)


def test_an_empty_registry_starts_with_the_ready_lists(client):
    signup(client)
    create_registry(client)
    page = client.get("/registry/items?lang=en").get_data(as_text=True)
    assert "Start with a ready list" in page and "#pack-first_week" in page and "#pack-baby" not in page
    starter = client.get("/registry/items/starter").get_data(as_text=True)
    for anchor in re.findall(r"#(pack-[a-z_]+)", page):
        assert f'id="{anchor}"' in starter
    dash = client.get("/dashboard?lang=en").get_data(as_text=True)
    assert "dash-plan" not in dash and "Start with a ready list" in dash and dash.count('id="packs-h"') == 1
    _post(client, "/registry/items/add", catalog_id=_models()[0]["id"])
    for page in ("/registry/items", "/dashboard"):
        assert "packs-h" not in client.get(page).get_data(as_text=True)


def test_no_well_done_for_thank_yous_nobody_could_write(app, couple):
    client, iid, _m = couple
    _run("UPDATE registries SET event_date='2020-01-01'")
    _reserve(app, iid)
    page = client.get("/dashboard?lang=en").get_data(as_text=True)
    assert "What&#39;s left to buy" in page and "has had its thank-you" not in page


def test_product_page_facts(client):
    row = _one("SELECT * FROM catalog_items WHERE active=1 AND brand != '' AND store != '' AND model != '' AND image != ''"
               " AND price_status='verified' LIMIT 1")
    found = client.get("/catalog?q=" + row["brand"]).get_data(as_text=True)
    link = re.search(r'href="(/catalog/[a-z0-9-]+)"', found).group(1)
    for lang, brand in (("en", "Brand"), ("he", "מותג")):
        page = client.get(f"{link}?lang={lang}").get_data(as_text=True)
        assert f"<dt>{brand}</dt>" in page and page.count("item-know-h\"") >= 1
        assert "item_facts" not in page and "Delivery: " not in page.split('class="item-facts"')[1].split("</dl>")[0]


def test_a_fund_is_not_something_to_buy(app, client):
    """"Sefarim fund" is money toward something: on a shopping list with "We bought it" beside it, it made no sense. A gift
    of their own with no link stays on the list, also when guests can chip in on it."""
    signup(client)
    create_registry(client)
    _run("UPDATE registries SET paypal_url='https://paypal.me/dinayossi'")
    _post(client, "/registry/items/fund", page="/registry/items", name="Sefarim fund", goal="3000")
    assert "Sefarim fund" not in client.get("/registry/left?lang=en").get_data(as_text=True)
    _post(client, "/registry/items/add", page="/registry/items", name="Couch from the carpenter", price_nis="4000")
    _run("UPDATE registry_items SET chip_in=1")
    page = client.get("/registry/left?lang=en").get_data(as_text=True)
    assert "Couch from the carpenter" in page and "Sefarim fund" not in page and "1 of 1 gifts still open" in page
    _run("UPDATE registries SET event_date=date('now', '-3 days')")
    assert "1 gift is still open." in client.get("/dashboard?lang=en").get_data(as_text=True)
