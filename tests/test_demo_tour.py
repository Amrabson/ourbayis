# -*- coding: utf-8 -*-
"""The public preview's example couple (tools/demo_tour.py, 2026-12-24): exported once here, then looked over as files."""
import json
import os
import re
import subprocess
import sys
from html import unescape
from pathlib import Path
from urllib.parse import unquote

import pytest

BASE = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("preview") / "docs"
    env = {k: v for k, v in os.environ.items() if not k.startswith("OB_")}
    r = subprocess.run([sys.executable, str(BASE / "tools" / "export_static.py"), "--out", str(out), "--only-demo", "--jobs", "2"],
                       cwd=str(BASE), env=dict(env, PYTHONIOENCODING="utf-8"), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-2000:]
    return out


def _read(site, folder):
    return (site / folder / "index.html").read_text(encoding="utf-8")


def _nexts(html):
    return [json.loads(unescape(m)) for m in re.findall(r'data-demo-next="([^"]*)"', html)]


def test_both_sides_in_both_languages(site):
    for root, dash in (("demo", "Thank-yous"), ("he/demo", "תודות")):
        assert dash in _read(site, root + "/dashboard")
        for folder in ("", "/manage", "/left-to-buy", "/questions", "/thank-yous", "/receipts", "/share", "/registry", "/basket",
                       "/basket/order", "/basket/order-sent", "/order-whats-left/price", "/order-whats-left/sent", "/order/sent", "/something-else", "/something-else/sent", "/keilim",
                       "/something-else/set-baking", "/something-else/set-baking/order", "/something-else/set-sent",
                       "/find/asked"):
            html = _read(site, root + folder)
            assert "demo-bar" in html and 'content="noindex' in html, folder
    for root, says in (("demo", "Please pay by "), ("he/demo", "נא לשלם עד ")):   # an order we've sent the total for
        order = _read(site, root + "/order/to-pay")
        assert says in order and 'data-demo-pay="order"' in order and "example.com/pay" not in order
        assert "order/to-pay" in _read(site, root)
    left = _read(site, "demo/left-to-buy")
    assert "We&#39;re ordering these for you" in left and "Floor lamp" in left
    assert "Someone got there first" not in _read(site, "demo/basket")
    assert "Looking for your registry" in _read(site, "demo/dashboard") and "Ask the couple" in _read(site, "demo/find")
    picks = re.findall(r'href="([^"]*demo/something-else/[^"]+)"', _read(site, "demo/something-else"))
    assert len(set(picks)) > 6
    sets = [u for u in picks if "/set-" in u]
    assert len(sets) == 3
    for u in sets:   # a set opens its full price first
        ways = _nexts((site / "demo/something-else" / u / "index.html").resolve().read_text(encoding="utf-8"))[0]
        assert ways["choose"].endswith(u.rstrip("/").rsplit("/", 1)[1] + "/order/") and "set-sent" in ways["send"]
    for u in set(picks) - set(sets):   # an order to the couple, not to an address
        html = (site / "demo/something-else" / u / "index.html").resolve().read_text(encoding="utf-8")
        assert 'name="street"' not in html and "something-else/sent" in " ".join(_nexts(html)[0].values() if _nexts(html) else [])


def test_every_link_and_every_next_page_exists(site):
    """Links into the example, and what its forms open. (The public pages aren't exported here.)"""
    missing = set()
    for page in list(site.glob("demo/**/index.html")) + list(site.glob("he/demo/**/index.html")):
        html = page.read_text(encoding="utf-8")
        assert not re.search(r'(?:href|src|action)="/', html), page
        to = [unescape(u) for u in re.findall(r'(?:href|src|action|data-qr)="([^"#]+)"', html)]
        to += [u for ways in _nexts(html) for u in ways.values()]
        for u in to:
            if "demo/" in u and not u.startswith(("http", "mailto")):
                t = page.parent / u.split("?")[0].split("#")[0]
                if not (t.is_file() or (t / "index.html").is_file()):
                    missing.add((page.parent.relative_to(site).as_posix(), u))
    assert not missing


def test_a_gift_opens_its_own_next_page(site):
    html = _read(site, "demo/registry")
    ways = [w for w in _nexts(html) if "order" in w]
    assert len(ways) >= 10
    for w in ways:
        n = re.search(r"/order/(\d+)/", w["order"]).group(1)
        assert w["buy"].endswith(f"demo/gift/{n}-buy/") and w["cash"].endswith(f"demo/gift/{n}-cash/")
        name = re.search(r'<h1[^>]*>\s*([^<]+?)\s*<', _read(site, f"demo/order/{n}")).group(1)
        assert name in _read(site, f"demo/order/{n}/sent"), n


def test_nothing_real_and_nothing_private(site):
    for page in site.glob("**/index.html"):
        html = page.read_text(encoding="utf-8")
        assert not re.search(r'href="[^"]*paypal\.me', html), page
        for word in ("csrf_token", "form_key", "localhost", "Traceback", "ourbayis/r/chana-moshe", "%2Fr%2Fchana-moshe",
                     '"/r/chana-moshe'):
            assert word not in html, (page, word)
    assert "https://amrabson.github.io/ourbayis/demo/registry/" in _read(site, "demo/share")
    assert "https://amrabson.github.io/ourbayis/he/demo/registry/" in unescape(_read(site, "he/demo/share"))
    assert (site / "demo" / "qr.svg").read_bytes().startswith(b"<?xml")


def test_old_addresses_still_open(site):
    for old in ("sample", "registry", "he/sample", "he/registry"):
        assert "../demo/registry/" in _read(site, old)


def test_the_add_box_has_a_catalog_to_look_in(site):
    for root in ("demo", "he/demo"):
        gifts = json.loads((site / root / "gifts.json").read_text(encoding="utf-8"))
        assert len(gifts) > 300 and all(len(g) == 5 and g[0] for g in gifts)
        for folder in ("/manage", "/first-gifts"):
            to = re.search(r'data-add-box="([^"]*)"', _read(site, root + folder)).group(1)
            assert (site / root / folder.strip("/") / to).is_file()
    assert "Your registry is ready" in _read(site, "demo/first-gifts")
    assert {w for ways in _nexts(_read(site, "demo/new-registry")) for w in ways.values()} == {"../../demo/first-gifts/"}
    assert 'href="../demo/first-gifts/"' in _read(site, "demo")


def test_friends_giving_together(site):
    """Every "Give it with friends" opens the same example, which leads from the start page to the order."""
    for root in ("demo", "he/demo"):
        start, mine = _read(site, root + "/together"), _read(site, root + "/together/mine")
        assert "together/mine/" in str(_nexts(start)) and "together/order/" in str(_nexts(mine))
        assert "together/joined/" in str(_nexts(_read(site, root + "/together/friends")))
        assert f"/{root}/together/friends/" in unquote(re.search(r'href="(https://wa\.me/[^"]+)', mine).group(1))
        joined = _read(site, root + "/together/joined")
        assert 'data-demo-pay="friend"' in joined and "paypal.me" not in joined
        assert "Rivka, Devorah, Shira" in _read(site, root + "/together/order")[:200000].replace(" and Naomi", ", Naomi")
        assert 'href="../../demo/together/"' in _read(site, root + "/something-else/set-baking") or "together/" in str(
            _nexts(_read(site, root + "/something-else/set-baking")))


def test_several_homes_and_remembering(site):
    for root in ("demo", "he/demo"):
        assert "homes/total/" in str(_nexts(_read(site, root + "/homes")))
        total = _read(site, root + "/homes/total")
        assert "homes/sent/" in str(_nexts(total)) and "Rashi 5" in total
        sent = _read(site, root + "/homes/sent")
        assert "Katz, " in sent and "track-" in sent
        dates = _read(site, root + "/remember/dates")
        assert dates.count('name="do" value="off"') == 2 and "rivka@" not in dates
        assert (site / root / "remember/sent/index.html").is_file()
