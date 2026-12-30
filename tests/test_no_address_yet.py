# -*- coding: utf-8 -*-
"""A gift we're asked to order for a couple that hasn't given an address yet (2026-12-27). The guest was told it goes "to the address they
gave us", the couple's own page put a payment link first, and we heard nothing about it until the order's page was open."""
import re
from html import unescape

import pytest

import i18n
from conftest import get_csrf, get_form_key
from test_basket_order import _admin, _mails, _open, _post, _reqs, _send, shop  # noqa: F401  (a fixture)
from test_p2 import _db

HAVE = {"en": "at the address they gave us", "he": "בכתובת שמסרו לנו"}
NONE = {"en": "an address yet", "he": "עוד אין לנו"}
ASKED = {"en": "There's no delivery address on your registry yet", "he": "עוד אין כתובת למשלוח ברשימה שלכם"}
OWNER = "owner@example.com"


@pytest.fixture
def homeless(shop, app_module, monkeypatch):  # noqa: F811
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", OWNER)
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "")
    _run("UPDATE registries SET delivery_note='', delivery_note_he=''")
    return shop


def _run(sql, *args):
    db = _db()
    db.execute(sql, args)
    db.commit()


def _couples_mail():
    return _db().execute("SELECT * FROM mail_outbox WHERE to_addr='a@b.com' ORDER BY id").fetchall()


def _to(addr):
    return [m["body"] for m in _mails() if m["to_addr"] == addr]


@pytest.mark.parametrize("lang", ["en", "he"])
@pytest.mark.parametrize("address", ["", "12 Rechov Yafo"])
def test_the_guest_is_told_how_it_stands(homeless, lang, address):
    guest, slug, ids = homeless
    _run("UPDATE registries SET delivery_note=?", address)       # typed in English only: a Hebrew reader's couple has one too
    said, not_said = (HAVE, NONE) if address else (NONE, HAVE)
    guest.get("/?lang=" + lang)
    one = unescape(guest.get(f"/concierge/t-kettle?reg={slug}&ri={ids['Kettle']}&lang={lang}").get_data(as_text=True))
    many = _post(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"], _open(guest, slug, [ids["Kettle"], ids["Platta"]], lang))
    for page in (one, unescape(many.get_data(as_text=True))):
        where = page.split('class="conc-dest"')[1].split("</p>")[0]
        assert said[lang] in where and not_said[lang] not in where
    for pick in ([ids["Kettle"]], [ids["Platta"], ids["Towels"]]):
        _send(guest, slug, pick, ["order"] * len(pick), page=_open(guest, slug, pick, lang))
    single, several = _to("aunt@example.com")[:2]
    for body in (single, several):
        assert said[lang] in body and not_said[lang] not in body


def test_the_couple_is_asked_for_it_after_a_basket_too(homeless):
    guest, slug, ids = homeless
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    body = _to("a@b.com")[-1]
    assert "Kettle" in body and ASKED["en"] in body and "/registry/edit#delivery" in body
    _send(guest, slug, [ids["Towels"], ids["Lamp"]], ["buy", "cash"])      # nothing for us to order: the guests' pages say it, not this email
    assert "Towels" in _to("a@b.com")[-1] and ASKED["en"] not in _to("a@b.com")[-1]


def test_a_basket_for_a_couple_with_an_address_asks_nothing(shop):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    assert ASKED["en"] not in _to("a@b.com")[-1]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_it_is_the_couples_next_step(homeless, client, lang):
    guest, slug, ids = homeless
    t = i18n.T_HE if lang == "he" else i18n.T_EN

    def step():
        page = unescape(client.get("/dashboard?lang=" + lang).get_data(as_text=True))
        return page.split('class="dash-next"')[1].split("</div>")[0] if 'class="dash-next"' in page else ""
    assert t["next_address_t"] not in step()
    _send(guest, slug, [ids["Kettle"]], ["order"])
    assert t["next_address_t"] in step() and "Aunt Rivka" in step() and "/registry/edit#delivery" in step()
    _run("UPDATE registries SET closed_at='2026-01-01'")                    # closed to guests, and the gift is still to come
    assert t["next_address_t"] in step()
    _run("UPDATE registries SET delivery_note='12 Rechov Yafo'")
    assert t["next_address_t"] not in step()
    _run("UPDATE registries SET delivery_note='', closed_at=NULL")
    _run("UPDATE concierge_requests SET status='cancelled'")
    assert t["next_address_t"] not in step()


def test_whoever_orders_it_knows_too(homeless, app_module):
    guest, slug, ids = homeless
    _send(guest, slug, [ids["Kettle"]], ["order"])
    assert "no delivery address yet" in _to(OWNER)[-1]
    _run("UPDATE concierge_requests SET status='paid'")
    admin = _admin(app_module)
    todo = admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    assert "paid, but the couple gave no address" in todo and "paid: order it" not in todo
    assert "Paid, but the couple gave no address" in admin.get("/admin").get_data(as_text=True)
    _run("UPDATE registries SET delivery_note_he='רחוב יפו 12'")
    assert "paid: order it" in admin.get("/admin/concierge?todo=1").get_data(as_text=True)
    assert _reqs()[0]["status"] == "paid"


def test_a_gift_to_any_other_address_is_as_before(homeless, client, app_module):
    guest, _slug, _ids = homeless
    page = guest.get("/concierge/t-kettle?lang=en").get_data(as_text=True)
    guest.post("/concierge/t-kettle", data=dict(csrf_token=get_csrf(page), guest_name="Dan", guest_email="dan@example.com", recipient_name="Rivka",
                                                street="Herzl 12", city="Haifa", currency="USD", consent="1"))
    assert "Herzl 12" in _to("dan@example.com")[-1] and "Herzl 12" in _to(OWNER)[-1]
    _run("UPDATE concierge_requests SET status='paid'")
    assert "paid: order it" in _admin(app_module).get("/admin/concierge?todo=1").get_data(as_text=True)


@pytest.mark.parametrize("lang,back", [("en", "Back to the registry"), ("he", "חזרה לרשימה")])
def test_after_ordering_the_guest_goes_back_to_the_couple(shop, lang, back):  # noqa: F811
    """Not to the gift in the shop, under the shop's menu; and an arrow back points back."""
    guest, slug, ids = shop
    guest.get("/?lang=" + lang)
    page = guest.get(f"/concierge/t-kettle?reg={slug}&ri={ids['Kettle']}").get_data(as_text=True)
    r = guest.post(f"/concierge/t-kettle?reg={slug}&ri={ids['Kettle']}", data=dict(
        csrf_token=get_csrf(page), form_key=get_form_key(page), reg=slug, ri=ids["Kettle"], guest_name="Dan",
        guest_email="dan@example.com", currency="USD", consent="1"))
    assert r.status_code == 302
    page = guest.get("/concierge/thanks").get_data(as_text=True)
    links = page.split("conc-sum-total")[1].split("</section>", 1)[1].split("</section>")[0]
    assert f'href="/r/{slug}"' in links and back in links and "/catalog/t-kettle" not in links
    assert 'class="cat-bar' not in page
    assert links.index("→" if lang == "he" else "←") < links.index(back)
    track = page.split('href="/o/')[1].split('"')[0]
    assert 'class="cat-bar' not in guest.get("/o/" + track).get_data(as_text=True)


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_button_is_for_the_address(homeless, app_module, lang):
    """The email asks for one thing, and its only button opened the dashboard (2026-12-29)."""
    guest, slug, ids = homeless
    T = i18n.T_HE if lang == "he" else i18n.T_EN
    _run("UPDATE users SET lang=?", lang)
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    admin, first = _admin(app_module), _reqs()[0]["id"]
    admin.post(f"/admin/concierge/{first}/status", data=dict(status="paid", csrf_token=get_csrf(
        admin.get(f"/admin/concierge/{first}").get_data(as_text=True))))
    reserved, paid = _couples_mail()
    assert paid["subject"] == T["mail_order_paid_subj"] and "Kettle" in paid["body"] and "{" not in paid["body"]
    for mail in (reserved, paid):
        buttons = re.findall(r'<a href="([^"]+)" style="display:inline-block[^>]*>([^<]+)</a>', mail["body_html"])
        assert [label for _url, label in buttons] == [T["mail_btn_address"], T["mail_btn_dashboard"]]
        assert buttons[0][0].endswith("/registry/edit" + ("?lang=he" if lang == "he" else "") + "#delivery")
        assert mail["body_html"].count("#delivery") == 1 and buttons[0][0] in mail["body"]      # the text version still says where


def test_when_the_last_gift_is_taken_the_button_adds_more(shop):  # noqa: F811
    guest, slug, ids = shop
    _run("DELETE FROM registry_items WHERE name != 'Kettle'")
    _send(guest, slug, [ids["Kettle"]], ["buy"])
    html = _couples_mail()[-1]["body_html"]
    assert html.index(i18n.T_EN["mail_btn_add_more"]) < html.index(i18n.T_EN["mail_btn_dashboard"])
