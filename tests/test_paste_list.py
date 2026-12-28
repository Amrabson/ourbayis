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
    for m in re.finditer(r'type="radio" name="choice_(\d+)" value="([^"]+)" checked', html):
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
    assert html.count("<h1") == 1 and "paste-row" in html and "Not this one?" in html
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


@pytest.mark.parametrize("lang,more", [("en", "Not this one?"), ("he", "לא זה?")])
def test_each_line_shows_the_gift_and_what_else_it_could_be(client, lang, more):
    """The other gifts were names cut off in a drop-down; now each has its picture, price and store, folded under the first."""
    _setup(client)
    client.get("/lang/" + lang, headers={"Referer": "http://localhost/"})
    page = _paste(client, "plata\nkugel maker").get_data(as_text=True)
    first, second = [r.split("</li>")[0] for r in page.split('<li class="paste-row')[1:]]
    shown, folded = first.split('<details class="paste-more">')
    assert shown.count('type="radio"') == 1 and " checked" in shown and "plata" in shown.split("</legend>")[0]
    assert more in folded and " checked" not in folded and folded.count('value="c:') == 2
    assert 'value="idea"' in folded and 'value="skip"' in folded
    for row in (shown + folded).split('value="c:')[1:]:
        assert "starter-price" in row and "₪" in row and "starter-thumb-ill" in row      # the drawing, for when the store's picture is gone
    assert "<select" not in first and 'value="idea" checked' in second and "<details" not in second


def test_what_can_be_bought_comes_first_and_the_rest_says_so(client):
    _setup(client)
    db = _db()
    first = re.search(r'value="c:(\d+)" checked', _paste(client, "plata").get_data(as_text=True)).group(1)
    db.execute("UPDATE catalog_items SET availability='unavailable' WHERE id=?", (first,))
    db.commit()
    page = _paste(client, "plata").get_data(as_text=True)
    assert re.search(r'value="c:(\d+)" checked', page).group(1) != first
    db.execute("UPDATE catalog_items SET availability='unavailable'")
    db.commit()
    assert "Out of stock at last check" in _paste(client, "plata").get_data(as_text=True).split('class="paste-more"')[0]


def test_another_choice_is_what_goes_on_the_registry(client):
    _setup(client)
    html = _paste(client, "plata").get_data(as_text=True)
    other = re.search(r'<details class="paste-more">.*?value="c:(\d+)"', html, re.S).group(1)
    client.post("/registry/items/paste/confirm", data=_confirm_data(html, choice_0="c:" + other))
    assert [str(r["catalog_id"]) for r in _db().execute("SELECT catalog_id FROM registry_items")] == [other]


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
    assert r.status_code == 302 and r.headers["Location"].endswith("/registry/items#add-more")
    assert "Paste at least one gift" in client.get(r.headers["Location"]).get_data(as_text=True)


def test_items_page_and_dashboard_offer_it(client):
    _setup(client)
    for path in ("/registry/items", "/dashboard"):
        page = client.get(path).get_data(as_text=True)
        assert "or paste a whole list you already have" in page and 'maxlength="4000"' in page and 'for="add-text"' in page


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


MEANT = {   # the start of the name that has to come first, and the lines a couple writes for it
    # the words people use for a thing were read both ways, so a "bedside table" was added as a coffee table (both are an "end table")
    "Bedside table": "bedside table, nightstand", "Wall shelf": "wall shelf, מדף קיר", "Water jug": "water jug", "Laundry hamper": "laundry hamper",
    # and a gift that only mentions the words won: a frying pan fit for a gas hob, a blender that comes with a measuring cup
    "Gas hob": "gas hob, stovetop", "Portable induction hob": "induction hob", "Measuring cups": "measuring cups", "Oven —": "oven, תנור",
    # one word that is part of other names too
    "Dinnerware": "plates, new plates, צלחות, dishes", "Glassware": "glasses, cups, כוסות", "Stainless pot set": "pots, סירים", "Knife set": "knives, סכינים",
    "Dining table": "table, שולחן", "Dining chair": "chairs, כיסאות", "Curtains": "curtains, וילונות", "Winter blankets": "blankets, שמיכות",
    "Serving tray": "trays, מגשים", "Vacuum cleaner": "vacuum, שואב אבק", "Bed frame": "beds, מיטה, מיטות", "Sheet set": "linen, sheets, מצעים",
    "Seder plate": "seder plate", "Kiddush cup": "kiddush cups, גביע", "Wine glasses": "wine glasses", "Coffee table": "coffee table",
    # what the search knew and this didn't
    "Bookcase": "bookshelf, book shelf", "Slow cooker": "crockpot, cholent pot", "Winter-weight duvet": "quilt", "Coffee machine": "coffee maker",
    "Pedal bin": "garbage can, פח, פחים", "Mezuzah": "mezuzahs, מזוזות", "Serving bowl": "serving dishes",
    # the everyday things (2026-12-28)
    "Mug": "mugs, coffee mugs, ספלים", "Trivet": "trivets, תחתית לסיר", "Picture frame": "picture frames, photo frame, מסגרות", "Kitchen scale": "scale",
    "Cloth napkins": "napkins, מפיות", "Toilet brush": "toilet brush", "Suitcases": "luggage", "Tealights": "candles, נרות", "Roller blind": "blinds",
}


@pytest.mark.parametrize("want", MEANT)
def test_a_line_is_the_thing_it_names(om, catalog, want):
    index = om.build_index(catalog)
    for line in MEANT[want].split(", "):
        best = _best(om, catalog, line)
        assert best and best["name"].startswith(want), (line, best and best["name"])
        others = [a["id"] for a in om.match(line, index)["alternatives"]]
        assert len(others) == len(set(others)) and best["id"] not in others


def test_what_only_mentions_the_words_is_not_offered_beside_the_thing(om, catalog):
    """A couch whose cover goes in the washing machine isn't another washing machine."""
    names = {r["id"]: r["name"] for r in catalog}
    for line in ("washing machine", "מכונת כביסה", "מקרר"):
        res = om.match(line, catalog)
        assert res["alternatives"] and not any(names[a["id"]].startswith(("Couch", "Duvet", "Pillow")) for a in res["alternatives"]), line


def test_every_gift_is_found_by_its_own_name(om, catalog):
    """The name as the catalog has it, up to the dash, pasted as a line: that gift, another of its kind, or one of the same name."""
    index = om.build_index(catalog)
    by_id = {r["id"]: r for r in catalog}

    def words(name):
        return set(om.tokens(name.split(" — ")[0])) - set(om.tokens("set סט"))
    wrong = []
    for r in catalog:
        for field in ("name", "name_he"):
            name = (r[field] or "").split(" — ")[0]
            best = om.match(name, index)["best"] if name else None
            found = by_id[best["id"]] if best else None
            if name and not (found and (words(found[field]) == words(name) or r["option_group"] and found["option_group"] == r["option_group"])):
                wrong.append((name, found and found[field]))
    assert not wrong
