# -*- coding: utf-8 -*-
"""Search audit (2026-12-30): breadcrumb structured data on gift-idea bands, gift sets and
send-a-gift item pages (matching the visible breadcrumbs), /llms.txt, cached robots.txt."""
import json
import re


def _crumbs(html):
    for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        d = json.loads(blob)
        if d.get("@type") == "BreadcrumbList":
            return [(i["name"], i["item"]) for i in d["itemListElement"]]
    return None


def _canonical(html):
    return re.search(r'<link rel="canonical" href="([^"]+)"', html).group(1)


def test_gift_ideas_band_breadcrumb(client):
    html = client.get("/gift-ideas/under-200").get_data(as_text=True)
    crumbs = _crumbs(html)
    assert crumbs and crumbs[0][1].endswith("/gift-ideas")
    assert crumbs[-1][1] == _canonical(html)
    assert _crumbs(client.get("/gift-ideas").get_data(as_text=True)) is None


def test_gift_set_breadcrumb_in_hebrew(app, client):
    sets = [r for r in app.url_map.iter_rules() if r.endpoint == "gift_set"]
    assert sets
    sm = client.get("/sitemap.xml").get_data(as_text=True)
    found = re.findall(r"<loc>[^<]*?(/sets/[a-z0-9-]+)</loc>", sm)
    if not found:  # sets only listed when the concierge is on
        return
    html = app.test_client().get(found[0] + "?lang=he").get_data(as_text=True)
    crumbs = _crumbs(html)
    assert crumbs and crumbs[0][1].endswith("/sets?lang=he")
    assert crumbs[-1][1] == _canonical(html)


def test_send_item_breadcrumb(client):
    page = client.get("/send").get_data(as_text=True)
    m = re.search(r'href="(/send/(?!for/)[a-z0-9-]+)\?for=', page)
    assert m, "the send page links item pages"
    html = client.get(m.group(1)).get_data(as_text=True)
    crumbs = _crumbs(html)
    assert crumbs and crumbs[0][1].endswith("/send")
    assert crumbs[-1][1].endswith(m.group(1))


def test_llms_txt(client):
    r = client.get("/llms.txt")
    assert r.status_code == 200 and r.mimetype == "text/plain"
    txt = r.get_data(as_text=True)
    assert txt.startswith("# OurBayis")
    assert "never touches or holds guest money" in txt
    assert "/catalog" in txt and "/gift-ideas" in txt and "/sitemap.xml" in txt


def test_robots_cached(client):
    r = client.get("/robots.txt")
    assert r.headers["Cache-Control"] == "public, max-age=3600"
