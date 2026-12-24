# -*- coding: utf-8 -*-
"""Several gifts given together (/b/<token>): the names and the message can be changed after sending, like on a single
gift's page (2026-12-24)."""
import pytest

from conftest import get_csrf
from test_basket import _claims, _send, shop  # noqa: F401
from test_p2 import _db


@pytest.fixture
def sent(shop):  # noqa: F811
    guest, slug, ids = shop
    path = _send(guest, slug, [ids["Kettle"], ids["Platta"], ids["Towels"]]).headers["Location"].split("?")[0]
    return guest, path


def _run(sql, *a):
    db = _db()
    db.execute(sql, a)
    db.commit()


def _names(guest, path, **data):
    tok = get_csrf(guest.get(path).get_data(as_text=True))
    return guest.post(path + "/names", data=dict(csrf_token=tok, **data))


def test_names_and_message_change_on_every_gift(sent):
    guest, path = sent
    page = guest.get(path + "?lang=en").get_data(as_text=True)
    assert "Who is it from?" in page and 'value="Aunt Rivka"' in page and "Mazel tov!</textarea>" in page
    r = _names(guest, path, names=" Rivka,  Shira & Chani ", message="From all three of us")
    assert r.status_code == 302 and r.headers["Location"].endswith(path)
    assert {c["guest_name"] for c in _claims()} == {"Rivka, Shira & Chani"}
    assert sorted(c["message"] for c in _claims()) == ["", "", "From all three of us"]     # said once, as when sent
    page = guest.get(path + "?lang=he").get_data(as_text=True)
    assert "Rivka, Shira &amp; Chani" in page and "From all three of us" in page and "ממי המתנה" in page


def test_a_message_can_be_added_later_and_taken_off(sent):
    guest, path = sent
    _names(guest, path, names="Aunt Rivka", message="")
    assert {c["message"] for c in _claims()} == {""}
    _names(guest, path, names="Aunt Rivka", message="Mazel tov")
    assert sorted(c["message"] for c in _claims()) == ["", "", "Mazel tov"]


def test_a_cancelled_gift_keeps_its_name_and_never_holds_the_message(sent):
    guest, path = sent
    first = _claims()[0]["id"]
    _run("UPDATE claims SET status='cancelled', message='' WHERE id=?", first)
    _names(guest, path, names="Rivka and Shira", message="Mazel tov")
    rows = _claims()
    assert (rows[0]["guest_name"], rows[0]["message"]) == ("Aunt Rivka", "")
    assert {r["guest_name"] for r in rows[1:]} == {"Rivka and Shira"} and rows[1]["message"] == "Mazel tov"


def test_no_change_without_a_name_or_once_thanked(sent):
    guest, path = sent
    _names(guest, path, names="   ", message="x")
    assert {c["guest_name"] for c in _claims()} == {"Aunt Rivka"} and "x" not in {c["message"] for c in _claims()}
    tok = get_csrf(guest.get(path).get_data(as_text=True))
    _run("UPDATE claims SET status='received', thanked=1 WHERE id=?", _claims()[0]["id"])
    page = guest.get(path + "?lang=en").get_data(as_text=True)
    assert path + "/names" not in page and "Mazel tov!" in page       # still shown, no longer to change
    guest.post(path + "/names", data=dict(csrf_token=tok, names="Someone else"))
    assert {c["guest_name"] for c in _claims()} == {"Aunt Rivka"}


def test_the_form_needs_the_private_link_and_the_token(sent):
    guest, path = sent
    tok = get_csrf(guest.get(path).get_data(as_text=True))
    assert guest.post("/b/nope/names", data=dict(csrf_token=tok, names="X")).status_code == 404
    assert guest.post(path + "/names", data=dict(names="X")).status_code == 400


def test_a_message_added_later_goes_with_a_gift_that_is_on_its_way(sent):
    """Left on a gift still only reserved it would be lost to the couple when that one runs out."""
    guest, path = sent
    _names(guest, path, names="Aunt Rivka", message="")
    _run("UPDATE claims SET status='reported' WHERE id=?", _claims()[1]["id"])
    _names(guest, path, names="Aunt Rivka", message="Mazel tov")
    assert [c["message"] for c in _claims()] == ["", "Mazel tov", ""]
