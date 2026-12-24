"""Family who aren't online: gifts told to the couple in person, and the registry on paper (2026-12-24)."""
import re

import pytest

from conftest import get_csrf, get_form_key
from test_basket_order import _open, _post, shop  # noqa: F401  (fixture)
from test_p2 import _db


def _tell(client, which, **over):
    page = client.get("/registry/told").get_data(as_text=True)
    data = dict(csrf_token=get_csrf(page), form_key=get_form_key(page), gift=which, name="Savta Rachel", qty="1", where="coming")
    data.update(over)
    return client.post("/registry/told", data=data)


def _claim():
    return _db().execute("SELECT * FROM claims ORDER BY id DESC LIMIT 1").fetchone()


def test_a_promised_gift_is_taken_and_never_runs_out(client, shop):
    guest, slug, ids = shop
    open_page = _open(guest, slug, [ids["Kettle"]])   # a guest is just looking at it
    r = _tell(client, ids["Kettle"])
    c = _claim()
    assert r.headers["Location"].endswith("/dashboard#claim-%d" % c["id"])
    assert (c["guest_name"], c["status"], c["kind"], c["qty"], c["expires_at"], c["guest_email"]) == (
        "Savta Rachel", "reserved", "item", 1, None, "")
    ev = _db().execute("SELECT actor, event FROM claim_events WHERE claim_id=?", (c["id"],)).fetchall()
    assert [tuple(e) for e in ev] == [("owner", "reserved")]
    assert "Savta Rachel" not in guest.get(f"/r/{slug}").get_data(as_text=True)
    r = _post(guest, slug, [ids["Kettle"]], ["buy"], page=open_page)
    assert r.status_code == 409   # nobody else can give it
    import argparse
    import manage
    manage.cmd_expire_claims(argparse.Namespace(dry_run=False))
    assert _claim()["status"] == "reserved"
    assert "Savta Rachel" in client.get("/dashboard").get_data(as_text=True)


def test_already_here_goes_to_the_thank_yous(client, shop):
    _guest, _slug, ids = shop
    _tell(client, ids["Platta"], where="here")
    c = _claim()
    assert c["status"] == "received" and c["confirmed_at"]
    assert "Savta Rachel" in client.get("/dashboard/thanks").get_data(as_text=True)


@pytest.mark.parametrize("over,status", (({"name": " "}, 400), ({"gift": ""}, 400), ({"gift": "999"}, 409),
                                         ({"qty": "5"}, 409), ({"gift": "²"}, 400)))
def test_what_doesnt_fit_is_said(client, shop, over, status):
    _guest, _slug, ids = shop
    r = _tell(client, ids["Towels"], **over)
    assert r.status_code == status and _db().execute("SELECT COUNT(*) FROM claims").fetchone()[0] == 0
    if "name" not in over:
        assert 'value="Savta Rachel"' in r.get_data(as_text=True)


def test_several_of_one_and_the_same_form_twice(client, shop):
    _guest, _slug, ids = shop
    page = client.get("/registry/told").get_data(as_text=True)
    data = dict(csrf_token=get_csrf(page), form_key=get_form_key(page), gift=ids["Towels"], name="Dod Dov", qty="3", where="coming")
    assert client.post("/registry/told", data=data).status_code == 302
    assert client.post("/registry/told", data=data).status_code in (302, 409)
    assert _db().execute("SELECT SUM(qty) FROM claims").fetchone()[0] == 3
    page = client.get("/registry/told").get_data(as_text=True)
    assert re.search(r'value="%d" data-left="1"' % ids["Towels"], page)


def test_an_amount_toward_a_chip_in_gift(client, shop):
    _guest, _slug, ids = shop
    db = _db()
    db.execute("UPDATE registry_items SET chip_in=1 WHERE id=?", (ids["Platta"],))
    db.commit()
    for bad in ("", "0", "1001"):
        assert _tell(client, ids["Platta"], amount=bad).status_code == 409
    assert _tell(client, ids["Platta"], amount="400").status_code == 302
    c = _claim()
    assert (c["kind"], c["qty"], c["amount_minor"], c["currency"]) == ("chip", 0, 40000, "ILS")
    paper = client.get("/dashboard/list").get_data(as_text=True)
    assert "₪600" in paper   # only what's still missing


def test_only_ones_own_registry(client, shop):
    guest, _slug, _ids = shop
    for path in ("/registry/told", "/dashboard/list"):
        assert guest.get(path).status_code == 302 and "/login" in guest.get(path).headers["Location"]


def test_the_paper_list(client, shop):
    _guest, _slug, ids = shop
    _tell(client, ids["Kettle"])
    page = client.get("/dashboard/list").get_data(as_text=True)
    sheet = page[page.index('class="paper-sheet"'):]
    assert "Platta" in sheet and "₪1,000" in sheet and "×4" in sheet and "Kettle" not in sheet
    assert "Savta Rachel" not in sheet and "please call" not in sheet
    post = lambda **d: client.post("/dashboard/list", data=dict(csrf_token=get_csrf(page), **d))  # noqa: E731
    post(who="Chana", phone="052-123 4567")
    sheet = client.get("/dashboard/list").get_data(as_text=True)
    sheet = sheet[sheet.index('class="paper-sheet"'):]
    assert "please call <bdi>Chana</bdi>" in sheet and "052-123 4567" in sheet
    post(who="Chana", phone="<script>")
    assert "052-123 4567" in client.get("/dashboard/list").get_data(as_text=True)
    he = client.get("/dashboard/list?lang=he").get_data(as_text=True)
    assert "נא להתקשר אל" in he and 'dir="rtl"' in he
