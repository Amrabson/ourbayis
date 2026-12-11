# -*- coding: utf-8 -*-
"""Paste your list (SPEC_PASTE_LIST.md, 2026-12-11): parser, matcher and the paste -> review -> confirm flow."""
import os
import re
import sqlite3

import pytest

from conftest import create_registry, get_csrf, signup


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


@pytest.fixture
def om(app_module):
    import ob_match
    return ob_match


@pytest.fixture
def catalog(app_module):
    return _db().execute("SELECT * FROM catalog_items WHERE active=1").fetchall()


def _best(om, catalog, line):
    res = om.match(line, catalog)
    return next((r for r in catalog if res["best"] and r["id"] == res["best"]["id"]), None)


# ------------------------------------------------------------------ parser
def test_parser_bullets_numbers_and_punctuation(om):
    out = om.parse_lines("1. plata\n- meicham.\n• becher;\n* mixer!\n\n  \nx\n")
    assert [o["text"] for o in out] == ["plata", "meicham", "becher", "mixer"]
    assert all(o["qty"] == 1 for o in out)


@pytest.mark.parametrize("line,text,qty", [
    ("2x plata", "plata", 2), ("plata x2", "plata", 2), ("plata ×3", "plata", 3), ("2 × mixer", "mixer", 2),
    ("(4) towels", "towels", 4), ("towels (4)", "towels", 4), ("2 sets of sheets", "sets of sheets", 2),
    ("sheets 160x200", "sheets 160x200", 1), ("30 pillows", "pillows", 10), ("3 xylophones", "xylophones", 3),
    ("מגבות x2", "מגבות", 2), ("160x200 sheets", "160x200 sheets", 1),
])
def test_parser_quantities(om, line, text, qty):
    assert om.parse_lines(line) == [{"text": text, "qty": qty}]


def test_parser_comma_split_only_when_pieces_are_short(om):
    assert [o["text"] for o in om.parse_lines("plata, meicham, 2 sets of sheets, mixer")] == [
        "plata", "meicham", "sets of sheets", "mixer"]
    long_line = "we would love a nice big kettle for the kitchen, and a mixer"
    assert [o["text"] for o in om.parse_lines(long_line)] == [long_line]
    # a size after a comma belongs to the piece before it
    assert [o["text"] for o in om.parse_lines("sheets, 160x200; towels")] == ["sheets 160x200", "towels"]


def test_parser_caps(om):
    assert len(om.parse_lines("\n".join(f"item {i}" for i in range(200)))) == 80
    assert om.parse_lines("a" * 6000 + "\nplata")[0]["text"] == "a" * 4000      # 4,000 chars read, no more
    assert om.parse_lines("") == [] and om.parse_lines(None) == []


# ------------------------------------------------------------------ matcher
def test_english_and_yeshivish_synonyms(om, catalog):
    assert _best(om, catalog, "plata")["option_group"] == "platta"
    assert _best(om, catalog, "blech")["option_group"] == "platta"
    assert _best(om, catalog, "meicham")["option_group"] == "shabbos-urn"
    assert _best(om, catalog, "becher")["option_group"] == "kiddush-cup"
    assert _best(om, catalog, "leichter")["option_group"] == "candlesticks"
    assert _best(om, catalog, "mixer")["option_group"] in ("stand-mixer", "hand-mixer")
    assert _best(om, catalog, "washing machine")["option_group"] == "washing-machine"
    assert _best(om, catalog, "kettle")["option_group"] == "kettle"
    assert _best(om, catalog, "toaster oven")["option_group"] == "toaster-oven"


def test_hebrew_with_prefixes_and_niqqud(om, catalog):
    assert _best(om, catalog, "והפלטה")["option_group"] == "platta"
    assert _best(om, catalog, "הפלטה")["option_group"] == "platta"
    assert _best(om, catalog, "מִיחָם")["option_group"] == "shabbos-urn"
    assert _best(om, catalog, "מגבות")["option_group"] == "towels"
    assert _best(om, catalog, "סכו״ם")["option_group"] == "cutlery"
    assert _best(om, catalog, "פמוטים")["option_group"] == "candlesticks"
    assert _best(om, catalog, "מכונת כביסה")["option_group"] == "washing-machine"
    assert _best(om, catalog, "המקרר")["option_group"] == "fridge"


def test_sizes_are_normalised_and_raise_the_score(om, catalog):
    for line in ("sheets 160x200", "sheets 160×200", "מצעים 160 x 200"):
        best = _best(om, catalog, line)
        assert best["option_group"] == "sheet-set"
        assert "160" in (best["name"] + best["model"] + best["name_he"])
    with_size = om.match("sheets 160x200", catalog)["best"]["score"]
    without = om.match("sheets", catalog)["best"]["score"]
    assert with_size > without


def test_no_match_below_threshold(om, catalog):
    for line in ("xylophone lessons", "mom's secret recipe", "asdfgh", "x", ""):
        assert om.match(line, catalog) == {"best": None, "alternatives": []}


def test_ties_prefer_the_standard_tier_then_stock(om, catalog):
    best = _best(om, catalog, "towels")
    assert best["tier"] == "standard"
    res = om.match("washing machine", catalog)
    assert _best(om, catalog, "washing machine")["tier"] == "standard"
    assert len(res["alternatives"]) <= 2 and res["best"]["id"] not in {a["id"] for a in res["alternatives"]}
    assert all("score" in a for a in res["alternatives"])


def test_alternatives_are_different_items_and_bounded(om, catalog):
    for line in ("plata", "mixer", "kettle", "pillows", "dishes"):
        res = om.match(line, catalog)
        ids = [res["best"]["id"]] + [a["id"] for a in res["alternatives"]]
        assert len(ids) == len(set(ids)) and len(res["alternatives"]) <= 2


# ------------------------------------------------------------------ the flow
def _setup(client):
    signup(client)
    create_registry(client)


def _paste(client, text):
    html = client.get("/registry/items").get_data(as_text=True)
    return client.post("/registry/items/paste", data=dict(csrf_token=get_csrf(html), list=text))


def _confirm_data(html, **override):
    data = {"csrf_token": get_csrf(html), "n": re.search(r'name="n" value="(\d+)"', html).group(1)}
    for m in re.finditer(r'<input type="hidden" name="(text_\d+)" value="([^"]*)"', html):
        data[m.group(1)] = m.group(2)
    for m in re.finditer(r'<select id="choice-(\d+)" name="choice_\d+">\s*<option value="([^"]+)" selected', html):
        data["choice_" + m.group(1)] = m.group(2)
    for m in re.finditer(r'name="(qty_\d+)" type="number" min="1" max="10" value="(\d+)"', html):
        data[m.group(1)] = m.group(2)
    data.update(override)
    return data


def test_paste_review_confirm_adds_with_db_prices(client):
    _setup(client)
    r = _paste(client, "plata\n2x towels\nxylophone lessons\nמיחם")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert html.count("<h1") == 1 and "paste-row" in html and "Closest match" in html
    assert "No match in the catalog" in html
    data = _confirm_data(html)
    assert data["n"] == "4" and data["choice_2"] == "idea" and data["choice_0"].startswith("c:")
    # a tampered price / name in the form changes nothing
    data["price_nis_0"] = "1"
    data["name_0"] = "Hacked"
    r = client.post("/registry/items/paste/confirm", data=data)
    assert r.status_code == 302 and r.headers["Location"].endswith("/registry/items#mine")
    db = _db()
    rows = db.execute("SELECT * FROM registry_items ORDER BY id").fetchall()
    assert len(rows) == 4
    plata = rows[0]
    cat = db.execute("SELECT * FROM catalog_items WHERE id=?", (plata["catalog_id"],)).fetchone()
    assert plata["name"] == cat["name"] and plata["price_nis"] == cat["price_nis"] and plata["name"] != "Hacked"
    assert rows[1]["qty_wanted"] == 2
    idea = rows[2]
    assert idea["name"] == "xylophone lessons" and idea["kind"] == "idea" and idea["catalog_id"] is None
    assert rows[3]["catalog_id"] is not None
    assert "Added 4 gifts" in client.get("/registry/items").get_data(as_text=True)


def test_hebrew_page_and_quantity_cap(client):
    _setup(client)
    client.get("/lang/he", headers={"Referer": "http://localhost/"})
    r = _paste(client, "50 מגבות")
    html = r.get_data(as_text=True)
    assert 'value="10"' in html
    assert "בדקו את הרשימה שהדבקתם" in html


def test_duplicates_are_reported_not_added(client):
    _setup(client)
    html = _paste(client, "plata").get_data(as_text=True)
    client.post("/registry/items/paste/confirm", data=_confirm_data(html))
    html = _paste(client, "plata\nplata\nsome idea of ours\nsome idea of ours").get_data(as_text=True)
    assert "Already on your registry" in html
    client.post("/registry/items/paste/confirm", data=_confirm_data(html))
    db = _db()
    assert db.execute("SELECT COUNT(*) FROM registry_items WHERE catalog_id IS NOT NULL").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM registry_items WHERE kind='idea'").fetchone()[0] == 1
    page = client.get("/registry/items").get_data(as_text=True)
    assert "were already on your registry" in page or "1 was already" in page or "already on your registry" in page


def test_skip_and_unknown_choices_add_nothing(client):
    _setup(client)
    html = _paste(client, "plata\nmixer").get_data(as_text=True)
    data = _confirm_data(html, choice_0="skip", choice_1="c:99999999")
    client.post("/registry/items/paste/confirm", data=data)
    assert _db().execute("SELECT COUNT(*) FROM registry_items").fetchone()[0] == 0


def test_empty_paste_flashes_and_returns(client):
    _setup(client)
    r = _paste(client, "  \n -\n")
    assert r.status_code == 302 and "paste=1" in r.headers["Location"]
    assert "Paste at least one gift" in client.get(r.headers["Location"]).get_data(as_text=True)


def test_items_page_and_dashboard_offer_it(client):
    _setup(client)
    page = client.get("/registry/items").get_data(as_text=True)
    assert 'id="paste-list"' in page and "Already have a list? Paste it" in page and 'maxlength="4000"' in page
    assert 'for="paste-list-text"' in page
    dash = client.get("/dashboard").get_data(as_text=True)
    assert "Paste a list you already have" in dash and "paste=1" in dash


def test_csrf_and_login_required(client):
    r = client.post("/registry/items/paste", data=dict(list="plata"))
    assert r.status_code in (302, 400)
    _setup(client)
    assert client.post("/registry/items/paste", data=dict(list="plata")).status_code == 400
    assert client.post("/registry/items/paste/confirm", data=dict(n="1")).status_code == 400


def test_rate_limited(client):
    _setup(client)
    for _ in range(20):
        assert _paste(client, "plata").status_code == 200
    r = _paste(client, "plata")
    assert r.status_code == 302
    assert "Too many tries" in client.get(r.headers["Location"]).get_data(as_text=True)


def test_helper_can_paste_into_the_registry_they_help_with_and_strangers_cannot(app):
    owner, helper, stranger = app.test_client(), app.test_client(), app.test_client()
    signup(owner, email="o@x.com", name="Owner")
    create_registry(owner, title="Owner Home")
    signup(helper, email="h@x.com", name="Helper")
    signup(stranger, email="s@x.com", name="Stranger")
    html = owner.get("/registry/people").get_data(as_text=True)
    owner.post("/registry/people/invite", data=dict(csrf_token=get_csrf(html), label="H"))
    link = re.search(r'data-copy="(https?://[^"]+/join/[^"]+)"',
                     owner.get("/registry/people").get_data(as_text=True)).group(1)
    path = "/" + link.split("://", 1)[1].split("/", 1)[1]
    html = helper.get(path).get_data(as_text=True)
    helper.post(path, data=dict(csrf_token=get_csrf(html)))
    page = helper.get("/registry/items").get_data(as_text=True)
    review = helper.post("/registry/items/paste", data=dict(csrf_token=get_csrf(page), list="plata")).get_data(as_text=True)
    assert helper.post("/registry/items/paste/confirm", data=_confirm_data(review)).status_code == 302
    rid = _db().execute("SELECT id FROM registries WHERE title='Owner Home'").fetchone()["id"]
    assert _db().execute("SELECT COUNT(*) FROM registry_items WHERE registry_id=?", (rid,)).fetchone()[0] == 1
    # someone with no registry of their own is sent to create one; nothing lands on the owner's registry
    r = stranger.post("/registry/items/paste", data=dict(csrf_token=get_csrf(page), list="plata"))
    assert r.status_code in (302, 400)
    stranger.post("/registry/items/paste/confirm", data=dict(csrf_token=get_csrf(page), n="1", choice_0="idea", text_0="x"))
    assert _db().execute("SELECT COUNT(*) FROM registry_items WHERE registry_id=?", (rid,)).fetchone()[0] == 1


def test_real_catalog_picks_the_product_not_its_accessory(app_module):
    import sqlite3, ob_match
    db = sqlite3.connect(os.environ["OB_DB_PATH"]); db.row_factory = sqlite3.Row
    rows = db.execute("SELECT * FROM catalog_items WHERE active=1").fetchall()
    idx = ob_match.build_index(rows)
    name = {r["id"]: r["name"] for r in rows}
    best = lambda line: name[ob_match.match(line, idx)["best"]["id"]]
    assert best("meicham") == "Shabbos urn (meicham)"           # the word typed is in the product's own name
    assert best("mattress").startswith("Mattress —")              # not a mattress protector
    assert "protector" in best("mattress protector").lower()
    assert best("והפלטה").startswith("Shabbos hot plate")         # not the platta cover
    assert best("dishes").startswith("Dinnerware")                # not a dish drainer or a dishwasher
    assert best("high chair").startswith("High chair — IKEA SANDKATT")   # the standard tier


def test_catalog_search_falls_back_to_the_matcher(client):
    def cards(q):
        return len(re.findall(r'class="gift-img', client.get("/catalog?q=" + q).get_data(as_text=True)))
    assert cards("והפלטה") >= 3          # Hebrew prefixes: the word search found nothing
    assert cards("sheets 160x200") >= 3  # a size after the word
    assert cards("meicham") >= 3         # a transliteration the word search knew only once
    assert cards("xylophone") == 0       # nothing invented
