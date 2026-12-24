"""Registry v6: the dashboard is one next step, three places to go (gifts, thank-yous, share) and a "More" menu."""
import re

from conftest import create_registry, signup
from test_p2 import _claim, _db


def _dash(client, lang="en"):
    return client.get(f"/dashboard?lang={lang}").get_data(as_text=True)


def _tiles(html):
    nav = re.search(r'<nav class="dash-actions".*?</nav>', html, re.S).group(0)
    return [(m[0], re.sub(r"\s+", " ", m[1]).strip(), re.sub(r"\s+", " ", m[2]).strip())
            for m in re.findall(r'href="([^"]+)">.*?<strong>(.*?)</strong>\s*<small>(.*?)</small>', nav, re.S)]


def test_three_tiles_and_everything_else_in_the_menu(client, app_module):
    signup(client)
    create_registry(client)
    html = _dash(client)
    assert _tiles(html) == [("/registry/items", "Gifts", "Add your first gifts"),
                            ("/dashboard/thanks", "Thank-yous", "Nothing to write yet"),
                            ("/registry/share", "Share", "Link, WhatsApp and QR code")]
    menu = re.search(r'<details class="dash-more">.*?</details>', html, re.S).group(0)
    bar = re.search(r'<nav class="cat-bar couple-bar".*?</nav>', html, re.S).group(0)   # on every page of theirs
    more = ("/registry/edit#rf-cover", "/registry/check", "/dashboard/list", "/dashboard/print", "/dashboard/claims.csv",
            "/registry/new?another=1")
    for href in more + ("/registry/edit", "/registry/people", "/account"):
        assert f'href="{href}"' in (menu if href in more else bar), href
        assert client.get(href).status_code == 200, href
    assert html.count('class="dash-next"') == 1


def test_tiles_count_what_is_waiting(client, app_module):
    signup(client)
    create_registry(client)
    db = _db()
    reg = db.execute("SELECT * FROM registries").fetchone()
    for n in ("Kettle", "Towels", "Lamp"):
        db.execute("INSERT INTO registry_items (registry_id, name, category, price_nis, url, store, kind)"
                   " VALUES (?,?,'home',100,'https://ksp.co.il/web/item/1','KSP','product')", (reg["id"], n))
    db.execute("UPDATE registries SET views=4")
    db.commit()
    ids = [r["id"] for r in db.execute("SELECT id FROM registry_items ORDER BY id")]
    _claim(app_module, reg["slug"], ids[0])
    tiles = [x[2] for x in _tiles(_dash(client))]
    assert tiles[0] == "3 on your registry · 1 reserved" and re.fullmatch(r"Seen \d+ times", tiles[2])
    db.execute("UPDATE claims SET status='received'")
    db.commit()
    assert _tiles(_dash(client))[1][2] == "1 to write"
    assert _tiles(_dash(client, "he"))[1][2] == "נשארה אחת לכתוב"
    db.execute("UPDATE claims SET thanked=1")
    db.commit()
    assert _tiles(_dash(client))[1][2] == "All written"


def test_draft_says_so_on_the_share_tile(client, app_module):
    signup(client)
    create_registry(client)
    db = _db()
    db.execute("UPDATE registries SET visibility='draft', views=9")
    db.commit()
    assert "only you can see it" in _tiles(_dash(client))[2][2]
