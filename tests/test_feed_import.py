# -*- coding: utf-8 -*-
"""ob_feed + manage.py import-feed. NO network: feeds are small fixture files written here."""
import json
import shutil
import sys
from xml.sax.saxutils import escape

import pytest

import ob_feed
from conftest import BASE
from test_check_prices import OLD, TODAY, env, mk, row  # noqa: F401

GNS = 'xmlns:g="http://base.google.com/ns/1.0"'


def rss(*items):
    return ('<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" %s><channel><title>x</title>%s</channel></rss>'
            % (GNS, "".join("<item>%s</item>" % i for i in items)))


def it(id_, title, link, price="100.00 ILS", avail="in stock", sale=None, brand="Tefal", extra=""):
    title, brand = escape(title), escape(brand)
    return ("<g:id>%s</g:id><title>%s</title><link>%s</link><g:image_link>https://img.example/%s.jpg</g:image_link>"
            "<g:price>%s</g:price>%s<g:availability>%s</g:availability><g:brand>%s</g:brand><g:gtin>729%s</g:gtin>%s"
            % (id_, title, link, id_, price, "<g:sale_price>%s</g:sale_price>" % sale if sale else "", avail, brand, id_, extra))


def write(tmp_path, text, name="feed.xml", enc="utf-8"):
    p = tmp_path / name
    p.write_bytes(text.encode(enc))
    return str(p)


def by_id(prods):
    return {p["id"]: p for p in prods}


# ---------------------------------------------------------------- parsing
def test_parse_rss(tmp_path):
    f = write(tmp_path, rss(
        it("1", "Tefal frying pan", "https://shop.example/p/1", "349.90 ILS", "in stock", sale="299.00 ILS"),
        it("2", "Pot", "https://shop.example/p/2", "₪1,299.90", "out_of_stock"),
        it("3", "Kettle", "https://shop.example/p/3", "349.9", "preorder"),
        it("4", "Dollar thing", "https://shop.example/p/4", "19.99 USD", "backorder"),
        it("5", "Plain", "https://shop.example/p/5", "99,50 ILS", "out of stock")))
    p = by_id(ob_feed.parse_feed(f))
    assert p["1"] == {"id": "1", "title": "Tefal frying pan", "link": "https://shop.example/p/1",
                      "image": "https://img.example/1.jpg", "price": 350, "sale_price": 299, "currency": "ILS",
                      "stock": "in_stock", "brand": "Tefal", "gtin": "7291"}
    assert p["2"]["price"] == 1300 and p["2"]["stock"] == "out_of_stock"
    assert p["3"]["price"] == 350
    assert p["3"]["stock"] is None and p["4"]["stock"] is None
    assert p["4"]["price"] is None and p["4"]["currency"] == "USD"
    assert p["5"]["price"] == 100 and p["5"]["stock"] == "out_of_stock"


def test_parse_atom_and_g_title(tmp_path):
    atom = ('<feed xmlns="http://www.w3.org/2005/Atom" %s><entry><g:id>7</g:id><g:title>Atom pan</g:title>'
            '<link href="https://shop.example/p/7"/><g:price>80 ILS</g:price><g:availability>in_stock</g:availability>'
            '<g:image_link>https://i/7.jpg</g:image_link></entry></feed>' % GNS)
    p = ob_feed.parse_feed(write(tmp_path, atom))
    assert len(p) == 1 and p[0]["title"] == "Atom pan" and p[0]["link"] == "https://shop.example/p/7"
    assert p[0]["price"] == 80 and p[0]["stock"] == "in_stock" and p[0]["image"] == "https://i/7.jpg"


@pytest.mark.parametrize("prefix", ["g:", ""])
def test_parse_csv_with_and_without_prefix(tmp_path, prefix):
    cols = ["id", "title", "link", "image_link", "price", "sale_price", "availability", "brand", "gtin"]
    head = ",".join((prefix + c) if c not in ("title", "link") else c for c in cols)
    text = head + "\n" + '1,"Pan, big",https://shop.example/p/1,https://i/1.jpg,349.90 ILS,300 ILS,in stock,Tefal,729\n'
    p = ob_feed.parse_feed(write(tmp_path, "﻿" + text, "feed.csv", "utf-8"))
    assert p[0]["title"] == "Pan, big" and p[0]["price"] == 350 and p[0]["sale_price"] == 300
    assert p[0]["stock"] == "in_stock" and p[0]["image"] == "https://i/1.jpg" and p[0]["gtin"] == "729"


def test_parse_tsv(tmp_path):
    text = "id\ttitle\tlink\tprice\tavailability\n1\tPan\thttps://shop.example/p/1\t₪50\tout of stock\n"
    p = ob_feed.parse_feed(write(tmp_path, text, "feed.tsv"))
    assert p[0]["price"] == 50 and p[0]["stock"] == "out_of_stock"


@pytest.mark.parametrize("decl", ["<!DOCTYPE foo [<!ENTITY x 'y'>]>", "<!ENTITY a 'b'>", "<!doctype foo>"])
def test_doctype_entity_refused(tmp_path, decl):
    f = write(tmp_path, '<?xml version="1.0"?>' + decl + rss(it("1", "Pan", "https://s/p/1")))
    with pytest.raises(ob_feed.FeedError):
        ob_feed.parse_feed(f)


def test_size_cap(tmp_path, monkeypatch):
    f = write(tmp_path, rss(it("1", "Pan", "https://s/p/1")))
    monkeypatch.setattr(ob_feed, "MAX_BYTES", 10)
    with pytest.raises(ob_feed.FeedError):
        ob_feed.parse_feed(f)


# ---------------------------------------------------------------- matching
def test_url_normalisation():
    assert ob_feed.norm_url("https://WWW.Shop.Example/P/1/?utm=1#x") == ob_feed.norm_url("http://shop.example/p/1")
    assert ob_feed.norm_url("") == ""


def feed_for(tmp_path, *items):
    return ob_feed.parse_feed(write(tmp_path, rss(*items)))


def test_every_status(env, tmp_path):
    m, db, fake = env
    same, us = mk(db, "Tefal frying pan", host="shop.example", price=100)
    chg, uc = mk(db, "Tefal frying pan b", host="shop.example", price=100)
    oos, uo = mk(db, "Tefal frying pan c", host="shop.example", price=100)
    back, ub = mk(db, "Tefal frying pan d", host="shop.example", price=100)
    db.execute("UPDATE catalog_items SET availability='unavailable' WHERE id=?", (back,))
    nop, un = mk(db, "Tefal frying pan e", host="shop.example", price=100)
    mis, um = mk(db, "Tefal frying pan f", host="shop.example", price=100)
    gone, ug = mk(db, "Tefal frying pan g", host="shop.example", price=100)
    other, uother = mk(db, "Tefal frying pan h", host="other.example", price=100)
    prods = feed_for(
        tmp_path,
        it("1", "Tefal frying pan", us.replace("https://", "https://www.") + "/?utm=2"),   # normalised match
        it("2", "Tefal frying pan b", uc, "119.60 ILS"),
        it("3", "Tefal frying pan c", uo, "100 ILS", "out of stock"),
        it("4", "Tefal frying pan d", ub, "110 ILS", "in stock"),
        it("5", "Tefal frying pan e", un, "10 USD"),
        it("6", "Zzz Qqq kettle", um, brand="Zzz"))
    rows = ob_feed.match(db, prods, "www.shop.example")
    st = {r["item"]["id"]: r["status"] for r in rows}
    assert st == {same: "same", chg: "changed", oos: "out of stock", back: "back in stock",
                  nop: "no price", mis: "mismatch", gone: "not in feed"}
    assert other not in st
    new = {r["item"]["id"]: r["new"] for r in rows}
    assert new[chg] == 120 and new[back] == 110
    logged = {x["item_id"]: x["status"] for x in db.execute("SELECT * FROM price_checks")}
    assert gone not in logged and logged[chg] == "changed" and len(logged) == 6


def test_id_fallback(env, tmp_path):
    m, db, fake = env
    i, u = mk(db, "Tefal frying pan", host="shop.example")
    db.execute("UPDATE catalog_items SET url=? WHERE id=?", ("https://shop.example/he/item/445566", i))
    prods = feed_for(tmp_path, it("1", "Tefal frying pan", "https://www.shop.example/en/product.php?pid=445566"))
    rows = ob_feed.match(db, prods, "shop.example", log=False)
    assert rows[0]["status"] == "same"
    # ambiguous id (two feed products) -> not matched
    prods = feed_for(tmp_path, it("1", "Tefal frying pan", "https://shop.example/a/445566"),
                     it("2", "Tefal frying pan", "https://shop.example/b/445566"))
    assert ob_feed.match(db, prods, "shop.example", log=False)[0]["status"] == "not in feed"


# ---------------------------------------------------------------- apply
def test_apply_price_and_availability(env, tmp_path):
    m, db, fake = env
    chg, uc = mk(db, "Tefal frying pan", host="shop.example", price=100, seed_key="k1")
    oos, uo = mk(db, "Tefal frying pan c", host="shop.example", price=100, seed_key="k2")
    back, ub = mk(db, "Tefal frying pan d", host="shop.example", price=100)
    db.execute("UPDATE catalog_items SET availability='unavailable' WHERE id=?", (back,))
    prods = feed_for(tmp_path, it("1", "Tefal frying pan", uc, "130 ILS", sale="99 ILS"),
                     it("2", "Tefal frying pan c", uo, "100 ILS", "out of stock"),
                     it("3", "Tefal frying pan d", ub, "105 ILS"))
    rows = ob_feed.match(db, prods, "shop.example")
    counts, seed = ob_feed.apply(db, rows, "www.shop.example")
    assert counts["applied"] == 3
    c, o, b = row(db, chg), row(db, oos), row(db, back)
    assert c["price_nis"] == 130 and c["price_status"] == "verified" and c["price_checked_at"] == TODAY
    assert c["price_source"].startswith("product feed from shop.example, " + TODAY) and "sale price" in c["price_source"]
    assert o["availability"] == "unavailable" and o["price_nis"] == 100 and "product feed from" in o["price_source"]
    assert b["availability"] == "in_stock" and b["price_nis"] == 105
    assert dict(seed)["k1"]["price_nis"] == 130 and dict(seed)["k1"]["price_source"] == c["price_source"]
    # a second apply of the same rows does nothing
    assert ob_feed.apply(db, rows, "shop.example")[0]["applied"] == 0


# ---------------------------------------------------------------- candidates
def test_candidates_and_skip_list(env, tmp_path):
    m, db, fake = env
    i, u = mk(db, "Tefal frying pan", host="shop.example")
    prods = feed_for(
        tmp_path,
        it("1", "Tefal frying pan", u + "?x=1"), it("2", "Nice cake stand", "https://shop.example/p/902"),
        it("3", "Samsung 55 TV", "https://shop.example/p/903"), it("4", "טלוויזיה חכמה", "https://shop.example/p/904"),
        it("5", "Galaxy Tablet", "https://shop.example/p/905"), it("6", "PlayStation 5 console", "https://shop.example/p/906"),
        it("7", "Smart speaker", "https://shop.example/p/907"), it("8", "Retro radio", "https://shop.example/p/908"),
        it("9", "27 inch monitor", "https://shop.example/p/909"), it("10", "Safe deposit box", "https://shop.example/p/910"),
        it("11", "ערכת בטיחות", "https://shop.example/p/911"), it("12", "Secure lock", "https://shop.example/p/912"),
        it("13", "Safety gate", "https://shop.example/p/913"), it("14", "Challah board", "https://shop.example/p/914"))
    got = [p["id"] for p in ob_feed.candidates(prods, db)]
    assert got == ["2", "14"]
    out = tmp_path / "c.csv"
    ob_feed.write_candidates_csv(str(out), ob_feed.candidates(prods, db))
    raw = out.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf") and b"title,brand,price,sale_price,stock,link,image" in raw


# ---------------------------------------------------------------- CLI
def run_cli(*argv):
    sys.modules.pop("manage", None)
    import manage
    sys.argv = ["manage.py", "import-feed", *argv]
    with pytest.raises(SystemExit) as e:
        manage.main()
    return e.value.code


def test_cli_dry_run_apply_seed_and_candidates(env, tmp_path, monkeypatch, capsys):
    m, db, fake = env
    seed_copy = tmp_path / "seed_catalog.json"
    shutil.copy(BASE / "seed_catalog.json", seed_copy)
    original = seed_copy.read_bytes()
    target = next(x for x in json.loads(original.decode("utf-8"))["items"] if x["seed_key"])
    i, u = mk(db, target["name"], host="shop.example", price=target["price_nis"], seed_key=target["seed_key"],
              brand=target.get("brand") or "")
    feed = write(tmp_path, rss(it("1", target["name"], u, "%d ILS" % (target["price_nis"] + 25), brand=target.get("brand") or "x"),
                               it("2", "Other thing", "https://shop.example/p/777")))
    cand = tmp_path / "cand.csv"
    before = dict(row(db, i))
    assert run_cli(feed, "--store-host", "shop.example", "--candidates", str(cand)) in (0, None)
    out = capsys.readouterr().out
    assert "1 changed" in out and "Dry run" in out and cand.read_bytes().startswith(b"\xef\xbb\xbf")
    assert dict(row(db, i)) == before and seed_copy.read_bytes() == original
    assert run_cli(feed, "--store-host", "shop.example", "--write-seed") == 2
    assert run_cli(feed, "--store-host", "shop.example", "--apply", "--write-seed", "--seed-file", str(seed_copy)) in (0, None)
    assert row(db, i)["price_nis"] == target["price_nis"] + 25
    new = seed_copy.read_bytes()
    assert new != original and b"\r\n" in new and new.count(b"\n") == new.count(b"\r\n")
    got = {x["seed_key"]: x for x in json.loads(new.decode("utf-8"))["items"]}
    assert got[target["seed_key"]]["price_nis"] == target["price_nis"] + 25
    assert "product feed from shop.example" in got[target["seed_key"]]["price_source"]


def test_cli_refuses_bad_feed(env, tmp_path, capsys):
    f = write(tmp_path, '<!DOCTYPE x><rss/>')
    assert run_cli(f, "--store-host", "shop.example") == 1
    assert "DOCTYPE" in capsys.readouterr().err
