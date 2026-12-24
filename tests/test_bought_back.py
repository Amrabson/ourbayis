# -*- coding: utf-8 -*-
""""We bought it" on "What's left to buy": how many, and taking it back on the same page (2026-12-24, migration 61)."""
import pytest

from conftest import create_registry, signup
from test_v11 import _models, _one, _post, _reserve, _run


@pytest.fixture
def couple(client):
    signup(client)
    create_registry(client)
    _post(client, "/registry/items/add", catalog_id=_models()[0]["id"])
    _run("UPDATE registry_items SET qty_wanted=4")
    return client, _one("SELECT id FROM registry_items")["id"]


def _bought(client, lang="en"):
    page = client.get(f"/registry/left?lang={lang}").get_data(as_text=True)
    return page.split('id="left-bought"')[1].split("</section>")[0] if 'id="left-bought"' in page else ""


def _back(client, status=302):
    r = _post(client, f"/registry/left/{_one('SELECT id FROM home_records')['id']}/back")
    assert r.status_code == status
    return r


def test_the_whole_gift_goes_and_comes_back(couple):
    client, iid = couple
    assert not _bought(client)
    _post(client, f"/registry/items/{iid}/bought")
    assert _one("SELECT qty FROM home_records")[0] == 4
    box = _bought(client)
    assert "×4" in box and "Put it back" in box and "החזרה לרשימה" in _bought(client, "he")
    assert "×4" in client.get("/registry/receipts?lang=en").get_data(as_text=True)
    _back(client)
    row = _one("SELECT * FROM registry_items")
    assert (row["archived"], row["qty_wanted"]) == (0, 4) and _one("SELECT COUNT(*) FROM home_records")[0] == 0
    assert not _bought(client)


def test_the_rest_of_a_gift_comes_back_too(app, couple):
    """Guests gave one of four: before, only editing the number by hand asked guests for the other three again."""
    client, iid = couple
    _reserve(app, iid)
    _post(client, f"/registry/items/{iid}/bought")
    assert _one("SELECT qty_wanted FROM registry_items")[0] == 1 and _one("SELECT qty FROM home_records")[0] == 3
    assert "×3" in _bought(client)
    _back(client)
    assert _one("SELECT qty_wanted FROM registry_items")[0] == 4 and _one("SELECT COUNT(*) FROM home_records")[0] == 0


def test_a_receipt_with_something_written_on_it_is_theirs(couple):
    client, iid = couple
    _post(client, f"/registry/items/{iid}/bought")
    rec = _one("SELECT id FROM home_records")["id"]
    _post(client, "/registry/receipts", id=rec, warranty_until="2028-01-01")
    assert not _bought(client)
    _back(client, 404)
    assert _one("SELECT archived FROM registry_items")[0] == 1


def test_removing_and_undoing_keeps_an_earlier_receipt(app, couple):
    """They bought three of the four; later they remove the gift and press Undo. The three are still theirs."""
    client, iid = couple
    _reserve(app, iid)
    _post(client, f"/registry/items/{iid}/bought")
    _run("UPDATE home_records SET created_at='2026-01-01 00:00:00'")
    _post(client, f"/registry/items/{iid}/update", delete="1")
    assert _one("SELECT archived FROM registry_items")[0] == 1 and not _bought(client)
    _post(client, f"/registry/items/{iid}/restore")
    assert _one("SELECT COUNT(*) FROM home_records")[0] == 1


def test_added_again_meanwhile_it_is_not_there_twice(couple):
    client, iid = couple
    _post(client, f"/registry/items/{iid}/bought")
    _run("INSERT INTO registry_items (registry_id, catalog_id, name, url, category, qty_wanted)"
         " SELECT registry_id, catalog_id, name, url, category, 1 FROM registry_items WHERE id=?", iid)
    _back(client)
    assert _one("SELECT COUNT(*) FROM registry_items WHERE archived=0")[0] == 1


def test_only_their_own(app, couple):
    client, iid = couple
    _post(client, f"/registry/items/{iid}/bought")
    rec = _one("SELECT id FROM home_records")["id"]
    other = app.test_client()
    signup(other, email="other@b.com")
    create_registry(other, couple="Leah & Moshe")
    assert not _bought(other) and _post(other, f"/registry/left/{rec}/back").status_code == 404
    assert _one("SELECT archived FROM registry_items")[0] == 1


def test_undo_pressed_on_a_gift_already_there_changes_nothing(app, couple):
    """An old tab's "Undo": the gift is on the registry, and the three they bought stay on the receipts page."""
    client, iid = couple
    _reserve(app, iid)
    _post(client, f"/registry/items/{iid}/bought")
    assert _post(client, f"/registry/items/{iid}/restore").status_code == 302
    assert _one("SELECT COUNT(*) FROM home_records")[0] == 1
