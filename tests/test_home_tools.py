# -*- coding: utf-8 -*-
"""Fewer doors (2026-12-26): one planning page, one place for gift ideas, how a guest gives. And no numbered steps."""
import re
from html import escape

import i18n


def html_escape(s):
    return escape(s, quote=True).replace("&#x27;", "&#39;").replace("&quot;", "&#34;")


def test_the_homepage_leads_with_us_ordering(client):
    for lang in ("en", "he"):
        table = i18n.T_EN if lang == "en" else i18n.T_HE
        html = client.get(f"/?lang={lang}").get_data(as_text=True)
        give = html.split('<section class="hx-give"', 1)[1].split("</section>", 1)[0]
        at = [give.index(html_escape(table[k])) for k in ("how_order_t", "how_buy_t", "how_cash_t")]
        assert at == sorted(at) and 'class="is-us"' in give
        assert 'href="/checklist"' in html and 'class="hx-more"' not in html


def test_each_page_has_one_door(client):
    """The planning and browsing pages that became part of another aren't linked from anywhere people start."""
    for path in ("/", "/about", "/catalog", "/guides", "/gift-ideas", "/checklist", "/how-it-works", "/send"):
        hrefs = set(re.findall(r'href="(/[^"#?]*)', client.get(path).get_data(as_text=True)))
        assert not hrefs & {"/setup-cost", "/collections"}, path
    foot = client.get("/about").get_data(as_text=True).split("<footer", 1)[1]
    links = re.findall(r'<nav class="footer-links".*?</nav>', foot, re.S)
    assert len(links) == 3 and all(4 <= n.count("<a ") <= 6 for n in links)
    assert "/checklist" in links[0] and "/find" in links[1] and "/privacy" in links[2]


def test_no_numbered_how_it_works_steps(client):
    for path in ("/", "/signup", "/how-it-works"):
        for lang in ("en", "he"):
            html = client.get(f"{path}?lang={lang}").get_data(as_text=True)
            for old in ("hx-step", "next-n", "route-num"):
                assert old not in html, (path, lang, old)


def test_wording():
    assert "paste a link" in i18n.T_EN["how_couples_b"]


def test_the_picture_rows_are_lower_down(client):
    """The owner likes these two rows (2026-12-27): keep them, after how a guest gives and the brands."""
    for lang in ("en", "he"):
        table = i18n.T_EN if lang == "en" else i18n.T_HE
        html = client.get(f"/?lang={lang}").get_data(as_text=True)
        assert html.index('class="hx-give"') < html.index('class="hx-brands"') < html.index('class="hx-feature"') < html.index("hx-faq")
        rows = html.split('<section class="hx-feature', 1)[1].split('class="faq-sec', 1)[0]
        assert table["home_tools_fund_t"] in rows and table["give_cash_t"] in rows and 'class="hx-ui-pic"' in rows
        assert "{got}" not in rows and "{price}" not in rows
