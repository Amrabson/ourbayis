# -*- coding: utf-8 -*-
"""What the couple sees of a gift we ordered (2026-12-28): the words the guest wrote for its card, and everyone who gave it."""
import re
from html import unescape

import pytest
from test_basket_order import _claims, _mails, _reqs, _send, shop  # noqa: F401  (a fixture)
from test_order_couple import _post, _status
from test_p1 import get_csrf
from test_p2 import _db
from test_together import _html, _in, _links, _order, _run, _start

PAGES = ("/dashboard", "/dashboard/thanks", "/dashboard/keepsake", "/dashboard/claims.csv")


def _couple(client, lang="en"):
    """Every page of theirs that shows a gift."""
    return {p: unescape(client.get(f"{p}?lang={lang}").get_data(as_text=True)) for p in PAGES}


def _ordered(admin, req):
    _status(admin, req, "paid")
    _post(admin, f"/admin/concierge/{req}/ordered", f"/admin/concierge/{req}", store_order_ref="K1")


@pytest.fixture
def admin(app_module):
    from test_concierge import admin_login
    c = app_module.app.test_client()
    admin_login(c)
    return c


def test_the_words_for_the_card_go_with_the_gift_once_it_is_ordered(shop, client, admin):  # noqa: F811
    guest, slug, ids = shop
    words = "Mazel tov!\n\nMay you build a bayis neeman " + "b'Yisroel " * 60 + "— the Levis"
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"], note=words, message=words)
    assert not any("bayis neeman" in page for page in _couple(client).values())      # nothing is on its way yet
    _ordered(admin, _reqs()[0]["id"])
    for path, page in _couple(client).items():
        assert page.count("bayis neeman") == 1 and page.count("— the Levis") == 1, path
    mail = [m for m in _mails() if "reports having bought" in m["body"]][-1]["body"]
    assert '"Mazel tov!\nMay you build' in mail and '— the Levis"' in mail           # in lines, and to the end
    _ordered(admin, _reqs()[1]["id"])
    assert _couple(client)["/dashboard/keepsake"].count("bayis neeman") == 1          # the card is for both gifts, once


def test_words_that_came_with_another_gift_are_not_repeated(shop, client, admin):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Towels"]], ["order", "buy"], note="Hatzlacha!", message="Hatzlacha!")
    assert _couple(client)["/dashboard/keepsake"].count("Hatzlacha!") == 1            # with the towels they bring themselves
    _ordered(admin, _reqs()[0]["id"])
    assert _couple(client)["/dashboard/keepsake"].count("Hatzlacha!") == 1


def test_words_of_a_gift_that_was_cancelled_do_not_count(shop, client, admin):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Towels"]], ["order", "buy"], note="Hatzlacha!", message="Hatzlacha!")
    _run("UPDATE claims SET status='cancelled' WHERE message='Hatzlacha!'")
    _ordered(admin, _reqs()[0]["id"])
    assert _couple(client)["/dashboard/keepsake"].count("Hatzlacha!") == 1


def test_the_couple_was_quicker_than_we_were(shop, client, admin):  # noqa: F811
    """"It arrived" on a gift that's paid for and not marked as ordered yet."""
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"]], ["order"], note="Mazel tov!", message="Mazel tov!")
    _status(admin, _reqs()[0]["id"], "paid")
    _post(client, f"/claim/{_claims()[0]['id']}/confirm")
    assert _reqs()[0]["status"] == "delivered" and _claims()[0]["message"] == "Mazel tov!"


def test_gifts_ordered_before_get_their_words(shop, client, admin, app_module):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"]], ["order", "order"], note="Mazel tov!", message="Mazel tov!")
    db = _db()
    db.execute("UPDATE claims SET status='reported', message=''")
    db.execute("UPDATE concierge_requests SET status='ordered', note=CASE WHEN id=1 THEN note ELSE '' END")
    db.commit()
    for _ in range(2):                                                                # it may run again
        app_module.ob_db._m076_card_words(db)
    db.commit()
    assert [c["message"] for c in _claims()] == ["Mazel tov!", ""]
    db.execute("UPDATE claims SET message='', status='reserved'")                    # not on its way: nothing is said early
    app_module.ob_db._m076_card_words(db)
    db.commit()
    assert [c["message"] for c in _claims()] == ["", ""]
    db.close()


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_gift_from_friends_is_from_all_of_them(shop, client, app_module, lang):  # noqa: F811
    """The note greeted everyone and the pages around it said it was the organizer's."""
    _guest, slug, ids = shop
    org = app_module.app.test_client()
    mine, friends = _links(org, _start(org, f"/together/new?gift=t-kettle&reg={slug}&ri={ids['Kettle']}", mine="5"))
    _in(app_module, friends, "Sara", "5", words="Only good things")
    assert "/concierge/thanks" in _order(org, mine).headers["Location"]
    _run("UPDATE claims SET status='received'")
    names = "Dovid, Sara" if lang == "he" else "Dovid and Sara"
    pages = _couple(client, lang)
    assert all(names in pages[p] for p in ("/dashboard", "/dashboard/thanks", "/dashboard/claims.csv"))
    assert re.search(r'href="mailto:dovid@example\.com\?subject=[^"]*Dovid', client.get("/dashboard").get_data(as_text=True))
    _run("UPDATE claims SET message='Only good things — Sara'")
    assert f"<bdi>{names}</bdi>" in _couple(client, lang)["/dashboard/keepsake"]
    for name in "ABCDE":                                                              # many: two words on a page, all of them in the file
        _run("INSERT INTO pool_people (pool_id, name, amount_minor) VALUES (1, ?, 100)", name)
    pages = _couple(client, lang)
    assert all(app_module._t("tog_and_friends", lang).format(name="Dovid") in pages[p] for p in PAGES[:3])
    assert "Dovid, Sara, A, B, C, D" in pages["/dashboard/claims.csv"]
    _run("UPDATE claims SET thanked=1, thanks_note='Thank you all'")
    assert app_module._t("tog_and_friends", lang).format(name="Dovid") in _couple(client, lang)["/dashboard/thanks"]


def test_any_other_gift_has_one_name(shop, client):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Towels"]], ["order", "buy"])
    _run("UPDATE claims SET status='received', message='Hi'")
    for path, page in _couple(client).items():
        assert "Aunt Rivka" in page and "None" not in page, path


def test_the_keepsakes_date_is_in_order_under_english_names(shop, client):  # noqa: F811
    """dir="auto" took the line's direction from the names, and a Hebrew date came apart ("במרץ 2 · 2027")."""
    _run("UPDATE registries SET event_date='2027-03-02'")
    line = re.search(r'<p class="keepsake-couple"[^>]*>.*', client.get("/dashboard/keepsake?lang=he").get_data(as_text=True)).group(0)
    assert line.startswith('<p class="keepsake-couple"><bdi>Sarah &amp; Dovid</bdi> · ') and "2 במרץ 2027" in line


@pytest.mark.parametrize("who", ["guest", "couple", "admin"])
def test_the_card_goes_with_the_others_when_its_gift_is_cancelled(shop, client, admin, who, app_module):  # noqa: F811
    """The words are written once for gifts ordered together. They were kept on the first alone, and went with it."""
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Platta"], ids["Towels"]], ["order"] * 3, note="Mazel tov!", message="Mazel tov!")
    first = _reqs()[0]
    if who == "guest":
        with app_module.app.test_request_context("/"):
            path = "/o/" + app_module.concierge_track_token(first["id"])
        guest.post(path + "/cancel", data=dict(csrf_token=get_csrf(guest.get(path).get_data(as_text=True))))
    elif who == "couple":
        _post(client, f"/claim/{first['claim_id']}/release")
    else:
        _status(admin, first["id"], "cancelled")
    assert [(r["status"], r["note"]) for r in _reqs()] == [("cancelled", ""), ("new", "Mazel tov!"), ("new", "")]
    assert "Mazel tov!" in admin.get(f"/admin/concierge/{_reqs()[1]['id']}").get_data(as_text=True)
    _status(admin, _reqs()[1]["id"], "paid")                                         # both are paid for with it
    _ordered(admin, _reqs()[2]["id"])                                                # the other one goes out first
    _ordered(admin, _reqs()[1]["id"])
    assert _couple(client)["/dashboard/keepsake"].count("Mazel tov!") == 1


def test_an_order_alone_keeps_its_words_when_cancelled(shop, admin):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"]], ["order"], note="Mazel tov!", message="Mazel tov!")
    _status(admin, _reqs()[0]["id"], "cancelled")
    assert _reqs()[0]["note"] == "Mazel tov!"


def test_the_admin_sees_where_the_words_for_the_card_are(shop, admin):  # noqa: F811
    guest, slug, ids = shop
    _send(guest, slug, [ids["Kettle"], ids["Towels"]], ["order", "order"], note="Mazel tov!", message="Mazel tov!")
    one, two = (r["id"] for r in _reqs())
    page = admin.get(f"/admin/concierge/{two}").get_data(as_text=True)
    assert re.search(r"<th>Gift note</th>.*?Mazel tov!.*?/admin/concierge/%d\b" % one, page, re.S)
    assert "One card for the whole order" not in admin.get(f"/admin/concierge/{one}").get_data(as_text=True)
