# -*- coding: utf-8 -*-
"""The Shana Rishonah setup service was removed on 2026-12-13 (owner decision): the old URL only
redirects home, nothing links to it, and the admin lead / bundle pages are gone. The shana_requests
and bundles tables stay in the database untouched."""
import ast
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
from conftest import BASE, create_registry, signup  # noqa: E402
from test_p1 import admin_login  # noqa: E402


def test_old_url_redirects_home_permanently(client):
    r = client.get("/shana-rishonah")
    assert r.status_code == 301
    assert r.headers["Location"] in ("/", "http://localhost/")
    # the form post and the list-remove route are gone with the service
    assert client.post("/shana-rishonah", data={}).status_code in (400, 405)
    assert client.post("/shana-rishonah/list/remove", data={}).status_code in (400, 404, 405)
    assert client.post("/setup-cost/request", data={}).status_code in (400, 404, 405)


PUBLIC = ["/", "/catalog", "/how-it-works", "/guides", "/guides/sizes-plugs-delivery", "/setup-cost",
          "/contact", "/terms", "/privacy", "/checklist", "/build-my-list", "/about", "/advertise"]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_no_public_page_links_to_the_service(client, lang):
    for path in PUBLIC:
        html = client.get(f"{path}?lang={lang}").get_data(as_text=True)
        assert "shana-rishonah" not in html, (path, lang)
        assert "#pkg-" not in html, (path, lang)
        assert "Shana Rishonah" not in html, (path, lang)


def test_dashboard_has_no_arrival_card(client):
    signup(client)
    create_registry(client)
    for lang in ("en", "he"):
        html = client.get(f"/dashboard?lang={lang}").get_data(as_text=True)
        assert "shana-rishonah" not in html and "shana-offer" not in html


def test_guides_use_no_service_cta(app_module):
    import guides
    assert "shana" not in guides._CTAS
    assert all(g.get("cta") in guides._CTAS for g in guides.GUIDES if g.get("cta"))


def test_admin_lead_and_bundle_pages_are_gone(client, app_module):
    admin_login(client)
    for path in ("/admin/leads.csv", "/admin/bundles", "/admin/bundles/new", "/admin/lead/1"):
        assert client.get(path).status_code == 404, path
    html = client.get("/admin").get_data(as_text=True)
    assert "shana" not in html.lower() and "Bundles" not in html
    assert "Shana" not in client.get("/admin/insights").get_data(as_text=True)


def test_terms_and_privacy_have_no_service_text(client):
    for path in ("/terms", "/privacy"):
        assert "Shana Rishonah" not in client.get(path).get_data(as_text=True), path
        assert "שנה ראשונה" not in client.get(f"{path}?lang=he").get_data(as_text=True), path
    import i18n
    assert not [k for k in list(i18n.T_EN) + list(i18n.T_HE) if k.startswith(("terms_shana", "shana_", "dash_shana"))]


def test_contact_topics_have_no_service_option(client):
    html = client.get("/contact").get_data(as_text=True)
    select = html[html.index('<select name="topic">'):]
    select = select[:select.index("</select>")]
    assert 'value="shana"' not in select and select.count("<option") == 4


def test_static_export_page_list_has_no_service_path():
    src = open(os.path.join(BASE, "tools", "export_static.py"), encoding="utf-8").read()
    tree = ast.parse(src)
    pages = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                 and getattr(n.targets[0], "id", "") == "PAGES")
    paths = ast.literal_eval(pages)
    assert "/shana-rishonah" not in paths and not any("shana" in v for v in paths.values())
    shots = open(os.path.join(BASE, "tools", "screenshots.py"), encoding="utf-8").read()
    assert "shana" not in shots


def test_sitemap_and_tracked_endpoints_have_no_service(client, app_module):
    assert "shana-rishonah" not in client.get("/sitemap.xml").get_data(as_text=True)
    assert "shana" not in app_module.PUBLIC_VIEW_ENDPOINTS
    assert "shana" not in app_module.INSIGHT_ENDPOINT_NAMES
