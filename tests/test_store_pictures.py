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


def test_product_cards_keep_a_drawing_behind_the_store_picture(client, app_module):
    """Homepage rows and Send a gift: a picture that fails leaves the item's drawing, not an empty grey square."""
    for path in ("/", "/send"):
        for lang in ("en", "he"):
            html = client.get(f"{path}?lang={lang}").get_data(as_text=True)
            boxes = re.findall(r'<div class="hx-pcard-img">(.*?)</div>', html, re.S)
            with_img = [b for b in boxes if "<img" in b]
            assert with_img, path
            assert all('class="send-ill ill-fallback"' in b and 'href="#ill-' in b for b in with_img), path
    js = open(os.path.join(ROOT, "static", "app.js"), encoding="utf-8").read()
    assert 'img.closest(".hx-pcard-img")' in js and 'pcard.classList.add("ill-box")' in js
    css = open(os.path.join(ROOT, "static", "style.css"), encoding="utf-8").read()
    assert ".hx-pcard-img .ill-fallback { display: none; }" in css
    assert ".hx-pcard-img.ill-box .ill-fallback { display: block; }" in css
