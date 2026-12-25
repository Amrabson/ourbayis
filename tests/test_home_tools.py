# -*- coding: utf-8 -*-
"""Homepage planning links, and no numbered steps."""
import re

import i18n


def test_planning_links_in_both_languages(client):
    for lang, table in (("en", i18n.T_EN), ("he", i18n.T_HE)):
        html = client.get(f"/?lang={lang}").get_data(as_text=True)
        nav = html.split('<nav class="hx-more"', 1)[1].split("</nav>", 1)[0]
        assert table["home_more"] in nav
        hrefs = re.findall(r'<a href="([^"]+)"', nav)
        assert hrefs == ["/build-my-list", "/setup-cost", "/checklist", "/compare", "/gift-ideas"]
        assert all(client.get(h).status_code == 200 for h in hrefs)


def test_no_numbered_how_it_works_steps(client):
    for path in ("/", "/signup", "/how-it-works"):
        for lang in ("en", "he"):
            html = client.get(f"{path}?lang={lang}").get_data(as_text=True)
            for old in ("hx-step", "next-n", "route-num"):
                assert old not in html, (path, lang, old)


def test_keys_in_both_languages_and_wording():
    keys = [k for k in i18n.T_EN if k.startswith("home_tools_")]
    assert keys and all(k in i18n.T_HE for k in keys)
    assert "Shabbat" not in " ".join(i18n.T_EN[k] for k in keys)
    assert "paste a link" in i18n.T_EN["how_couples_b"]
