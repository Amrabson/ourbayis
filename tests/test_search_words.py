# -*- coding: utf-8 -*-
"""The words people use for a thing, where the catalog has another (2026-12-27). "Garbage can", "nightstand", "gemara" and "מזרון" found
nothing, or something else, while the gift itself was in the catalog."""
import html
import json
import re
import subprocess
from pathlib import Path

import pytest

from conftest import create_registry, signup
from test_p2 import _db

BASE = Path(__file__).resolve().parent.parent

# what's typed, and the start of the name that has to come first
EN = {
    "Small bin|Pedal bin|Kitchen bin": "garbage can, trash can, trash cans, garbage, dustbin, bin",
    "Bedside table": "nightstand, night stand, night table, nightstands",
    "Chest of drawers": "dresser",
    "Wardrobe": "closet, armoire",
    "Bookcase": "bookcase, book shelf, seforim shelf",
    "Mattress —": "mattress, matress, double mattress, queen mattress",
    "Bed frame": "double bed, queen bed",
    "Lamp": "desk lamp, bedside lamp",
    "Sheet set": "sheets, fitted sheet",
    "Shabbos timer": "shabbos clock",
    "Shabbos hot plate": "platta, plata, blech",
    "Iron & ironing board|Steam iron": "iron",
    "Stand mixer": "kitchen aid",
    "Gas hob": "stove, cooktop, stovetop",
    "Air conditioner": "ac, aircon, ac unit",
    "Fridge": "fridge, refrigerator, refridgerator",
    "Colander": "sieve, colander",
    "Food storage container": "tupperware",
    "Kitchen towels": "dish towels, tea towels",
    "Dinnerware": "dishes, plates, dish set, dishes set",
    "Glassware": "glasses, drinking glasses",
    "Stockpot": "soup pot, stockpot",
    "Bread maker": "bread machine, bread maker",
    "Immersion blender": "hand blender, stick blender",
    "Coffee machine|Capsule coffee machine": "espresso, nespresso, espresso machine",
    "Spice mill": "pepper mill, salt and pepper mill",
    "Clothes drying rack": "clothes horse, clothesline, laundry rack",
    "Vacuum cleaner|Robot vacuum|Cordless stick vacuum": "vacuum, vacum, vaccum, vaccuum",
    "Door mat": "doormat, welcome mat",
    "Rechargeable flashlight": "torch",
    "Water bar": "water dispenser, tami4, tami 4",
    "Bodysuits": "onesies, baby clothes",
    "Playpen": "pack n play, pack and play",
    "Baby crib": "bassinet",
    "Netilas": "negel vasser, negel vaser, wash cup",
    "Shabbos candlesticks|Candlesticks": "licht, leichter",
    "Shas": "shas, gemara, gemaras, talmud",
    "Mishna Berura": "mishnah berurah, mishna berurah, mishna brura",
    "Mishnayos": "mishnayos, mishnayot",
    "Folding sukkah|Sukkah": "succah",
    "Zemiros": "zemirot",
    "Tehillim": "tehilim, tehillim",
    "Chumash": "chumashim",
    "Besamim holder": "besamim box, spice box",
    "Birkas Habayis": "birchas habayis, home blessing",
    "Mezuzah case": "mezuzah cover",
    "Menorah|Chanukah menorah": "chanukiya",
    "Box grater": "cheese grater",
    "Oven mitts": "oven gloves, potholders",
    "Bathrobe": "robe, dressing gown",
    "Hair dryer": "hairdryer, blow dryer",
    "Standing mirror": "full length mirror",
    "Footstool": "footstool",
    "Mug": "coffee mugs, coffee cup",
    "Placemat": "place mats",
    "Trivet": "pot stand",
    "Muffin tin": "muffin pan, cupcake tin",
    "French press": "cafetiere",
    "Toilet paper stand": "toilet paper holder",
    "Picture frame": "photo frame",
    "Armchair": "easy chair",
    "Roller blind|Blackout": "blinds, window shade",
    "Suitcases": "luggage",
    "Bathroom scale": "bathroom scales",
    "Vacuum sealer": "food saver",
    "Vacuum cleaner": "vacuum",
    "Water bottle": "drink bottle",
    "Memo board": "bulletin board",
    "Cloth napkins": "napkins",
    "Pedestal fan": "standing fan",
    "Dining table": "kitchen table",
    "Pitchers|Water jug": "water pitcher",
    "Pots & pans": "fleishig pots, milchig pots, pots",
}
HE = {
    "פח": "פח, פח אשפה, פח זבל",
    "מזרן": "מזרן, מזרון, מזרונים, מזרן זוגי, מזרון זוגי",
    "מסגרת מיטה|מיטה עם": "מיטה זוגית",
    "שידת מגירות": "קומודה",
    "ספרייה": "ארון ספרים, ספריה",
    "מנורת שולחן": "מנורת לילה, מנורת שולחן",
    "מיחם": "מייחם, מיחם",
    "פלטת": "בלעך, פלטה",
    "בר מים": "תמי4, תמי 4, בר מים",
    "סיר בישול איטי": "חמין, סיר חמין",
    "אופה לחם": "מכונת לחם",
    "תנור בנוי": "תנור בילד אין",
    "מכונת קפה": "אספרסו, נספרסו",
    "מיקסר": "קיטשן אייד, קנווד",
    "מכונת כביסה|מיקסר|בלנדר|מייבש": "בוש",
    "קרש חיתוך": "לוח חיתוך",
    "קערת סלט|סט קערות סלט": "סלטייה, סלטיה",
    "מפות שולחן לשבת|מפת שבת": "מפה לשבת",
    "תיק טלית|סט תיקי טלית": "נרתיק",
    "סיר גדול": "סיר מרק",
    "קלחת": "קלחת",
    "סט כלי אוכל|סט צלחות": "סט צלחות, מערכת אוכל",
    "מטחנות|סט מטחנות": "מטחנת פלפל",
    "קנקן תה|סט תה": "תה, תיון, קומקום תה",
    "מתקן ייבוש כביסה": "מתלה כביסה",
    "סל כביסה": "פח לכביסה",
    "ספונג'ה — מגב|סט מגב": "מגב",
    "שטיחון|שטיח כניסה": "שטיח כניסה",
    "סט לאמבטיה|דיספנסר לסבון": "סבוניה",
    "ארון נעליים|כוננית נעליים": "מתקן נעליים, מתקן לנעליים",
    "סט כל|ארגז": "ארגז כלים, כלי עבודה",
    "נטלה": "נטלה, כוס נטילת ידיים",
    "סט ש״ס|ש״ס": 'ש"ס, גמרא, גמרות',
    "ברכונים|ברכון": "בנטשער, ברכונים",
    "סטנדר": "שטענדער, סטנדר",
    "לול": "לול",
    "תהילים": "תהלים, תהילים",
    "כלי לבשמים": "קופסת בשמים",
    "בתי מזוזה": "נרתיק מזוזה",
    "מגרדת": "פומפיה, מגררת",
    "כיסא לשולחן|כיסא משרדי|כיסא": "כסא משרדי, כיסא מחשב, כסא מחשב",
    "שולחן כתיבה": "מכתבה",
    "מייבש שיער": "פן",
    "חלוק בית": "חלוק רחצה",
    "כפפות תנור": "כפפות אפייה",
    "מטגן אוויר|סיר טיגון באוויר": "סיר טיגון ללא שמן",
    "סט כוסות": "כוסות שתיה",
    "פמוטי כסף": "פמוטים מכסף",
    "ספל": "כוס קפה",
    "תחתי": "תחתית לסיר חם",
    "כורסה": "כורסא",
    "מסגרת לתמונה": "מסגרת תמונה",
    "מזוודות": "מזוודה",
    "פרנץ׳ פרס": "פרנץ' פרס",
}


def _wrong(client, words, lang):
    client.get(f"/?lang={lang}")
    out = []
    for first, typed in words.items():
        for q in typed.split(", "):
            rows = [r["label"] for r in client.get("/search/suggest", query_string={"q": q}).get_json()["rows"] if r["kind"] == "gift"]
            if not rows or not re.match(first, rows[0]):
                out.append((q, first, rows[:3]))
    return out


@pytest.mark.parametrize("lang,words", [("en", EN), ("he", HE)])
def test_everyday_words_find_the_thing(client, lang, words):
    assert _wrong(client, words, lang) == []


@pytest.mark.parametrize("q,never", [("shas", "Shabbos"), ("bin", "cabinet"), ("dishes", "Dishwasher"), ("espresso", "Coffee table"),
                                     ("bosch", "drying rack")])
def test_a_word_inside_another_is_not_a_match(client, q, never):
    page = client.get("/catalog", query_string={"q": q}).get_data(as_text=True)
    names = re.findall(r'class="gift-name-link" href="[^"]+">([^<]+)<', page)
    assert names and not [n for n in names if never in n]


def test_typing_still_finds_as_it_goes(client):
    """Three letters are the start of a word, not a whole one."""
    for q, want in (("tow", "Towel"), ("mix", "mixer"), ("vac", "acuum"), ("dis", "Dis")):
        rows = client.get("/search/suggest", query_string={"q": q}).get_json()["rows"]
        assert [r for r in rows if want in r["label"]], q


def test_the_words_work_inside_a_longer_search(client):
    for q, want in (("kitchen garbage can", "Kitchen bin"), ("ikea nightstand", "Bedside table"), ("white dresser", "Chest of drawers")):
        rows = client.get("/search/suggest", query_string={"q": q}).get_json()["rows"]
        assert rows and rows[0]["label"].startswith(want), (q, rows[:2])


def test_the_couples_box_and_a_pasted_list_know_them_too(client):
    signup(client)
    create_registry(client)
    for q, want in (("garbage can", "Pedal bin"), ("nightstand", "Bedside table"), ("gemara", "Shas")):
        assert want in client.get("/registry/add", query_string={"q": q}, headers={"X-Requested-With": "fetch"}).get_data(as_text=True)
    page = client.get("/registry/items").get_data(as_text=True)
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
    typed = "garbage can\nnightstand\nnegel vasser\nmatress\nמזרון\nלוח חיתוך"
    review = client.post("/registry/items/paste", data=dict(csrf_token=csrf, list=typed)).get_data(as_text=True)
    for want in ("bin", "Bedside table", "Netilas yadayim cup", "Mattress —", "Cutting board"):
        assert want in review, want


def test_the_page_and_the_server_agree_on_the_whole_words():
    import ob_search
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8")
    there = json.loads(re.search(r"var FIND_WHOLE = (\[[^\]]*\]);", js).group(1))
    assert set(there) == {w.replace('"', "") for w in ob_search.WHOLE}


def test_every_word_leads_somewhere(app_module):
    """A line in WORDS is for something we have; a gift that leaves the catalog may take its last one with it."""
    import ob_search
    with app_module.app.app_context():
        db = app_module.get_db()
        for typed, ours in ob_search.WORDS:
            for w in typed:
                clause, params = ob_search.search_clause(w)
                assert db.execute("SELECT 1 FROM catalog_items WHERE active=1" + clause, params).fetchone(), (w, ours)


def _node():
    try:
        return subprocess.run(["node", "--version"], capture_output=True).returncode == 0
    except OSError:
        return False


@pytest.mark.skipif(not _node(), reason="node not installed")
def test_the_find_box_on_a_registry_follows_the_same_rules():
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8")
    from ob_search import page_find_map
    script = js[js.index("  function findNorm("):js.index("  // end of in-page find helpers")] + """
var syn = findSynonyms(%s);
function ok(text, q) { return findMatch(findNorm(text), findParts(q, syn)); }
console.log(JSON.stringify([
  ok("Pedal bin 30 L", "garbage"), ok("Bedside table white", "nightstand"), ok("Shas full set", "gemara"), ok("מזרן 160×200", "מזרון"),
  ok("Shas full set", "shas"), ok("Dinnerware set", "dishes"), ok("Towel set", "tow"), ok("סט תה", "תה"),
  ok("Pedal bin 30 L", "garbage cans"), ok("Netilas yadayim cup", "negel vasser"), ok("Bedside table white", "white night stand"),
  !ok("Can opener", "garbage can"), ok("Pedal bins", "bin"), !ok("Shabbos hot plate", "shas"), !ok("Shoe cabinet", "bin"), !ok("Dishwasher 60 cm", "dishes"), !ok("תהילים", "תה"),
]));""" % json.dumps(page_find_map())
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == [True] * 17, r.stdout


@pytest.mark.parametrize("q", ["plata", "couch", "cutlery", "פלטה", "ספה"])
def test_what_no_store_can_sell_now_comes_after_the_rest(client, q):
    """As in the catalog: the search and the box while typing opened with a hot plate that was out of stock."""
    db = _db()

    def names():
        return [r["label"] for r in client.get("/search/suggest", query_string={"q": q}).get_json()["rows"] if r["kind"] == "gift"]
    db.execute("UPDATE catalog_items SET availability='in_stock'")
    db.commit()
    first = names()[0]
    db.execute("UPDATE catalog_items SET availability='unavailable' WHERE name=? OR name_he=?", (first, first))
    db.commit()
    assert names()[0] != first
    page = client.get("/search", query_string={"q": q}).get_data(as_text=True)
    assert page.index(html.escape(names()[0])) < (page + html.escape(first)).index(html.escape(first))


def test_a_vacuum_flask_is_not_a_vacuum(client):
    names = [r["label"] for r in client.get("/search/suggest", query_string={"q": "vacuum"}).get_json()["rows"] if r["kind"] == "gift"]
    assert "flask" not in " ".join(names[:3])
    assert "flask" in client.get("/search/suggest", query_string={"q": "vacuum flask"}).get_json()["rows"][0]["label"]
