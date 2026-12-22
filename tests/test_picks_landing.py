# -*- coding: utf-8 -*-
"""Picks that land when the registry is opened: the couple is told, and the `first_gifts` funnel count fires when gifts
added together take a registry past five (it used to fire only at exactly five, so eight picks never counted)."""
import re

from conftest import add_item, create_registry, get_csrf, signup

AJAX = {"X-Requested-With": "fetch"}


def _ids(app_module, n):
    html = app_module.app.test_client().get("/catalog").get_data(as_text=True)
    return [int(i) for i in re.findall(r'name="catalog_id" value="(\d+)"', html)[:n]]


def _pick_all(client, ids):
    tok = get_csrf(client.get("/catalog").get_data(as_text=True))
    for i in ids:
        assert client.post("/registry/items/add", data=dict(csrf_token=tok, catalog_id=str(i)),
                           headers=AJAX).get_json()["ok"]


def _first_gifts(app_module):
    with app_module.app.app_context():
        return app_module.get_db().execute(
            "SELECT COALESCE(SUM(n), 0) FROM funnel_events WHERE name='first_gifts'").fetchone()[0]


def test_new_registry_says_the_picks_are_on_it(client, app_module):
    _pick_all(client, _ids(app_module, 3))
    signup(client)
    html = create_registry(client).get_data(as_text=True)
    assert "The 3 gifts you picked are on your registry." in html


def test_new_registry_in_hebrew_with_one_pick(client, app_module):
    client.get("/?lang=he")
    _pick_all(client, _ids(app_module, 1))
    signup(client)
    html = create_registry(client).get_data(as_text=True)
    assert "המתנה שבחרתם נמצאת ברשימה שלכם." in html


def test_no_pick_note_without_picks(client, app_module):
    signup(client)
    html = create_registry(client).get_data(as_text=True)
    assert "you picked" not in html


def test_eight_picks_at_once_count_as_first_gifts(client, app_module):
    _pick_all(client, _ids(app_module, 8))
    signup(client)
    create_registry(client)
    assert _first_gifts(app_module) == 1


def test_first_gifts_counts_once_one_by_one(client, app_module):
    signup(client)
    create_registry(client)
    for n in range(7):
        add_item(client, name="Gift %d" % n)
    assert _first_gifts(app_module) == 1


def test_crossing_rule(app_module, monkeypatch):
    hits = []
    monkeypatch.setattr(app_module, "track", lambda name, owner_uid=None: hits.append(name))

    class _Db:
        def __init__(self, n):
            self.n = n

        def execute(self, *a):
            return self

        def fetchone(self):
            return (self.n,)

    for n, added, fires in ((5, 1, True), (6, 1, False), (8, 8, True), (8, 3, False), (8, 4, True), (4, 4, False)):
        hits.clear()
        app_module._maybe_track_first_gifts(_Db(n), 1, added)
        assert bool(hits) is fires, (n, added)
