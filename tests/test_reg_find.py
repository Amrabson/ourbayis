"""A find box for guests on a long registry page (2026-12-21). A guest who came for "the urn" or wants to see whether
a toaster is already there had category chips and a price filter, but nothing to type into. Both find boxes (this
one and the couple's on /registry/items) also try the site search's other spellings: "shabbat" finds Shabbos
candlesticks, "plata" finds a platta, "towels" finds a towel set."""
import json
import re
import subprocess
from html import unescape
from pathlib import Path

import pytest

from conftest import signup, create_registry, add_item

BASE = Path(__file__).resolve().parent.parent


def _ready(client, app_module, n):
    signup(client)
    create_registry(client)
    with app_module.app.app_context():
        db = app_module.get_db()
        reg = db.execute("SELECT * FROM registries").fetchone()
        for row in db.execute("SELECT * FROM catalog_items WHERE active=1"
                              " AND COALESCE(availability, '') != 'unavailable' ORDER BY id LIMIT ?", (n,)).fetchall():
            app_module._insert_registry_item_from_catalog(db, reg["id"], row)
        db.execute("UPDATE registries SET visibility='public'")
        db.commit()
        return reg["slug"]


def _box(html):
    return html.split("data-reg-find")[1].split("</div>")[0]


def test_find_box_on_a_long_registry(client, app_module):
    slug = _ready(client, app_module, 14)
    guest = app_module.app.test_client()
    html = guest.get(f"/r/{slug}").get_data(as_text=True)
    box = _box(html)
    assert "hidden" in box                      # app.js shows it; without JS there is nothing to type into
    assert 'type="search"' in box and 'id="reg-find-q"' in box
    assert 'for="reg-find-q"' in box and "Look for a gift on this registry" in box
    assert 'aria-describedby="reg-count"' in box
    assert 'data-none="Nothing on this registry matches that. Try another word."' in html
    cards = [unescape(c) for c in re.findall(r'<article class="gift-card[^"]*"\s+id="item-\d+"[^>]*data-find="([^"]*)"', html)]
    assert len(cards) == 14
    assert all(c == c.lower() and c.strip() for c in cards)
    syn = json.loads(unescape(re.search(r"data-syn='([^']*)'", box).group(1)))
    assert syn["shabbat"] == ["shabbos"] and "plata" in syn
    assert syn["garbage can"] == ["bin"]        # phrases too: the box takes one the list knows as one word (findParts)


def test_find_box_in_hebrew(client, app_module):
    slug = _ready(client, app_module, 14)
    html = app_module.app.test_client().get(f"/r/{slug}?lang=he").get_data(as_text=True)
    box = _box(html)
    assert "חיפוש מתנה ברשימה" in box
    assert 'data-none="אין ברשימה מתנה כזאת. אפשר לנסות מילה אחרת."' in html
    cards = [unescape(c) for c in re.findall(r'data-find="([^"]*)"', html)]
    assert any(re.search(r"[\u05d0-\u05ea]", c) for c in cards)   # Hebrew names are in there too


def test_no_find_box_on_a_short_registry(client, app_module):
    slug = _ready(client, app_module, 6)
    html = app_module.app.test_client().get(f"/r/{slug}").get_data(as_text=True)
    assert "data-reg-find" not in html
    assert "reg-controls" in html               # the chips and sort are still there


def test_card_words_are_escaped(client, app_module):
    signup(client)
    create_registry(client)
    for i in range(12):
        add_item(client, name=f"Towel {i}")
    add_item(client, name='Mixer "Pro" <b>x</b>')
    with app_module.app.app_context():
        db = app_module.get_db()
        db.execute("UPDATE registries SET visibility='public'")
        db.commit()
        slug = db.execute("SELECT slug FROM registries").fetchone()[0]
    html = app_module.app.test_client().get(f"/r/{slug}").get_data(as_text=True)
    assert "<b>x</b>" not in html
    assert 'data-find="mixer &#34;pro&#34; &lt;b&gt;x&lt;/b&gt;' in html


def test_couple_find_box_has_the_spellings_too(client, app_module):
    import test_mine_find
    test_mine_find._ready(client, app_module, 14)
    html = client.get("/registry/items").get_data(as_text=True)
    box = html.split("data-mine-find")[1].split("</div>")[0]
    assert json.loads(unescape(re.search(r"data-syn='([^']*)'", box).group(1)))["plata"]


def test_hidden_cards_css_and_js():
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8")
    assert "data-reg-find" in js and "findMatch" in js


def _node():
    try:
        subprocess.run(["node", "--version"], capture_output=True, check=True)
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _node(), reason="node not installed")
def test_find_matching_rules():
    """Runs app.js's findParts/findMatch in node: as typed, plural endings, other spellings, niqqud."""
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8")
    start = js.index("  function findNorm(")
    end = js.index("  // end of in-page find helpers")
    from ob_search import page_find_map
    script = js[start:end] + """
var syn = findSynonyms(%s);
function ok(text, q) { return findMatch(findNorm(text), findParts(q, syn)); }
var out = [
  ok("shabbos candlesticks", "shabbat candlesticks"),
  ok("platta shabbos hot plate", "plata"),
  ok("towel set 6 pcs", "towels"),
  ok("kitchen knife set", "knives"),
  ok("מגבות רחצה", "מגבות"),
  ok("פלטת שבת", "פלטה"),
  ok("פלטת שבת", "פְּלָטָה"),
  ok("ספר תהלים", "ספר"),
  !ok("platta", "toaster"),
  !ok("towel set", "towel toaster"),
  ok("anything", ""),
  ok("סכו״ם 24 חלקים", 'סכו"ם'),
];
console.log(JSON.stringify(out));
""" % json.dumps(page_find_map())
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == [True] * 12, r.stdout
