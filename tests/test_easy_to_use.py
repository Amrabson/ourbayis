"""Easier to use (2026-12-25): one box to add a gift, five places in the couple's menu, a set-up that asks four things,
settings that fold, an empty dashboard that only helps you start, and a gift window that opens on the choice."""
import re
from html import unescape

import pytest

import i18n
from conftest import create_registry, get_csrf, signup
from test_p2 import _db


@pytest.fixture
def couple(client):
    signup(client)
    create_registry(client)
    return client


def _get(client, path):
    r = client.get(path, headers={"X-Requested-With": "fetch"} if path.startswith("/registry/add") else {})
    assert r.status_code == 200, path
    return r.get_data(as_text=True)


def _add(client, text, **kw):
    return client.post("/registry/add", data=dict(csrf_token=get_csrf(_get(client, "/registry/items")), text=text), **kw)


# ---------------------------------------------------------------- the add box
def test_box_is_on_the_gifts_page_and_on_an_empty_dashboard_only(couple):
    for lang in ("en", "he"):
        for path in ("/registry/items", "/dashboard"):
            html = _get(couple, f"{path}?lang={lang}")
            assert html.count("data-add-box=") == 1 and i18n.t("add_label", lang) in html
    _db_exec("INSERT INTO registry_items (registry_id, name, category, qty_wanted) SELECT id, 'Kettle', 'kitchen', 1 FROM registries")
    assert "data-add-box=" not in _get(couple, "/dashboard") and "data-add-box=" in _get(couple, "/registry/items")


def _db_exec(sql, *args):
    db = _db()
    db.execute(sql, args)
    db.commit()


def test_matches_while_typing(couple):
    html = _get(couple, "/registry/add?q=kettle")
    n = int(re.search(r'data-count="(\d+)"', html).group(1))
    assert 1 <= n <= 6 and html.count('name="catalog_id"') == n
    assert 'name="name" value="Kettle"' in html                       # and "as you wrote it", with a capital
    assert "<html" not in html                                        # a fragment, not a page
    nothing = _get(couple, "/registry/add?q=trampoline")
    assert 'data-count="0"' in nothing and 'value="Trampoline"' in nothing
    assert "<li" not in _get(couple, "/registry/add?q=")
    assert "<b>x" not in _get(couple, "/registry/add?q=<b>x</b>")


def test_what_is_on_the_registry_says_so_in_the_matches(couple):
    cid = re.search(r'name="catalog_id" value="(\d+)"', _get(couple, "/registry/add?q=kettle")).group(1)
    couple.post("/registry/items/add", data=dict(csrf_token=get_csrf(_get(couple, "/registry/items")), catalog_id=cid))
    html = _get(couple, "/registry/add?q=kettle")
    assert f'name="catalog_id" value="{cid}"' not in html and 'aria-disabled="true"' in html


def test_a_name_goes_to_the_catalog_matches(couple):
    r = _add(couple, "  platta ")
    assert r.status_code == 302 and r.headers["Location"].endswith("/registry/items?q=platta#add-more")
    html = _get(couple, "/registry/items?q=platta")
    assert 'class="catalog-card"' in html
    assert 'class="catalog-card"' not in _get(couple, "/registry/items")      # the whole catalog has its own page


def test_a_link_is_looked_up_also_with_words_before_it(couple, app_module, monkeypatch):
    seen = []
    monkeypatch.setattr(app_module, "_lookup_link", lambda link: seen.append(link) or "ok")
    _add(couple, "https://shop.example.co.il/p/1")
    _add(couple, "Look at this lamp https://shop.example.co.il/p/2")
    _add(couple, "https://shop.example.co.il/p/3\nhttps://shop.example.co.il/p/4")
    assert seen == [f"https://shop.example.co.il/p/{n}" for n in (1, 2, 3)]
    assert i18n.t("add_one_link", "en") in unescape(_get(couple, "/registry/items?lang=en"))


def test_a_list_opens_the_review(couple):
    r = _add(couple, "kettle\n2 towels\npillows")
    html = r.get_data(as_text=True)
    assert r.status_code == 200 and "towels" in html and 'action="/registry/items/paste' in html


def test_nothing_typed_goes_back_quietly(couple):
    assert _add(couple, "   ").headers["Location"].endswith("/registry/items#add-more")


def test_the_matches_are_never_a_page_of_their_own(couple):
    assert couple.get("/registry/add").headers["Location"].endswith("/registry/items#add-more")
    assert couple.get("/registry/add?q=kettle").headers["Location"].endswith("/registry/items?q=kettle#add-more")


def test_box_needs_a_registry_and_an_account(client):
    assert "/login" in client.get("/registry/add?q=kettle").headers["Location"]
    signup(client)
    assert client.get("/registry/add?q=kettle").headers["Location"].endswith("/registry/new")


def test_own_gift_added_in_place(couple):
    page = _get(couple, "/registry/items?lang=en")
    r = couple.post("/registry/items/add", data=dict(csrf_token=get_csrf(page), name="Trampoline"),
                    headers={"X-Requested-With": "fetch", "Accept": "application/json"})
    d = r.get_json()
    assert d["ok"] and d["count"] == 1 and "Trampoline" in d["row"] and d["message"] == "On your registry: Trampoline"


# ---------------------------------------------------------------- the couple in the shop
def test_shop_shows_how_many_are_on_the_registry(couple, app_module):
    bar = re.search(r'<div class="basket-bar reg-bar"[^>]*>', _get(couple, "/catalog")).group(0)
    assert "hidden" in bar                                            # nothing on it yet: app.js shows it with the first
    _db_exec("INSERT INTO registry_items (registry_id, name, category, qty_wanted) SELECT id, 'Kettle', 'kitchen', 1 FROM registries")
    html = _get(couple, "/catalog?lang=en")
    assert '<div class="basket-bar reg-bar" id="reg-bar">' in html and "<span data-reg-n>1</span>" in html
    assert 'id="reg-bar"' not in _get(couple, "/registry/items") and 'id="reg-bar"' not in _get(couple, "/dashboard")
    assert 'id="reg-bar"' not in app_module.app.test_client().get("/catalog").get_data(as_text=True)


# ---------------------------------------------------------------- set-up and settings
def test_setup_shows_four_questions(client):
    signup(client)
    html = _get(client, "/registry/new?lang=en")
    form = html.split('class="stack-form"')[1].split("</form>")[0]
    in_view = re.sub(r"<details.*?</details>", "", form, flags=re.S)
    assert re.findall(r'<(?:input|select|textarea)[^>]* name="(\w+)"', in_view.replace('type="hidden" name', 'type="hidden" x')) == \
        ["couple_names", "event_type", "event_date", "city"]
    for later in ('name="title"', 'name="message"', 'name="title_he"', 'name="hd_day"'):
        assert later in form


def test_settings_fold_and_say_how_they_stand(couple):
    html = unescape(_get(couple, "/registry/edit?lang=en"))
    parts = dict(re.findall(r'<details class="rform-sec[^"]*" id="(rf-\w+)"( open)?', html))
    assert list(parts) == ["rf-details", "rf-delivery", "rf-payment", "rf-cover", "rf-prefs", "rf-visibility", "rf-close"]
    assert not any(parts.values())
    now = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r'<span class="rform-now"[^>]*>(.*?)</span>', html)]
    assert now[1:3] == ["Nothing yet", "Off: guests can only buy from a store"] and now[-1] == "Anyone with the link"
    _db_exec("UPDATE registries SET paypal_url='https://paypal.me/x', bit_url='https://bitpay.co.il/app/me/x', delivery_note='Call first'")
    html = unescape(_get(couple, "/registry/edit?lang=en"))
    now = re.findall(r'<span class="rform-now"[^>]*>(.*?)</span>', html)
    assert now[1:3] == ["Filled in", "PayPal, Bit or PayBox"]


def test_a_settings_error_opens_everything(couple):
    page = _get(couple, "/registry/edit")
    html = couple.post("/registry/edit", data=dict(csrf_token=get_csrf(page), title="", couple_names="")).get_data(as_text=True)
    assert re.search(r'id="rf-details" open', html) and re.search(r'id="rf-payment" open', html)


# ---------------------------------------------------------------- the dashboard
def test_empty_dashboard_only_helps_you_start(couple):
    html = _get(couple, "/dashboard?lang=en")
    assert "Your registry is ready" in html and 'id="packs-h"' in html
    for later in ('class="dash-next"', 'class="dash-line"', 'id="dash-share"', "checklist-panel", "dash-more"):
        assert later not in html, later


# ---------------------------------------------------------------- the guest's gift window
def test_gift_window_asks_first_and_folds_the_rest(couple, app_module):
    _db_exec("INSERT INTO registry_items (registry_id, name, category, qty_wanted, price_nis, url, store, kind, variant)"
             " SELECT id, 'Kettle', 'kitchen', 1, 199, 'https://ksp.co.il/web/item/1', 'KSP', 'product', 'the blue one' FROM registries")
    _db_exec("UPDATE registries SET paypal_url='https://paypal.me/x', visibility='public'")
    slug = _db().execute("SELECT slug FROM registries").fetchone()[0]
    html = app_module.app.test_client().get(f"/r/{slug}?lang=en").get_data(as_text=True)
    dlg = html.split('<dialog class="modal" id="claim-')[1].split("</dialog>")[0]
    fold = re.search(r'<details class="modal-about">.*?</details>', dlg, re.S).group(0)
    assert "About this gift" in fold and 'class="store-link"' in fold and i18n.t("affiliate_note", "en") in unescape(fold)
    seen = dlg.replace(fold, "")
    assert "the blue one" in seen and "the blue one" not in fold       # what the couple asked for stays in view
    assert 'class="store-link"' not in seen and "How would you like to give it?" in seen and 'value="order"' in seen
