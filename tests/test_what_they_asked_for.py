# -*- coding: utf-8 -*-
"""The colour, size or model a couple asks for ("They'd like: white, 160×200"), wherever somebody buys the gift (2026-12-29). It stood on the
registry and on one gift's page only: not in the basket, nor on its page with the links to the stores, and when a guest had us order the
gift, we were never told. Also: the couple changes the gift after a guest reserved it."""
import re
from html import unescape

import pytest

import i18n
from conftest import get_csrf, get_form_key
from test_basket_order import _admin, _mails, _open, _post, _reqs, _send, shop  # noqa: F401  (a fixture)
from test_concierge_link import _link_post, _own_item_registry
from test_own_order import _order
from test_p2 import _db
from test_two_phones import fields

WANT = "White, 160×200"
LABEL = {"en": "They&#39;d like:", "he": "הם מבקשים:"}
OWNER = "owner@example.com"


def text(r):
    return r.get_data(as_text=True)


def run(sql, *args):
    db = _db()
    db.execute(sql, args)
    db.commit()


def want(item_id, words=WANT):
    run("UPDATE registry_items SET variant=? WHERE id=?", words, item_id)


@pytest.fixture
def owner(app_module, monkeypatch):
    monkeypatch.setattr(app_module, "NOTIFY_EMAIL", OWNER)
    monkeypatch.setattr(app_module, "CONCIERGE_TO", "")


def to(addr):
    return [m["body"] for m in _mails() if m["to_addr"] == addr]


# ---- a guest who buys it

@pytest.mark.parametrize("lang", ["en", "he"])
def test_in_the_basket_and_on_its_page(shop, lang):  # noqa: F811
    guest, slug, ids = shop
    want(ids["Towels"])
    page = _open(guest, slug, [ids["Kettle"], ids["Towels"]], lang)
    assert page.count(LABEL[lang]) == 1 and WANT in page.split(LABEL[lang])[1][:60]
    r = _post(guest, slug, [ids["Kettle"], ids["Towels"]], ["buy", "buy"], page=page)
    done = text(guest.get(r.location))
    assert "/b/" in r.location and done.count(LABEL[lang]) == 1 and WANT in done
    T = i18n.T_HE if lang == "he" else i18n.T_EN
    mail = to("aunt@example.com")[-1]
    assert T["mail_guest_want_many"].strip() in mail and WANT not in mail      # an email never carries what the couple typed


def test_one_gift_says_it_in_the_email(shop):  # noqa: F811
    guest, slug, ids = shop
    want(ids["Towels"])
    for name, said in (("Towels", True), ("Kettle", False)):
        page = text(guest.get(f"/r/{slug}"))
        guest.post(f"/r/{slug}/claim/{ids[name]}", data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page), guest_name="Aunt",
                                                            guest_email="aunt@example.com", give="buy", qty="1"))
        assert ("particular colour, size or model" in to("aunt@example.com")[-1]) is said


# ---- a guest who has us order it

def test_we_hear_what_they_asked_for(shop, app_module, owner):  # noqa: F811
    guest, slug, ids = shop
    want(ids["Kettle"])
    form = text(guest.get(f"/concierge/t-kettle?reg={slug}&ri={ids['Kettle']}"))
    assert form.count(LABEL["en"]) == 1 and WANT in form
    r = _send(guest, slug, [ids["Kettle"]], ["order"])
    assert WANT in text(guest.get(f"/o/{app_module.concierge_track_token(1)}"))
    assert "The couple asked for: " + WANT in to(OWNER)[-1]
    admin = _admin(app_module)
    page = unescape(text(admin.get("/admin/concierge/1")))
    assert page.count("The couple asked for: ") >= 3 and page.count(WANT) >= 3       # over the quote, in the packet, in "Copy the whole packet"
    assert "\nThe couple asked for: " + WANT in page
    # changed after that: the page has it as it is now
    want(ids["Kettle"], "Black")
    page = text(admin.get("/admin/concierge/1"))
    assert "Black" in page and WANT not in page
    assert r.status_code in (200, 302)


def test_several_in_one_order(shop, app_module, owner):  # noqa: F811
    guest, slug, ids = shop
    want(ids["Platta"])
    page = text(_post(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"]))
    assert page.count(LABEL["en"]) == 1 and WANT in page                             # the page with the full price
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"])
    mail = to(OWNER)[-1]
    line, = [x for x in mail.splitlines() if WANT in x]
    assert "Platta" in line and "they asked for: " + WANT in line
    run("UPDATE concierge_requests SET status='paid'")
    admin = _admin(app_module)
    pages = {r["id"]: unescape(text(admin.get("/admin/concierge/%d" % r["id"]))) for r in _reqs()}
    assert all(WANT in p for p in pages.values())       # on the other one's page too, when both go in one cart


def test_a_gift_from_their_own_link(client, app_module, owner):
    slug, rid = _own_item_registry(client)
    want(rid)
    guest = app_module.app.test_client()
    form = text(guest.get(f"/concierge/link?reg={slug}&ri={rid}"))
    assert form.count(LABEL["en"]) == 1 and WANT in form
    _link_post(guest, query=f"?reg={slug}&ri={rid}", reg=slug, ri=str(rid), street="", city="", recipient_name="")
    assert "The couple asked for: " + WANT in to(OWNER)[-1]


def test_the_couple_orders_it_for_themselves(client, shop, app_module, owner):  # noqa: F811
    _guest, _slug, ids = shop
    want(ids["Kettle"])
    run("UPDATE registry_items SET qty_wanted=1")
    _order(client, [ids["Kettle"]])
    row, = _reqs()
    assert row["record_id"] and not row["claim_id"]
    assert WANT in to(OWNER)[-1] and WANT in text(_admin(app_module).get("/admin/concierge/1"))


def test_nothing_is_said_without_it(shop, app_module, owner):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"]], ["order"])
    assert "asked for:" not in to(OWNER)[-1]
    assert "The couple asked for" not in text(_admin(app_module).get("/admin/concierge/1"))
    assert LABEL["en"] not in text(guest.get(f"/o/{app_module.concierge_track_token(1)}"))


# ---- changed after it was reserved

def edit(client, item_id, **data):
    url = f"/registry/items/{item_id}/edit"
    return unescape(text(client.post(url, data=dict(fields(text(client.get(url))), **data), follow_redirects=True)))


def note(client):
    m = re.search(r'<section[^>]* id="changed".*?</section>', text(client.get("/dashboard")), re.S)
    return unescape(m.group(0)) if m else ""


def answer(client, do):
    return unescape(text(client.post("/dashboard/changed", data=dict(csrf_token=get_csrf(text(client.get("/dashboard"))), do=do), follow_redirects=True)))


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_couple_can_tell_the_guest(client, shop, app_module, monkeypatch, lang):  # noqa: F811
    guest, slug, ids = shop
    for k, v in dict(OB_SMTP_HOST="localhost", OB_SMTP_USER="u", OB_SMTP_PASS="p", OB_MAIL_FROM="a@example.com").items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(app_module.ob_mail, "send_now", lambda *a, **k: None)
    T = i18n.T_HE if lang == "he" else i18n.T_EN
    r = _post(guest, slug, [ids["Kettle"], ids["Towels"]], ["buy", "buy"], page=_open(guest, slug, [ids["Kettle"], ids["Towels"]], lang))
    client.get("/?lang=" + lang)
    edit(client, ids["Kettle"], qty_wanted="3", note="for us only")
    assert note(client) == ""                                    # nothing that changes what to buy
    said = edit(client, ids["Kettle"], variant="Black")
    assert T["edit_held"].format(names="Aunt Rivka") in said
    assert T["changed_h_one"] in note(client) and "Aunt Rivka" in note(client) and "Towels" not in note(client)
    page = unescape(text(guest.get(r.location)))
    assert page.count(T["guest_changed"].split("{")[0]) == 1 and "Black" in page
    n = len(to("aunt@example.com"))
    assert "Aunt Rivka" in answer(client, "mail") and note(client) == ""
    mail, = to("aunt@example.com")[n:]
    assert T["mail_gift_changed_body"].split("{couple}")[1].split("{item}")[0] in mail and "/b/" in mail and "Black" not in mail
    edit(client, ids["Kettle"], variant="Red")                   # once more: asked again
    assert note(client)
    answer(client, "known")
    assert note(client) == "" and len(to("aunt@example.com")) == n + 1
    assert T["guest_changed"].split("{")[0] not in unescape(text(guest.get(r.location)))


def test_not_who_bought_it_or_sends_money(client, shop, app_module):  # noqa: F811
    guest, slug, ids = shop
    run("UPDATE registries SET paypal_url='https://paypal.me/x'")
    _post(guest, slug, [ids["Kettle"], ids["Platta"]], ["buy", "cash"])
    run("UPDATE claims SET status='reported' WHERE item_id=?", ids["Kettle"])
    for name in ("Kettle", "Platta"):
        assert "reserved it before" not in edit(client, ids[name], variant="Black")
    assert note(client) == ""


def test_changed_while_we_are_to_order_it(client, shop, app_module, owner):  # noqa: F811
    """We're told, not the guest: it's in our hands. Once it's ordered there's nothing to do any more."""
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"]], ["order"])
    n = len(to(OWNER))
    edit(client, ids["Kettle"], variant="Black")
    mail, = to(OWNER)[n:]
    assert "variant: Black (was: -)" in mail and "/admin/concierge/1" in mail and note(client) == ""
    assert "The couple changed the gift" in text(_admin(app_module).get("/admin/concierge/1"))
    run("UPDATE concierge_requests SET status='ordered'")
    edit(client, ids["Kettle"], variant="Red")
    assert len(to(OWNER)) == n + 1


def test_strings_in_both_languages():
    for k in [k for k in i18n.T_EN if k.startswith(("changed_", "mail_guest_want", "mail_gift_changed"))] + ["edit_held", "guest_changed"]:
        en, he = i18n.T_EN[k], i18n.T_HE[k]
        assert re.search("[א-ת]", he) and not re.search("[א-ת]", en)
        assert set(re.findall(r"{\w+}", en)) == set(re.findall(r"{\w+}", he)), k   # (a `_one` has no number in either)
