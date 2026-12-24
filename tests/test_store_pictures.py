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


def test_ikea_pictures_show_the_product():
    """IKEA's product pictures end in _s5.jpg; its designer portraits end in _s.jpg (a man stood in for a cutting board)."""
    with open(os.path.join(ROOT, "seed_catalog.json"), encoding="utf-8") as f:
        urls = re.findall(r'"image": "(https://www\.ikea\.com[^"]+)"', f.read())
    assert len(urls) > 100
    assert [u for u in urls if not u.split("?")[0].endswith("_s5.jpg")] == []


def test_a_running_site_gets_the_right_cutting_board_picture(app_module):
    key = "cutting-board-ikea-norrsjoen-oak-44x42"
    base = "https://www.ikea.com/il/he/images/products/norrsjoen-chopping-board-oak__"
    with app_module.app.app_context():
        db = app_module.get_db()
        db.execute("UPDATE catalog_items SET image=? WHERE seed_key=?", (base + "1442093_pe986660_s.jpg", key))
        others = db.execute("SELECT id, image FROM catalog_items WHERE seed_key != ? ORDER BY id", (key,)).fetchall()
        app_module.ob_db._m065_cutting_board_picture(db)
        assert db.execute("SELECT image FROM catalog_items WHERE seed_key=?", (key,)).fetchone()[0] == base + "0754774_pe748087_s5.jpg"
        after = db.execute("SELECT id, image FROM catalog_items WHERE seed_key != ? ORDER BY id", (key,)).fetchall()
        assert [tuple(r) for r in after] == [tuple(r) for r in others]
