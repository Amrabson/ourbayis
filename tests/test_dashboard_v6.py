"""The dashboard: one next step, a line saying how the registry stands, and a "More" menu (the menu above has the rest)."""
import re

from conftest import add_item, create_registry, signup
from test_p2 import _claim, _db


def _dash(client, lang="en"):
    return client.get(f"/dashboard?lang={lang}").get_data(as_text=True)


def _line(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", re.search(r'<p class="dash-line">.*?</p>', html, re.S).group(0))).strip()


def test_everything_is_in_the_couples_menu_or_under_more(client, app_module):
    signup(client)
    create_registry(client)
    add_item(client)
    html = _dash(client)
    assert _line(html) == "1 on your registry"
    more = re.search(r'<details class="dash-more">.*?</details>', html, re.S).group(0)
    for href in ("/registry/edit#rf-cover", "/registry/check", "/dashboard/claims.csv", "/registry/new?another=1"):
        assert f'href="{href}"' in more, href
        assert client.get(href).status_code == 200, href
    bars = "".join(re.search(r'<nav class="cat-bar couple-bar".*?</nav>', client.get(p).get_data(as_text=True), re.S).group(0)
                   for p in ("/dashboard", "/registry/items", "/registry/share", "/registry/edit"))
    for href in ("/dashboard/list", "/dashboard/print", "/registry/edit", "/registry/people", "/account", "/registry/left",
                 "/registry/receipts", "/dashboard/thanks"):
        assert f'href="{href}"' in bars, href
        assert client.get(href).status_code == 200, href
    assert html.count('class="dash-next"') == 1


def test_the_line_counts(client, app_module):
    signup(client)
    create_registry(client)
    db = _db()
    reg = db.execute("SELECT * FROM registries").fetchone()
    for n in ("Kettle", "Towels", "Lamp"):
        db.execute("INSERT INTO registry_items (registry_id, name, category, price_nis, url, store, kind)"
                   " VALUES (?,?,'home',100,'https://ksp.co.il/web/item/1','KSP','product')", (reg["id"], n))
    db.commit()
    first = db.execute("SELECT id FROM registry_items ORDER BY id").fetchone()["id"]
    _claim(app_module, reg["slug"], first)
    db.execute("UPDATE registries SET views=4")
    db.commit()
    assert _line(_dash(client)) == "3 on your registry · 1 reserved · Seen 4 times"
    assert _line(_dash(client, "he")) == "3 ברשימה שלכם · אחת שוריינה · 4 צפיות"
    db.execute("UPDATE registries SET visibility='draft'")
    db.commit()
    html = _dash(client)
    assert "Seen" not in _line(html) and "only you can see it" in html
