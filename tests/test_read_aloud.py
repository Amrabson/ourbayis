# -*- coding: utf-8 -*-
"""The couple's pages for somebody who hears them (2026-12-31). A screen reader can go from button to button, and the overview had "It arrived",
"Mark thanked" and "Cancel reservation" once for every gift, with nothing to tell which gift. Also: what a button opens comes after it, and
"Copied!" is said aloud."""
import collections
import json
import re
import shutil
import sqlite3
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

from conftest import add_item, create_registry, get_csrf, get_form_key, signup
from test_calendar import _db

ROOT = Path(__file__).resolve().parent.parent


class _Buttons(HTMLParser):
    """(what it's called, where it sends) of every button that sends a form."""

    def __init__(self, html):
        super().__init__()
        self.found, self._form, self._now = [], ("", []), None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self._form = (a.get("action") or "", [])
        elif tag == "input" and a.get("type") == "hidden" and a.get("name") not in ("csrf_token", "form_key", "seen"):
            self._form[1].append((a.get("name"), a.get("value")))
        elif tag == "button" and a.get("type") != "button":
            self._now = [a.get("aria-label"), "", self._form[0], self._form[1], (a.get("name"), a.get("value"))]

    def handle_data(self, data):
        if self._now:
            self._now[1] += data

    def handle_endtag(self, tag):
        if tag == "button" and self._now:
            label, words, action, hidden, own = self._now
            self.found.append((" ".join((label or words).split()), (action, tuple(hidden), own), " ".join(words.split())))
            self._now = None
        elif tag == "form":
            self._form = ("", [])


def _alike(html):
    """Names that stand on more than one button, where the buttons do different things."""
    does = collections.defaultdict(set)
    for name, what, _words in _Buttons(html[html.index("<main"):]).found:
        does[name].add(what)
    return sorted(n for n, w in does.items() if len(w) > 1)


@pytest.fixture
def busy(client, app_module):
    """A registry with gifts at every stage: reserved, on the way, arrived, thanked, money, a part of a gift."""
    signup(client)
    create_registry(client, couple="Shira & Uri")
    for n in range(1, 7):
        add_item(client, name="Gift %d" % n, price_nis="300", url="https://example.com/%d" % n)
    db = _db()
    db.row_factory = sqlite3.Row
    db.execute("UPDATE registries SET visibility='public', paypal_url='https://paypal.me/example'")
    db.execute("UPDATE registry_items SET chip_in=1 WHERE name='Gift 6'")
    db.commit()
    slug = db.execute("SELECT slug FROM registries").fetchone()[0]
    items = [r[0] for r in db.execute("SELECT id FROM registry_items ORDER BY id")]
    tokens = []
    for n, item in enumerate(items):
        for who in ("Rivka", "Leah"):
            if n < 5 and who == "Leah":
                continue
            guest = app_module.app.test_client()
            page = guest.get(f"/r/{slug}").get_data(as_text=True)
            how = dict(give="chip", chip_amount="50") if n == 5 else dict(give="buy")
            r = guest.post(f"/r/{slug}/claim/{item}", data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page), guest_name=who,
                                                                guest_email=who.lower() + "@example.com", **how))
            tokens.append(r.headers["Location"].split("?")[0])
    for amount in ("180", "360"):
        guest = app_module.app.test_client()
        page = guest.get(f"/r/{slug}").get_data(as_text=True)
        r = guest.post(f"/r/{slug}/cash", data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page), guest_name="Rivka", amount=amount, currency="ILS"))
        tokens.append(r.headers["Location"].split("?")[0])
    for n, status in enumerate(("reserved", "reserved", "reported", "reported", "received")):
        db.execute("UPDATE claims SET status=? WHERE item_id=?", (status, items[n]))
    db.commit()
    yield dict(slug=slug, items=items, tokens=tokens, db=db)
    db.close()


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_button_on_the_overview_says_which_gift(client, busy, lang):
    page = client.get(f"/dashboard?lang={lang}").get_data(as_text=True)
    assert page.count("/confirm\"") >= 4   # (there is something to mix up)
    assert not _alike(page)
    names = [name for name, _what, _words in _Buttons(page).found]
    for name, _what, words in _Buttons(page).found:
        assert name.startswith(words), (name, words)   # who says "click It arrived" is understood
    assert any(n.endswith("— Leah, ₪50 toward Gift 6" if lang == "en" else "— Leah, ₪50 עבור Gift 6") for n in names), names


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_button_on_the_thank_yous_says_whose(client, busy, lang):
    db = busy["db"]
    db.execute("UPDATE claims SET status='received'")
    db.execute("UPDATE claims SET thanked=1 WHERE item_id IN (?, ?)", busy["items"][:2])
    db.commit()
    for who in ("Malky", "Esty"):
        guest = client.application.test_client()
        html = guest.get(f"/r/{busy['slug']}").get_data(as_text=True)
        guest.post(f"/r/{busy['slug']}/bracha", data=dict(csrf_token=get_csrf(html), guest_name=who, message="Mazel tov"))
        html = client.get("/dashboard/thanks").get_data(as_text=True)
        client.post("/dashboard/thanks/outside", data=dict(csrf_token=get_csrf(html), giver_name=who, gift="A bowl", lang="en"))
    page = client.get(f"/dashboard/thanks?lang={lang}").get_data(as_text=True)
    assert page.count("/thanked\"") >= 4 and page.count("bracha-note") == 2
    assert not _alike(page)
    for name, _what, words in _Buttons(page).found:
        assert name.startswith(words), (name, words)


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_button_on_the_questions_says_whose(client, busy, lang):
    for who in ("Malky", "Esty"):
        guest = client.application.test_client()
        html = guest.get(f"/r/{busy['slug']}/ask").get_data(as_text=True)
        guest.post(f"/r/{busy['slug']}/ask", data=dict(csrf_token=get_csrf(html), form_key=get_form_key(html), guest_name=who, body="Which colour?"))
    page = client.get(f"/registry/questions?lang={lang}").get_data(as_text=True)
    assert page.count('class="ask-item"') == 2
    assert not _alike(page)
    for name, _what, words in _Buttons(page).found:
        assert name.startswith(words), (name, words)


def test_a_name_with_a_quote_mark_stays_in_its_label(client, busy):
    busy["db"].execute("UPDATE claims SET guest_name=?", ('Rivka "Riki" <b>',))
    busy["db"].commit()
    page = client.get("/dashboard?lang=en").get_data(as_text=True)
    assert "<b>" not in page
    assert any(name.startswith('It arrived — Rivka "Riki" <b>, Gift') for name, _w, _x in _Buttons(page).found)


def test_what_change_opens_comes_after_it(client, busy):
    """On a phone "Change" unfolds a gift's controls. They stood before it on the page, so the next thing after it was the next gift."""
    page = client.get("/registry/items?lang=en").get_data(as_text=True)
    row = page[page.index('class="mine-row"'):]
    row = row[:row.index("</form>")]
    opener = row.index("data-mine-open")
    assert all(row.index(x) > opener for x in ('name="qty_wanted"', 'name="priority"', 'name="delete"'))
    assert row.index("mine-info") < opener


@pytest.mark.parametrize("lang", ["en", "he"])
def test_who_can_see_the_registry_is_a_question_with_three_answers(client, busy, lang):
    page = client.get(f"/registry/edit?lang={lang}").get_data(as_text=True)
    group = re.search(r'<div class="visibility-radios"([^>]*)>', page).group(1)
    assert 'role="radiogroup"' in group and re.search(r'aria-label="[^"]+"', group)


def test_headings_on_the_page_of_a_money_gift(client, busy):
    page = client.application.test_client().get(busy["tokens"][-1] + "?lang=en").get_data(as_text=True)
    heads = [int(n) for n in re.findall(r"<h([1-6])", page[page.index("<main"):page.index("</main>")])]
    assert heads[0] == 1 and all(b <= a + 1 for a, b in zip(heads, heads[1:])), heads


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_copied_is_said_and_goes_away_again():
    """Tapped twice, the button stayed "Copied!" for good. And nothing told a screen reader that it worked."""
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    code = js[js.index("  // A button that copies says so"):js.index("  // copy-link buttons")]
    script = """
var timers = [], document = { body: { kids: [], appendChild: function (x) { this.kids.push(x); } },
  createElement: function () { return { setAttribute: function (k, v) { this[k] = v; } }; } };
function setTimeout(f, ms) { timers.push([ms, f]); return timers.length; }
function clearTimeout(n) { if (n) timers[n - 1] = null; }
function button(box) { return { textContent: "Copy link", getAttribute: function () { return "Copied"; }, closest: function () { return box; } }; }
%s
var b = button(null), seen = [];
copied(b); seen.push(b.textContent); copied(b); seen.push(b.textContent);
timers.slice().sort(function (x, y) { return (x ? x[0] : 0) - (y ? y[0] : 0); }).forEach(function (t) { if (t) t[1](); });
seen.push(b.textContent, document.body.kids.length, document.body.kids[0].role, document.body.kids[0].textContent);
var box = { kids: [], appendChild: function (x) { this.kids.push(x); } };
copied(button(box)); seen.push(box.kids.length);   // in a window that covers the page, the rest of the page is silent
console.log(JSON.stringify(seen));
""" % code
    r = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == ["Copied", "Copied", "Copy link", 1, "status", "Copied", 1]
    assert 'prompt("Copy:"' not in js   # (English on a Hebrew page)


def test_a_link_somebody_typed_doesnt_run_off_the_page():
    """The page doesn't move sideways (overflow-x: clip), so what's wider than the screen can't be read."""
    css = (ROOT / "static" / "style.css").read_text(encoding="utf-8")
    assert re.search(r"^body \{ overflow-wrap: break-word; \}", css, re.M)
    rule = re.search(r'^bdi, ([^{]*)\{([^}]*)\}', css, re.M)
    assert '[dir="auto"]' in rule.group(1) and ".gift-want" in rule.group(1) and "overflow-wrap: anywhere" in rule.group(2)
    assert css.index(rule.group(0)) < css.index("/* On paper")
