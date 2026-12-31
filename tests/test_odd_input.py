# -*- coding: utf-8 -*-
"""Numbers that aren't: "²" passes isdigit() and int() refuses it, and an id of 25 digits is too long for SQLite. Each of these
pages answered with an error 500 (found on 2026-12-27 by sending every form and page such values)."""
import threading

import pytest

from conftest import create_registry, get_csrf, signup
from test_basket_order import _admin, _post, _reqs, shop  # noqa: F401  (a fixture)
from test_hebrew_date import _edit

LONG = "9" * 25


@pytest.mark.parametrize("year", ["²", "²²²²", LONG, "abc", "٥٧٨٧"])
def test_a_hebrew_year_that_is_not_one(client, year):
    signup(client)
    create_registry(client)
    r = _edit(client, event_date="", hd_day="8", hd_month="adar1", hd_year=year)
    assert r.status_code in (200, 400) and "<main" in r.get_data(as_text=True)


@pytest.mark.parametrize("bad", ["²", LONG, "-1", "abc"])
def test_a_registry_gift_that_is_not_one(shop, bad):  # noqa: F811
    guest, slug, _ids = shop
    assert guest.get(f"/r/{slug}?bought={bad}").status_code == 200
    assert guest.get(f"/together/new?gift=t-kettle&reg={slug}&ri={bad}").status_code < 500
    r = guest.get(f"/concierge/t-kettle?reg={slug}&ri={bad}")
    assert r.status_code == 200 and "Where it goes" in r.get_data(as_text=True)      # as with no registry: it asks for an address


@pytest.mark.parametrize("bad,saved", [("²", None), ("123456", None), ("-5", None), ("9" * 40, None), ("1.5", 2), ("٣٥", 35)])
def test_a_delivery_charge_that_is_not_one(shop, app_module, bad, saved):  # noqa: F811
    """Refused, or read as the number it is. (Since 2026-12-31 one with agorot is rounded: stores charge 29.90.)"""
    guest, slug, ids = shop
    _post(guest, slug, [ids["Kettle"]], ["order"], step="order", consent="1", currency="USD")
    row, admin = _reqs()[0], _admin(app_module)
    url = f"/admin/concierge/{row['id']}"
    r = admin.post(url + "/delivery", data=dict(csrf_token=get_csrf(admin.get(url).get_data(as_text=True)), delivery_nis=bad),
                   follow_redirects=True)
    assert r.status_code == 200 and ("Enter the delivery charge" in r.get_data(as_text=True)) == (saved is None)
    assert _reqs()[0]["delivery_nis"] == (row["delivery_nis"] if saved is None else saved)


def test_two_processes_that_start_together_both_migrate(tmp_path, monkeypatch):
    """After a Reload every web worker runs the new migration on its own. The one that came second found the row already there
    and didn't start."""
    import ob_db
    ran = []
    monkeypatch.setattr(ob_db, "MIGRATIONS", [lambda db: ran.append(1), lambda db: ran.append(2)])
    first, second = (ob_db.connect(str(tmp_path / "two.db")) for _ in range(2))
    begin, waiting = ob_db.write_txn, [True]

    def late(db):   # the first has read what's applied; before it gets the lock, the second does everything
        if waiting:
            waiting.clear()
            ob_db.migrate(second)
        return begin(db)

    monkeypatch.setattr(ob_db, "write_txn", late)
    ob_db.migrate(first)
    assert ran == [1, 2] and not ob_db.pending_migrations(first)
    first.close()
    second.close()


def test_workers_that_build_the_database_together(tmp_path):
    """The same with the real migrations, from nothing."""
    import ob_db
    failed = []

    def start():
        db = ob_db.connect(str(tmp_path / "many.db"))
        try:
            ob_db.migrate(db)
        except Exception as e:  # noqa: BLE001
            failed.append(repr(e))
        finally:
            db.close()

    workers = [threading.Thread(target=start) for _ in range(3)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    assert not failed
    db = ob_db.connect(str(tmp_path / "many.db"))
    assert db.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == len(ob_db.MIGRATIONS)
    db.close()
