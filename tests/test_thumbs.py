# -*- coding: utf-8 -*-
"""Smaller store pictures on cards and lists (2026-12-11): the `thumb` filter + data-full fallback."""
import re


def test_thumb_rewrites_only_known_image_servers(app_module):
    t = app_module.img_thumb
    assert t("https://www.ikea.com/il/he/images/products/a__1_pe2_s5.jpg") .endswith("_s5.jpg?f=s")
    assert t("https://www.ikea.com/il/he/images/products/a.jpg?f=xl").endswith("?f=s")
    assert t("https://cdn.shopify.com/s/files/1/a.jpg?v=17") == "https://cdn.shopify.com/s/files/1/a.jpg?v=17&width=600"
    assert t("https://www.foxhome.co.il/cdn/shop/files/0.jpg?v=1&width=1200").endswith("v=1&width=600")
    for same in ("https://ksp.co.il/shop/items/512/1.jpg", "https://www.heichal.co.il/th/420x420/pics/1.jpg",
                 "http://www.ikea.com/il/he/images/products/a.jpg", "", None, "not a url"):
        assert t(same) == same


def test_catalog_cards_use_small_pictures_with_the_original_as_fallback(client):
    html = client.get("/gifts/kitchen").get_data(as_text=True)
    imgs = re.findall(r'<img class="gift-img-img" src="([^"]+)" data-full="([^"]+)"', html)
    assert imgs
    ikea = [(s, f) for s, f in imgs if "ikea.com" in f]
    assert ikea and all(s.endswith("f=s") and s != f for s, f in ikea)
    assert all("ksp.co.il" not in f or s == f for s, f in imgs)
