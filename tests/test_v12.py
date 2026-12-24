# -*- coding: utf-8 -*-
"""v12 (2026-12-24): the couple's own registry link, friends giving one gift together, a visitor's picks, receipts and
warranties."""
import json
import re
from datetime import date, datetime, timedelta

import pytest

from conftest import create_registry, get_csrf, signup
from test_v11 import _db, _models, _one, _post, _reserve, _run


@pytest.fixture
def couple(client):
    signup(client)
    create_registry(client)
    _post(client, "/registry/items/add", catalog_id=_models()[0]["id"])
    return client, _one("SELECT * FROM registry_items")["id"]


def _slug():
    return _one("SELECT slug FROM registries ORDER BY id LIMIT 1")["slug"]


def _guest_path(app, iid, qty=1):
    return _reserve(app, iid, qty).headers["Location"]


# ------------------------------------------------------------------ their own link
def test_the_old_link_keeps_working(app, couple):
    client, iid = couple
    old = _slug()
    _post(client, "/registry/link", link="Dina_Yossi")
    assert _slug() == "dina-yossi"
    g = app.test_client()
    r = g.get(f"/r/{old}?lang=he&x=1")
    assert r.status_code == 302 and r.headers["Location"] == "/r/dina-yossi?lang=he&x=1"
    assert g.get("/r/DINA-Yossi").headers["Location"] == "/r/dina-yossi"        # typed off a printed invitation
    # a form on a page opened before the change still lands
    tok = get_csrf(g.get("/r/dina-yossi").get_data(as_text=True))
    r = g.post(f"/r/{old}/claim/{iid}", data=dict(csrf_token=tok, guest_name="Rivka", kind="buy", qty=1))
    assert r.status_code == 302 and "/g/" in r.headers["Location"]
    assert _one("SELECT COUNT(*) FROM claims")[0] == 1
    assert "Dina" in g.get(f"/card?r={old}").get_data(as_text=True) or g.get(f"/card?r={old}").status_code == 200


def test_an_unknown_link_is_still_not_found(client):
    assert client.get("/r/nobody-here").status_code == 404


def test_nobody_else_can_take_a_link_that_was_ever_used(app, couple):
    client, _iid = couple
    old = _slug()
    _post(client, "/registry/link", link="dina-yossi")
    other = app.test_client()
    signup(other, email="other@b.com")
    create_registry(other, couple="Leah & Moshe")
    theirs = _one("SELECT slug FROM registries ORDER BY id DESC LIMIT 1")["slug"]
    for link in ("dina-yossi", old):
        _post(other, "/registry/link", link=link)
        assert "available" in other.get("/registry/share?lang=en").get_data(as_text=True)
    # the couple deletes their account: old invitations must not lead to a stranger's registry
    _post(client, "/account/delete", page="/account", current_password="password1")
    assert _one("SELECT COUNT(*) FROM registries")[0] == 1
    for link in ("dina-yossi", old):
        _post(other, "/registry/link", link=link)
    assert _slug() == theirs
    assert "dina" not in str([tuple(r) for r in _db().execute("SELECT * FROM retired_links")])     # kept as a hash only


def test_going_back_to_a_link_they_had(couple):
    client, _iid = couple
    old = _slug()
    _post(client, "/registry/link", link="dina-yossi")
    _post(client, "/registry/link", link=old)
    assert _slug() == old and client.get("/r/dina-yossi").headers["Location"] == f"/r/{old}"
    assert _one("SELECT COUNT(*) FROM registry_links")[0] == 1


@pytest.mark.parametrize("bad", ["", "abc", "admin", "ourbayis", "a" * 41, "דינה-יוסי", "dina--yossi", "-dina-", "dina.yossi", "dina?x=1"])
def test_links_that_are_refused(couple, bad):
    client, _iid = couple
    old = _slug()
    _post(client, "/registry/link", link=bad)
    assert _slug() == old


def test_a_pasted_whole_link_is_read(couple):
    client, _iid = couple
    _post(client, "/registry/link", link="https://ourbayis.com/r/dina-yossi")
    assert _slug() == "dina-yossi"


def test_the_number_of_links_is_limited(app_module, couple):
    client, _iid = couple
    for n in range(app_module.LINK_CHANGES + 3):
        _post(client, "/registry/link", link=f"dina-yossi-{n}")
    assert _slug() == f"dina-yossi-{app_module.LINK_CHANGES - 1}"


@pytest.mark.parametrize("lang,head", [("en", "Your link"), ("he", "הקישור שלכם")])
def test_share_page_offers_a_short_link(couple, lang, head):
    client, _iid = couple
    page = client.get(f"/registry/share?lang={lang}").get_data(as_text=True)
    idea = re.search(r'id="own-link" name="link" dir="ltr" value="([^"]*)"', page).group(1)
    assert head in page and re.fullmatch(r"[a-z]+(-[a-z]+)*", idea) and _slug().startswith(idea)


# ------------------------------------------------------------------ giving together
def test_friends_join_a_gift(app, couple):
    client, iid = couple
    path = _guest_path(app, iid)
    g = app.test_client()
    page = g.get(path + "?lang=en").get_data(as_text=True)
    price = _one("SELECT price_nis FROM registry_items")["price_nis"]
    assert "Split the cost" in page and 'data-each="₪{:,}"'.format(-(-price // 3)) in page
    assert path not in re.search(r'data-text="([^"]*)"', page).group(1)        # the private link never goes to friends
    _post(g, path + "/names", page=path, names="  Rivka,  Shira & Chani ", message="From all of us")
    row = _one("SELECT * FROM claims")
    assert (row["guest_name"], row["message"]) == ("Rivka, Shira & Chani", "From all of us")
    _run("UPDATE claims SET status='received', confirmed_at=datetime('now')")
    assert "Dear Rivka, Shira" in client.get("/dashboard/thanks?lang=en").get_data(as_text=True)


def test_names_need_a_name_and_stop_once_thanked(app, couple):
    _client, iid = couple
    path = _guest_path(app, iid)
    g = app.test_client()
    _post(g, path + "/names", page=path, names="  ", message="x")
    assert _one("SELECT guest_name FROM claims")[0] == "Aunt Rivka"
    _run("UPDATE claims SET status='received', thanked=1")
    assert "/names" not in g.get(path).get_data(as_text=True)
    _run("UPDATE claims SET thanked=0")
    page = path
    tok = get_csrf(g.get(page).get_data(as_text=True))
    _run("UPDATE claims SET thanked=1")
    g.post(path + "/names", data=dict(csrf_token=tok, names="Someone else"))
    assert _one("SELECT guest_name FROM claims")[0] == "Aunt Rivka"
    assert g.post("/g/nope/names", data=dict(csrf_token=tok, names="X")).status_code == 404


def test_no_split_once_the_reservation_ran_out(app, couple):
    """Asking friends to share a gift somebody else may have by now. The names can still be changed: the guest may say
    they bought it after all."""
    _client, iid = couple
    path = _guest_path(app, iid)
    _run("UPDATE claims SET expires_at='2020-01-01 00:00:00'")
    page = app.test_client().get(path + "?lang=en").get_data(as_text=True)
    assert "Split the cost" not in page and path + "/names" in page
    _run("UPDATE claims SET status='expired'")       # what the daily job does later
    assert path + "/names" in app.test_client().get(path).get_data(as_text=True)


def test_split_counts_every_piece(app, app_module, couple):
    _client, iid = couple
    _run("UPDATE registry_items SET qty_wanted=3, price_nis=100")
    path = _guest_path(app, iid, qty=2)
    page = app.test_client().get(path).get_data(as_text=True)
    assert 'value="2" data-each="₪100"' in page and 'value="3" data-each="₪67"' in page


# ------------------------------------------------------------------ picks before signing up
def _pick(c, cid):
    tok = get_csrf(c.get("/catalog").get_data(as_text=True))
    return c.post("/registry/items/add", data=dict(csrf_token=tok, catalog_id=cid),
                  headers={"X-Requested-With": "fetch", "Accept": "application/json"})


def test_picks_page_shows_totals_and_takes_off(client):
    a, b = _models(2)[:2]
    assert "Nothing picked yet" in client.get("/picks?lang=en").get_data(as_text=True)
    for m in (a, b):
        assert _pick(client, m["id"]).get_json()["ok"]
    page = client.get("/picks?lang=en").get_data(as_text=True)
    assert "₪{:,}".format(a["price_nis"] + b["price_nis"]) in page and 'href="/picks"' in client.get("/catalog").get_data(as_text=True)
    _post(client, "/picks", page="/picks", off=a["id"])
    with client.session_transaction() as s:
        assert s["pending_add"] == [b["id"]]


def test_a_shared_shortlist_joins_theirs(app, client):
    a, b, c3 = _models(3)
    _pick(client, a["id"])
    link = f"/picks?g={a['id']}-{b['id']}-{c3['id']}-99999999-x"
    page = client.get(link + "&lang=en").get_data(as_text=True)
    assert "Someone" in page and "Add them to mine" in page
    _post(client, "/picks", page=link, g=f"{a['id']}-{b['id']}-99999999")
    with client.session_transaction() as s:
        assert s["pending_add"] == [a["id"], b["id"]]
    signup(client)
    create_registry(client)
    assert _one("SELECT COUNT(*) FROM registry_items")[0] == 2
    # with a registry: straight onto it, and only what's missing
    _post(client, "/picks", page=link, g=f"{a['id']}-{b['id']}-{c3['id']}")
    assert _one("SELECT COUNT(*) FROM registry_items")[0] == 3
    assert client.get("/picks").headers["Location"].endswith("/registry/items")


def test_a_bad_shortlist_link_is_harmless(client):
    for g in ("", "-", "abc", "1'--", "9" * 700, "-".join(["1"] * 300), "²", "1-³", "٣"):     # "²".isdigit() is true
        assert client.get("/picks", query_string={"g": g}).status_code == 200


@pytest.mark.parametrize("cid", ["²", "9" * 25, "-4", " "])
def test_an_odd_gift_number_never_breaks_the_visit(client, cid):
    """It used to be kept in the visitor's session, and every page that lists their picks answered with an error."""
    _post(client, "/registry/items/add", page="/catalog", catalog_id=cid)
    assert client.get("/signup").status_code == 200 and client.get("/picks").status_code == 200
    signup(client)
    assert _post(client, "/registry/items/add", page="/catalog", catalog_id=cid).status_code == 400


# ------------------------------------------------------------------ receipts and warranties
def _arrived(app, couple):
    client, iid = couple
    _reserve(app, iid)
    cid = _one("SELECT id FROM claims")["id"]
    _post(client, f"/claim/{cid}/confirm")
    return client, cid


def test_an_arrived_gift_is_on_the_page(app, couple):
    client, cid = _arrived(app, couple)
    page = client.get("/registry/receipts?lang=en").get_data(as_text=True)
    assert "Aunt Rivka" in page and f'id="c{cid}"' in page
    _post(client, "/registry/receipts", claim_id=cid, got_on="2026-12-20", warranty_until="2027-12-20", note="order 48213")
    _post(client, "/registry/receipts", claim_id=cid, got_on="2026-12-20", warranty_until="2028-12-20", note="order 48213")
    row = _one("SELECT * FROM home_records")
    assert (row["warranty_until"], row["note"]) == ("2028-12-20", "order 48213")
    assert "Warranty until 20 December 2028" in client.get("/registry/receipts?lang=en").get_data(as_text=True)
    assert json.loads(client.get("/account/export.json").data)["receipts"][0]["note"] == "order 48213"


def test_bought_ourselves_joins_and_leaves(couple):
    client, iid = couple
    _post(client, f"/registry/items/{iid}/bought")
    assert _one("SELECT item_id FROM home_records")["item_id"] == iid
    assert "You bought it" in client.get("/registry/receipts?lang=en").get_data(as_text=True)
    _post(client, f"/registry/items/{iid}/restore")
    assert _one("SELECT COUNT(*) FROM home_records")[0] == 0


def test_own_lines_can_be_added_changed_removed(couple):
    client, _iid = couple
    _post(client, "/registry/receipts", name="Fridge", giver="Savta", store="Bug", got_on="not a date", warranty_until="2027-01-01")
    row = _one("SELECT * FROM home_records")
    assert (row["name"], row["got_on"], row["warranty_until"]) == ("Fridge", "", "2027-01-01")
    _post(client, "/registry/receipts", id=row["id"], got_on="2026-12-01", note="drawer")
    assert _one("SELECT note FROM home_records")["note"] == "drawer"
    _post(client, "/registry/receipts", id=row["id"], remove=1)
    assert _one("SELECT COUNT(*) FROM home_records")[0] == 0
    _post(client, "/registry/receipts", name="  ")
    assert _one("SELECT COUNT(*) FROM home_records")[0] == 0
    assert _post(client, "/registry/receipts", claim_id="²", id="²").status_code == 302      # no such line: nothing saved
    assert _one("SELECT COUNT(*) FROM home_records")[0] == 0


def test_taking_a_line_off_asks_first(couple):
    """The warranty and the receipt number written on it go with it, and there is no undo."""
    client, _iid = couple
    _post(client, "/registry/receipts", name="Fridge", warranty_until="2027-01-01")
    page = client.get("/registry/receipts?lang=en").get_data(as_text=True)
    assert re.search(r'<button[^>]*name="remove"[^>]*data-confirm="[^"]+"', page)


def test_receipts_are_private_to_the_couple(app, couple):
    client, cid = _arrived(app, couple)
    _post(client, "/registry/receipts", name="Fridge", note="drawer")
    rec = _one("SELECT id FROM home_records")["id"]
    other = app.test_client()
    signup(other, email="other@b.com")
    create_registry(other, couple="Leah & Moshe")
    assert "Fridge" not in other.get("/registry/receipts").get_data(as_text=True)
    assert _post(other, "/registry/receipts", claim_id=cid, note="x").status_code == 404
    assert _post(other, "/registry/receipts", id=rec, remove=1).status_code == 404
    assert app.test_client().get("/registry/receipts").status_code == 302


def test_a_warranty_about_to_end_is_said_once_by_email(app, app_module, couple):
    client, _iid = couple
    today = date.today()
    _post(client, "/registry/receipts", name="Fridge", warranty_until=(today + timedelta(days=28)).isoformat())
    _post(client, "/registry/receipts", name="Oven", warranty_until=(today + timedelta(days=90)).isoformat())
    _post(client, "/registry/receipts", name="Toaster", warranty_until=(today - timedelta(days=1)).isoformat())
    page = client.get("/dashboard?lang=en").get_data(as_text=True)
    box = page.split('id="warranty-h"')[1].split("</section>")[0]
    assert "Fridge" in box and "Oven" not in box and "Toaster" not in box
    with app.test_request_context("/"):
        db, reg = app_module.get_db(), _one("SELECT * FROM registries")
        said = lambda days: [ln for ln in app_module.digest_lines(  # noqa: E731
            db, reg, "en", (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S"))[0] if "Warranty" in ln]
        assert len(said(7)) == 1 and "Fridge" in said(7)[0]
        assert said(1) == []           # the last summary already said it


@pytest.mark.parametrize("path", ["/registry/receipts", "/registry/share", "/picks?g=1"])
def test_new_pages_have_no_missing_words(couple, path):
    client, _iid = couple
    for lang in ("en", "he"):
        page = client.get(path + ("&" if "?" in path else "?") + "lang=" + lang).get_data(as_text=True)
        assert not re.search(r">\s*(papers|picks|link|names|split)_[a-z_]+\s*<", page)
