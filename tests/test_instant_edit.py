"""Registry v6: the couple's gifts page saves as it changes. The script posts the same forms with X-Requested-With: fetch
and gets JSON; without the script every form still answers with a page. Removing can be undone; the couple sets the order."""
import re

from conftest import create_registry, get_csrf, signup
from test_p2 import _claim, _db

FETCH = {"X-Requested-With": "fetch"}


class Couple:
    def __init__(self, client, app_module, n=3, email="a@b.com"):
        self.c, self.app = client, app_module
        signup(client, email=email)
        create_registry(client)
        self.csrf = get_csrf(client.get("/registry/items?lang=en").get_data(as_text=True))
        self.cat = [r["id"] for r in _db().execute("SELECT id FROM catalog_items WHERE active=1 ORDER BY id LIMIT ?", (n,))]
        self.ids = []
        for k in self.cat:
            r = self.post("/registry/items/add", catalog_id=k)
            assert r.is_json, (r.status_code, r.headers.get("Location"), r.get_data(as_text=True)[-600:])
            self.ids.append(r.get_json()["id"])
        self.slug = _db().execute("SELECT slug FROM registries ORDER BY id DESC").fetchone()[0]

    def post(self, url, fetch=True, **data):
        return self.c.post(url, data=dict(data, csrf_token=self.csrf), headers=FETCH if fetch else {})

    def listed(self):
        return [int(x) for x in re.findall(r'class="mine-row" id="item-(\d+)"', self.c.get("/registry/items").get_data(as_text=True))]

    def guest_order(self):
        page = self.app.app.test_client().get(f"/r/{self.slug}").get_data(as_text=True)
        return [int(x) for x in re.findall(r'data-basket-add="(\d+)"', page)]


def _row(i):
    return _db().execute("SELECT * FROM registry_items WHERE id=?", (i,)).fetchone()


def test_quantity_and_most_wanted_save_in_place(client, app_module):
    me = Couple(client, app_module)
    r = me.post(f"/registry/items/{me.ids[0]}/update", qty_wanted=3, priority="on")
    assert r.get_json() == {"ok": True, "message": "Saved", "qty": 3, "priority": True}
    assert (_row(me.ids[0])["qty_wanted"], _row(me.ids[0])["priority"]) == (3, 1)
    # the plain form still works
    assert me.post(f"/registry/items/{me.ids[0]}/update", fetch=False, qty_wanted=2).status_code == 302
    assert (_row(me.ids[0])["qty_wanted"], _row(me.ids[0])["priority"]) == (2, 0)


def test_refused_quantity_says_what_is_stored(client, app_module):
    me = Couple(client, app_module)
    me.post(f"/registry/items/{me.ids[0]}/update", qty_wanted=3, priority="on")
    _claim(app_module, me.slug, me.ids[0], qty="2")
    r = me.post(f"/registry/items/{me.ids[0]}/update", qty_wanted=1)
    assert r.status_code == 409
    d = r.get_json()
    assert (d["ok"], d["qty"], d["priority"]) == (False, 3, True) and "2" in d["message"]
    assert _row(me.ids[0])["qty_wanted"] == 3


def test_remove_then_undo_keeps_everything_about_the_gift(client, app_module):
    me = Couple(client, app_module)
    me.post(f"/registry/items/{me.ids[1]}/update", qty_wanted=4, priority="on")
    d = me.post(f"/registry/items/{me.ids[1]}/update", delete=1).get_json()
    assert d["ok"] and d["removed"] and me.ids[1] not in me.listed() and me.ids[1] not in me.guest_order()
    d = me.post(f"/registry/items/{me.ids[1]}/restore").get_json()
    assert d["ok"] and d["id"] == me.ids[1] and f'id="item-{me.ids[1]}"' in d["row"] and d["count"] == 3
    assert (_row(me.ids[1])["qty_wanted"], _row(me.ids[1])["priority"], _row(me.ids[1])["removed_at"]) == (4, 1, None)
    assert me.ids[1] in me.guest_order()


def test_undo_after_adding_it_again_does_not_double_it(client, app_module):
    me = Couple(client, app_module)
    gone = me.ids[0]
    me.post(f"/registry/items/{gone}/update", delete=1)
    again = me.post("/registry/items/add", catalog_id=me.cat[0]).get_json()
    assert again["id"] == gone                    # the same gift comes back rather than a copy
    assert me.post(f"/registry/items/{gone}/restore").get_json()["ok"]
    assert sorted(me.listed()) == sorted(me.ids)


def test_reserved_gift_comes_back_with_its_reservation(client, app_module):
    me = Couple(client, app_module)
    _claim(app_module, me.slug, me.ids[0])
    me.post(f"/registry/items/{me.ids[0]}/update", delete=1)
    assert _row(me.ids[0])["archived"] == 1       # its guest's gift still points at it
    page = client.get("/registry/items").get_data(as_text=True)
    assert "Removed gifts (1)" in page and f"/registry/items/{me.ids[0]}/restore" in page
    assert me.post(f"/registry/items/{me.ids[0]}/restore", fetch=False).status_code == 302
    assert "claimed-note" in client.get("/registry/items").get_data(as_text=True)


def test_undo_lapses_after_an_hour_only_for_gifts_nobody_reserved(client, app_module):
    me = Couple(client, app_module)
    _claim(app_module, me.slug, me.ids[0])
    for i in me.ids[:2]:
        me.post(f"/registry/items/{i}/update", delete=1)
    db = _db()
    db.execute("UPDATE registry_items SET removed_at=datetime('now', '-2 hours') WHERE archived != 0")
    db.commit()
    client.get("/registry/items")
    assert _row(me.ids[0]) is not None and _row(me.ids[1]) is None
    assert me.post(f"/registry/items/{me.ids[1]}/restore").status_code == 404


def test_own_order_shows_to_guests_and_can_be_reset(client, app_module):
    me = Couple(client, app_module)
    usual = me.listed()
    want = usual[::-1]
    assert me.post("/registry/items/order", ids=",".join(map(str, want))).get_json()["ok"]
    assert me.listed() == want and me.guest_order() == want
    # one added later goes last, and a removed one comes back to its place
    extra = _db().execute("SELECT id FROM catalog_items WHERE active=1 AND id NOT IN (%s) LIMIT 1" % ",".join(map(str, me.cat))).fetchone()[0]
    new = me.post("/registry/items/add", catalog_id=extra).get_json()["id"]
    assert me.listed() == want + [new]
    me.post(f"/registry/items/{want[0]}/update", delete=1)
    me.post(f"/registry/items/{want[0]}/restore")
    assert me.listed() == want + [new]
    me.post("/registry/items/order", fetch=False, reset=1)
    assert [i for i in me.listed() if i != new] == usual


def test_sort_box_names_the_order_in_use(client, app_module):
    me = Couple(client, app_module, n=12)
    first = lambda: re.search(r'id="reg-sort">\s*<option value="">([^<]+)<',
                              app_module.app.test_client().get(f"/r/{me.slug}?lang=en").get_data(as_text=True)).group(1)
    assert first() == "Most wanted"
    me.post("/registry/items/order", ids=str(me.ids[3]))
    assert first() in ("The couple's order", "The couple&#39;s order")


def test_changing_a_gift_removed_in_another_tab_does_not_say_saved(client, app_module):
    me = Couple(client, app_module)
    me.post(f"/registry/items/{me.ids[0]}/update", delete=1)
    assert me.post(f"/registry/items/{me.ids[0]}/update", qty_wanted=5).status_code == 404
    assert _row(me.ids[0])["qty_wanted"] == 1


def test_order_ignores_junk_and_other_peoples_gifts(client, app_module):
    me = Couple(client, app_module)
    other = Couple(app_module.app.test_client(), app_module, email="other@b.com")
    r = me.post("/registry/items/order", ids=f"{other.ids[0]},x,-1,,{me.ids[2]},{me.ids[2]},{'9' * 40}")
    assert r.get_json()["ok"] and me.listed()[0] == me.ids[2] and len(me.listed()) == 3
    assert _row(other.ids[0])["position"] is None
    assert me.post("/registry/items/order", ids="nonsense").status_code == 400
    assert me.post(f"/registry/items/{other.ids[0]}/restore").status_code == 404
    assert me.post(f"/registry/items/{other.ids[0]}/update", delete=1).status_code == 404 and _row(other.ids[0])["archived"] == 0


def test_forged_requests_are_refused(client, app_module):
    me = Couple(client, app_module)
    for url in ("/registry/items/order", f"/registry/items/{me.ids[0]}/restore", f"/registry/items/{me.ids[0]}/update"):
        assert client.post(url, data={"ids": "1", "delete": "1"}, headers=FETCH).status_code in (400, 403)
    assert app_module.app.test_client().post("/registry/items/order", data={"ids": "1"}, headers=FETCH).status_code != 200


def test_removed_gift_counts_as_not_on_the_registry(client, app_module):
    me = Couple(client, app_module)
    me.post(f"/registry/items/{me.ids[0]}/update", delete=1)
    page = client.get("/registry/items").get_data(as_text=True)
    card = page[page.index(f'id="c-{me.cat[0]}"'):] if f'id="c-{me.cat[0]}"' in page else ""
    if card:
        assert "data-add-inline" in card[:card.index("</form>")]
    assert not re.search(r'name="delete"[^>]*data-confirm', page)      # undo replaces the question
