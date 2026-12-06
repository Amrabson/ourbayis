# -*- coding: utf-8 -*-
"""Price checker reads stock too (2026-12-08). NO network: lookup is faked or given an opener."""
import json
import shutil

import pytest

import ob_linkinfo as li
from conftest import BASE
from test_check_prices import TODAY, env, mk, page, row, run_cli, statuses  # noqa: F401
from test_linkinfo import res_public


def ld(avail):
    offers = json.dumps(avail) if not isinstance(avail, str) else json.dumps({"@type": "Offer", "price": "10", "availability": avail})
    if not isinstance(avail, str):
        offers = json.dumps(avail)
    return ('<html><head><script type="application/ld+json">{"@type":"Product","name":"Pan","offers":%s}'
            '</script></head></html>' % offers)


def meta(prop, val):
    return '<html><head><meta property="og:title" content="Pan"><meta property="%s" content="%s"></head></html>' % (prop, val)


def stock_of(html):
    def op(url, host, ip, headers, deadline):
        return 200, {"content-type": "text/html"}, html.encode("utf-8")
    return li.lookup("https://shop.example.com/p/1", resolver=res_public, opener=op)["stock"]


@pytest.mark.parametrize("avail,want", [
    ("https://schema.org/InStock", "in_stock"), ("InStock", "in_stock"),
    ("http://schema.org/LimitedAvailability", "in_stock"), ("OnlineOnly", "in_stock"), ("InStoreOnly", "in_stock"),
    ("https://schema.org/OutOfStock", "out_of_stock"), ("SoldOut", "out_of_stock"), ("Discontinued", "out_of_stock"),
    ("https://schema.org/PreOrder", None), ("BackOrder", None), ("Weird", None), ("", None),
])
def test_jsonld_availability(avail, want):
    assert stock_of(ld(avail)) == want


def test_jsonld_several_offers_in_stock_wins():
    both = {"@type": "AggregateOffer", "offers": [{"availability": "OutOfStock", "price": "5"},
                                                  {"availability": "https://schema.org/InStock", "price": "6"}]}
    assert stock_of(ld(both)) == "in_stock"
    assert stock_of(ld([{"availability": "OutOfStock"}, {"availability": "PreOrder"}])) == "out_of_stock"


@pytest.mark.parametrize("prop,val,want", [
    ("product:availability", "in stock", "in_stock"), ("og:availability", "instock", "in_stock"),
    ("product:availability", "out of stock", "out_of_stock"), ("og:availability", "OOS", "out_of_stock"),
    ("product:availability", "outofstock", "out_of_stock"), ("product:availability", "preorder", None),
])
def test_meta_availability(prop, val, want):
    assert stock_of(meta(prop, val)) == want


def test_no_guessing_from_text_and_failure_default():
    assert stock_of("<html><head><title>Pan</title></head><body>Sold out! out of stock</body></html>") is None
    r = li.lookup("not a url")
    assert r["ok"] is False and r["stock"] is None


# ---------------------------------------------------------------- classify / apply
def set_avail(db, i, v):
    db.execute("UPDATE catalog_items SET availability=? WHERE id=?", (v, i))


def test_classify_out_and_back(env):
    m, db, fake = env
    a, ua = mk(db, "Tefal frying pan 28cm")
    b, ub = mk(db, "Tefal frying pan 24cm")
    c, uc = mk(db, "Tefal frying pan 20cm")
    set_avail(db, b, "unavailable")
    set_avail(db, c, "unavailable")
    fake.results = {ua: dict(page(price=None), stock="out_of_stock"),
                    ub: dict(page(price=120), stock="in_stock"),
                    uc: dict(page(price=None), stock="in_stock")}
    res = m.ob_pricecheck.run(db, delay=2)
    st = statuses(res)
    assert st[a] == "out of stock" and st[b] == "back in stock" and st[c] == "no price"
    back = next(r for r in res["rows"] if r["item"]["id"] == b)
    assert "100 -> 120" in back["detail"] and back["new"] == 120
    stored = db.execute("SELECT stock FROM price_checks WHERE item_id=?", (a,)).fetchone()[0]
    assert stored == "out_of_stock"
    assert "out of stock" in m.ob_pricecheck.STATUSES and "back in stock" in m.ob_pricecheck.STATUSES
    assert m.ob_pricecheck.last_run_summary(db)["out_of_stock"] == 1


def test_apply_out_and_back(env):
    m, db, fake = env
    a, ua = mk(db, "Tefal frying pan 28cm", price=100)
    b, ub = mk(db, "Tefal frying pan 24cm", price=100)
    set_avail(db, b, "unavailable")
    fake.results = {ua: dict(page(price=None), stock="out_of_stock"), ub: dict(page(price=130), stock="in_stock")}
    res = m.ob_pricecheck.run(db, delay=2)
    ids = [r["check_id"] for r in res["rows"]]
    counts, seed = m.ob_pricecheck.apply_rows(db, ids)
    assert counts["applied"] == 2
    ra, rb = row(db, a), row(db, b)
    assert ra["availability"] == "unavailable" and ra["price_nis"] == 100
    assert "out of stock" in ra["price_source"] and TODAY in ra["price_source"]
    assert rb["availability"] == "in_stock" and rb["price_nis"] == 130
    assert rb["price_status"] == "verified" and rb["price_checked_at"] == TODAY


def test_mismatch_and_failed_never_change_stock(env):
    m, db, fake = env
    a, ua = mk(db, "Tefal frying pan 28cm")
    b, ub = mk(db, "Tefal frying pan 24cm")
    set_avail(db, b, "unavailable")
    fake.results = {ua: dict(page(name="Completely unrelated sofa", price=100), stock="out_of_stock"),
                    ub: dict(page(name="Zzz qqq", price=100), stock="in_stock")}
    res = m.ob_pricecheck.run(db, delay=2)
    assert statuses(res) == {a: "mismatch", b: "mismatch"}
    m.ob_pricecheck.apply_rows(db, [r["check_id"] for r in res["rows"]])
    assert row(db, a)["availability"] != "unavailable" and row(db, b)["availability"] == "unavailable"


def test_out_of_stock_item_already_unavailable_is_plain_price_status(env):
    m, db, fake = env
    a, ua = mk(db, "Tefal frying pan 28cm")
    set_avail(db, a, "unavailable")
    fake.results = {ua: dict(page(price=100), stock="out_of_stock")}
    assert statuses(m.ob_pricecheck.run(db, delay=2))[a] == "same"


def test_seed_patch_writes_availability_and_keeps_crlf(env, monkeypatch, tmp_path):
    m, db, fake = env
    seed_copy = tmp_path / "seed_catalog.json"
    shutil.copy(BASE / "seed_catalog.json", seed_copy)
    original = seed_copy.read_bytes()
    target = next(x for x in json.loads(original.decode("utf-8"))["items"]
                  if x["seed_key"] and x.get("availability") != "unavailable")
    t_i, tu = mk(db, target["name"], price=target["price_nis"], seed_key=target["seed_key"])
    fake.results = {tu: dict(page(name=target["name"], price=None), stock="out_of_stock")}
    run_cli(m, monkeypatch, "--apply", "--write-seed", "--seed-file", str(seed_copy))
    new = seed_copy.read_bytes()
    assert b"\r\n" in new and new.count(b"\n") == new.count(b"\r\n")
    got = {x["seed_key"]: x for x in json.loads(new.decode("utf-8"))["items"]}
    g = got[target["seed_key"]]
    assert g["availability"] == "unavailable" and "out of stock" in g["price_source"]
    assert g["price_nis"] == target["price_nis"]


def test_migration_adds_stock_column(env):
    m, db, fake = env
    assert any(r[1] == "stock" for r in db.execute("PRAGMA table_info(price_checks)"))


# ------------------------------------------------------------------ 2026-12-07: sets priced per piece
def test_price_check_understands_sets_priced_per_piece():
    import ob_pricecheck as P
    mk = lambda name, price: {"name": name, "name_he": "", "model": "", "model_he": "", "brand": "", "price_nis": price, "image": "",
                           "availability": "in_stock"}  # noqa: E731
    page = lambda price: {"ok": True, "name": "bentchers set", "price": price, "currency": "ILS"}  # noqa: E731
    st, new, detail = P.classify(mk("Bentchers — set of 20", 160), dict(page(8), name="Bentchers"))
    assert (st, new) == ("same", 160) and "one piece" in detail
    st, new, _ = P.classify(mk("Bentchers — set of 20", 160), dict(page(9), name="Bentchers"))
    assert (st, new) == ("changed", 180)
    assert P.pack_count(mk("Kiddush cups for guests (6)", 102)) == 6
    assert P.pack_count(mk("Mattress protector — quilted cotton", 164)) == 1
    st, new, _ = P.classify(mk("Mattress protector — quilted cotton", 164), dict(page(205), name="Mattress protector"))
    assert (st, new) == ("changed", 205)
