"""A find box over the couple's own gifts on /registry/items. A registry of 40 gifts is about 10,000px of rows on a
phone before the catalog starts, and the couple came to change one of them (2026-12-21)."""
import re
from html import unescape

from conftest import signup, create_registry, add_item


def _ready(client, app_module, n):
    signup(client)
    create_registry(client)
    with app_module.app.app_context():
        db = app_module.get_db()
        reg = db.execute("SELECT * FROM registries").fetchone()
        for row in db.execute("SELECT * FROM catalog_items WHERE active=1"
                              " AND COALESCE(availability, '') != 'unavailable' ORDER BY id LIMIT ?", (n,)).fetchall():
            app_module._insert_registry_item_from_catalog(db, reg["id"], row)
        db.commit()


def test_find_box_shows_for_a_long_registry(client, app_module):
    _ready(client, app_module, 14)
    html = client.get("/registry/items").get_data(as_text=True)
    box = html.split('data-mine-find')[1].split("</div>")[0]
    assert "hidden" in box   # app.js shows it; without JS there is nothing to type into
    assert 'type="search"' in box and 'id="mine-find-q"' in box
    assert 'for="mine-find-q"' in box and "Find a gift on your registry" in box
    assert 'aria-live="polite"' in box
    assert 'data-tpl="{n} of {total} gifts"' in box
    # each row carries its words to match, lower case, in both languages
    rows = [unescape(r) for r in re.findall(r'<form class="mine-row" id="item-\d+" data-find="([^"]*)"', html)]
    assert len(rows) == 14
    assert all(r == r.lower() and r.strip() for r in rows)
    with app_module.app.app_context():
        first = app_module.get_db().execute(
            "SELECT * FROM registry_items WHERE archived=0 ORDER BY id LIMIT 1").fetchone()
    assert any(first["name"].lower()[:10] in r and (first["name_he"] or "")[:5] in r for r in rows)


def test_find_box_in_hebrew(client, app_module):
    _ready(client, app_module, 14)
    html = client.get("/registry/items?lang=he").get_data(as_text=True)
    box = html.split('data-mine-find')[1].split("</div>")[0]
    assert "חיפוש מתנה ברשימה שלכם" in box
    assert 'data-tpl="{n} מתוך {total} מתנות"' in box
    assert "אין ברשימה שלכם מתנה כזאת" in box


def test_no_find_box_for_a_short_registry(client, app_module):
    _ready(client, app_module, 3)
    html = client.get("/registry/items").get_data(as_text=True)
    assert "data-mine-find" not in html
    assert len(re.findall(r'<form class="mine-row"', html)) == 3


def test_data_find_is_escaped(client, app_module):
    signup(client)
    create_registry(client)
    add_item(client, name='Mixer "Pro" <b>x</b>')
    html = client.get("/registry/items").get_data(as_text=True)
    assert "<b>x</b>" not in html
    assert 'data-find="mixer &#34;pro&#34; &lt;b&gt;x&lt;/b&gt;' in html


def test_hidden_rows_stay_hidden():
    """.mine-row sets display:flex, which would beat the hidden attribute without its own rule."""
    from pathlib import Path
    css = (Path(__file__).resolve().parent.parent / "static" / "style.css").read_text(encoding="utf-8")
    assert re.search(r"\.mine-row\[hidden\][^{]*\{\s*display:\s*none", css)
    js = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
    assert "data-mine-find" in js
