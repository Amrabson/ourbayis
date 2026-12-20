# -*- coding: utf-8 -*-
"""Hot-linked store pictures: when a store takes a product down its picture 404s. app.js swaps a gift card's picture
for its drawing and hides every other store picture (it finds them by referrerpolicy="no-referrer"), so guests never
see a broken-picture icon in the gift dialog, the starter list or the homepage rows."""
import os
import re

from conftest import signup, create_registry, add_item

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _external_imgs(html):
    return [m for m in re.findall(r"<img\b[^>]*>", html) if re.search(r'src="https?://', m)]


def test_every_store_picture_is_caught_by_the_fallback(client, app_module):
    signup(client)
    create_registry(client)
    add_item(client, name="Picture Pot", price_nis="120", url="https://www.ksp.co.il/web/item/1")
    with app_module.app.app_context():
        db = app_module.get_db()
        db.execute("UPDATE registry_items SET image='https://ksp.co.il/shop/items/512/1.jpg'")
        slug = db.execute("SELECT slug FROM registries").fetchone()[0]
    pages = ["/", "/catalog", "/send", f"/r/{slug}", "/registry/items", "/registry/items/starter"]
    seen = 0
    for path in pages:
        for lang in ("en", "he"):
            imgs = _external_imgs(client.get(f"{path}?lang={lang}").get_data(as_text=True))
            seen += len(imgs)
            assert all('referrerpolicy="no-referrer"' in i for i in imgs), (path, [i for i in imgs if "no-referrer" not in i][:1])
    assert seen > 20
    js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
    handler = re.split(r"true\s*\);", js.split('"error",', 1)[1], maxsplit=1)[0]
    assert 'getAttribute("referrerpolicy") === "no-referrer"' in handler and 'img.style.display = "none"' in handler
