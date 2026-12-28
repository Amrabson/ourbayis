# -*- coding: utf-8 -*-
"""The preview's example couple, for tools/export_static.py: a made-up registry seen from both sides.

`seed(A)` fills the export's throwaway database by using the site itself (its own forms, as the couple and as guests), so
every page shown is a real page. `tour(A, lang)` then yields those pages, and what each form leads to. Nobody here is
real, nothing is sent, and the export runs without the network.
"""
import json
import os
import re
import sqlite3
from datetime import date, datetime, timedelta

import ob_homes

SITE = "https://amrabson.github.io/ourbayis"
SLUG = "chana-moshe"
PAYPAL = "https://paypal.me/ourbayis-example-couple"   # taken out of every page by the export
FRIEND_PAY = "https://paypal.me/ourbayis-example-friend"   # and this one, of a friend who collects for a gift
ORDER_PAY = "https://example.com/pay-for-the-order"   # and so is this one
ITEMS = (  # seed_key, how many, most wanted, open to chipping in
    ("stand-mixer-kenwood-kmix-kmx753", 1, 0, 1), ("shabbos-urn-meicham", 1, 0, 0), ("slow-cooker-for-cholent", 1, 0, 0),
    ("towel-set", 3, 0, 0), ("sheet-set-160x200-cotton-percale", 2, 1, 0), ("dinnerware-set-fleishig", 2, 1, 0),
    ("cast-iron-pot-dutch-oven-26cm", 1, 0, 0), ("stainless-pot-set-alon-4-piece", 1, 0, 0),
    ("kitchen-scale-genomsnitt-3kg", 1, 0, 0), ("frying-pan-ikea-365-ceramic-28", 1, 0, 0),
    ("shabbos-candlesticks", 1, 0, 0), ("challah-board-knife", 1, 0, 0), ("challah-cover", 1, 0, 0),
    ("havdalah-set", 1, 0, 0), ("netilas-yadayim-cup-basin", 1, 0, 0), ("duvet-double-hollofibre-premium", 1, 0, 0),
    ("iron-ironing-board", 1, 0, 0), ("floor-lamp", 1, 0, 0), ("folding-table-6-chairs-shabbos-guests", 1, 0, 0),
    ("sponja-set-squeegee-bucket-broom", 1, 0, 0),
)
HOMES = "Levi family, Herzl 12, apt 3, Jerusalem\nThe Cohens, Rashi 5, Bnei Brak\nKatz, Ben Zakai 8, Beit Shemesh"   # made up
GUEST = dict(guest_name="Rivka", guest_email="rivka@example.com", message="Mazel tov! So happy for you both.")


def _field(name, html):
    m = re.search(r'name="%s"[^>]*? value="([^"]*)"' % name, html)
    return m.group(1) if m else ""


class Person:
    """A visitor with a browser: reads pages and sends their forms."""

    def __init__(self, A, uid=None):
        self.A, self.c = A, A.app.test_client()
        if uid:
            with A.app.app_context():
                u = A.get_db().execute("SELECT id, session_ver FROM users WHERE id=?", (uid,)).fetchone()
            with self.c.session_transaction() as s:
                s["uid"], s["sv"] = u["id"], u["session_ver"]

    def get(self, url, lang=None):
        if lang:
            url += ("&" if "?" in url else "?") + "lang=" + lang
        r = self.c.get(url)
        assert r.status_code == 200, (url, r.status_code, r.headers.get("Location"))
        return r.get_data(as_text=True)

    def post(self, url, page, follow=False, headers=None, **data):
        """Send a form of `page` (its hidden token and key come from there). Returns the response."""
        html = self.get(page) if page.startswith("/") else page
        r = self.c.post(url, data=dict(csrf_token=_field("csrf_token", html), form_key=_field("form_key", html), **data),
                        headers=headers, follow_redirects=follow)
        assert r.status_code in (200, 204, 302, 303, 307), (url, r.status_code)
        return r


def _sql(q, *args, many=False):
    con = sqlite3.connect(os.environ["OB_DB_PATH"])
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(q, args).fetchall()
        con.commit()
    finally:
        con.close()
    return rows


def _ago(days, hours=0):
    return (datetime.now() - timedelta(days=days, hours=hours)).strftime("%Y-%m-%d %H:%M:%S")


def _simcha():
    """About seven weeks away, on a Sunday to Thursday."""
    day = date.today() + timedelta(days=50)
    while day.weekday() in (4, 5):
        day += timedelta(days=1)
    return day


def _order_moves(req_id, *steps):
    """Move an order along: (status, days ago) in turn, with the log lines its tracking page reads."""
    for status, days in steps:
        _sql("UPDATE concierge_requests SET status=? WHERE id=?", status, req_id)
        _sql("INSERT INTO concierge_log (request_id, created_at, kind) VALUES (?,?,?)", req_id, _ago(days), "status:" + status)
    _sql("UPDATE concierge_requests SET created_at=?, eta_date=? WHERE id=?", _ago(steps[0][1] + 1),
         (date.today() + timedelta(days=6)).isoformat(), req_id)


def quiet(A):
    A.ob_mail.configured = lambda: True          # the pages say what they say on a site that sends email ...
    A.ob_mail.enqueue = lambda *a, **k: None     # ... and nothing is ever sent
    A.registry_share_url = lambda *a, **k: SITE + "/demo/registry/"   # what the QR code opens


def seed(A):
    """The couple, their registry and what already happened on it. Returns the state `tour` needs."""
    quiet(A)
    fresh = Person(A)   # an account that hasn't opened a registry yet
    fresh.post("/signup", "/signup", name="Chana", email="new@example.com", password="only-an-example-1")
    couple = Person(A)
    couple.post("/signup", "/signup", name="Chana & Moshe", email="chana@example.com", password="only-an-example-1")
    new, uid = (_sql("SELECT id FROM users WHERE email=?", e)[0]["id"] for e in ("new@example.com", "chana@example.com"))
    couple = Person(A, uid)
    couple.post("/registry/new", "/registry/new", title="Our new bayis in Yerushalayim",
                title_he="הבית החדש שלנו בירושלים", couple_names="Chana & Moshe", couple_names_he="חנה ומשה",
                event_type="wedding", event_date=_simcha().isoformat(), city="Yerushalayim",
                message="Thank you for helping us set up our first home. Big or small, we'll think of you when we use it.",
                message_he="תודה שאתם עוזרים לנו להקים את הבית הראשון שלנו. גדולה או קטנה, ניזכר בכם בכל שימוש.",
                visibility="unlisted", delivery_note="Rechov Hadugma 8, apt 3, Jerusalem. Phone: 050-000-0000",
                delivery_note_he="רחוב הדוגמה 8, דירה 3, ירושלים. טלפון: 050-000-0000", paypal_url=PAYPAL, cover="rimonim",
                us_kind="zelle", us_zelle="chana@example.com", us_holder="Chana Example")
    reg = _sql("SELECT * FROM registries WHERE user_id=?", uid)[0]
    _sql("UPDATE registries SET slug=?, views=143, created_at=? WHERE id=?", SLUG, _ago(30), reg["id"])
    rid, ids = reg["id"], {}
    for n, (key, qty, top, chip) in enumerate(ITEMS):
        c = _sql("SELECT * FROM catalog_items WHERE seed_key=?", key)[0]
        couple.post("/registry/items/add", "/registry/items", catalog_id=c["id"])
        row = _sql("SELECT id FROM registry_items WHERE registry_id=? AND catalog_id=?", rid, c["id"])[0]
        ids[key] = row["id"]
        _sql("UPDATE registry_items SET qty_wanted=?, priority=?, chip_in=? WHERE id=?", qty, top, chip, row["id"])
    _sql("DELETE FROM rate_events")

    def give(key, name, message, days, status, email="", **how):
        """One gift from a guest, through the gift window; then as far along as `status`."""
        g = Person(A)
        r = g.post(f"/r/{SLUG}/claim/{ids[key]}", f"/r/{SLUG}", guest_name=name, message=message, guest_email=email,
                   **dict(dict(give="buy"), **how))
        token = r.headers["Location"].split("/g/")[1].split("?")[0]
        cid = _sql("SELECT MAX(id) AS id FROM claims")[0]["id"]
        if status != "reserved":
            g.post(f"/g/{token}/report", f"/g/{token}")
        if status == "received":
            couple.post(f"/claim/{cid}/confirm", "/dashboard")
        _sql("UPDATE claims SET created_at=?, expires_at=CASE WHEN expires_at IS NULL THEN NULL ELSE ? END WHERE id=?",
             _ago(days, cid), _ago(days - 14), cid)
        _sql("DELETE FROM rate_events")
        return cid, token

    urn, _ = give("shabbos-urn-meicham", "Savta Miriam", "Mazel tov, sweethearts. May it always be full.", 21, "received",
                  "miriam@example.com")
    sticks, _ = give("shabbos-candlesticks", "The Feldmans, Manchester", "Mazel tov from all of us!", 17, "received")
    give("towel-set", "Tante Chaya", "For the new home, with love.", 9, "received")
    give("stand-mixer-kenwood-kmix-kmx753", "Uncle Shmuel", "Challah for everyone!", 12, "received", give="chip", chip_amount="350")
    give("stand-mixer-kenwood-kmix-kmx753", "Rivky & Duvi", "", 4, "reported", give="chip", chip_amount="200")
    give("challah-board-knife", "Devorah K.", "It should arrive on Tuesday.", 3, "reported")
    give("sheet-set-160x200-cotton-percale", "משפחת לוי", "מזל טוב! שתזכו לבנות בית נאמן בישראל.", 2, "reserved")
    for name, amount, cur, msg, days, got in (("Zaidy & Bubby Klein", "500", "USD", "Buy yourselves something nice.", 14, True),
                                              ("Yossi from yeshiva", "180", "ILS", "Mazel tov!!", 1, False)):
        g = Person(A)
        g.post(f"/r/{SLUG}/cash", f"/r/{SLUG}", guest_name=name, amount=amount, currency=cur, message=msg)
        cid = _sql("SELECT MAX(id) AS id FROM claims")[0]["id"]
        if got:
            couple.post(f"/claim/{cid}/confirm", "/dashboard")
        _sql("UPDATE claims SET created_at=? WHERE id=?", _ago(days), cid)
    couple.post(f"/claim/{urn}/thanked", "/dashboard/thanks")
    couple.get(f"/r/{SLUG}?preview=1")   # they have looked at it as a guest, and sent the link round
    couple.post("/dashboard/shared", "/dashboard")
    couple.post(f"/claim/{sticks}/thanked", "/dashboard/thanks")
    couple.post("/registry/receipts", "/registry/receipts", claim_id=urn, got_on=(date.today() - timedelta(days=12)).isoformat(),
                warranty_until=(date.today() + timedelta(days=353)).isoformat(), note="Receipt in the kitchen drawer")
    for what, who, days, side, done in (("Soup pot, 5 litres", "Aunt Shira", 9, "fleishig", "done"),
                                        ("Glass mixing bowls", "The Kleins", 6, "pareve", ""), ("Cheese knife", "", 4, "milchig", "")):
        couple.post("/registry/receipts", "/registry/receipts", name=what, giver=who, store="",
                    got_on=(date.today() - timedelta(days=days)).isoformat())
        key = "r%d" % _sql("SELECT MAX(id) AS id FROM home_records")[0]["id"]
        couple.post("/registry/keilim", "/registry/keilim", **{"side_" + key: side, "tevila_" + key: done})
    couple.post("/dashboard/thanks/outside", "/dashboard/thanks", giver_name="Cohen family", gift="Salad bowl", lang="en")

    asker = Person(A)
    r = asker.post(f"/r/{SLUG}/ask", f"/r/{SLUG}/ask?item={ids['dinnerware-set-fleishig']}", item=ids["dinnerware-set-fleishig"],
                   guest_name="Esty", guest_email="esty@example.com", body="Is this one for milchig or fleishig?")
    q_url = r.headers["Location"].split("?")[0]
    q = _sql("SELECT MAX(id) AS id FROM questions")[0]["id"]
    couple.post("/registry/questions", "/registry/questions", id=q, answer="Fleishig. We already have a milchig set, thank you!",
                shown="1")
    asker.post(f"/r/{SLUG}/ask", f"/r/{SLUG}/ask", guest_name="Shani", body="Which colour towels do you like?",
               item=ids["towel-set"])
    asker.post(f"/r/{SLUG}/bracha", f"/r/{SLUG}", guest_name="Malky, Lakewood", message="Mazel tov! Wishing you a home full of simcha.")
    couple.post(f"/registry/items/{ids['sponja-set-squeegee-bucket-broom']}/bought", "/registry/left")
    lost = Person(A)   # she knows their names and not their link
    lost.post("/find/ask", "/find?q=Chana+Moshe", q="Chana & Moshe", guest_name="Faigy", guest_email="faigy@example.com")

    # the couple's own order with us, on its way
    own = [ids["floor-lamp"], ids["iron-ironing-board"]]
    price = couple.post("/registry/left/order", "/registry/left/order", item=own).get_data(as_text=True)
    own_form = dict(item=own, step="order", guest_name="Chana", guest_email="chana@example.com", currency="ILS", consent="1",
                    recipient_name="Chana & Moshe", street="Rechov Hadugma 8", apt="3", city="Jerusalem")
    couple.post("/registry/left/order", price, **own_form)
    for q in _sql("SELECT id FROM concierge_requests"):
        _order_moves(q["id"], ("quoted", 4), ("paid", 3), ("ordered", 2))
    _sql("DELETE FROM rate_events")
    _sql("DELETE FROM funnel_events")
    return dict(uid=uid, new=new, rid=rid, ids=ids, q_url=q_url)


def _copy(path, into):
    con = sqlite3.connect(path)
    con.backup(into)
    con.close()
    return into


def tour(A, st, lang):
    """The example pages in `lang`, as (pages, folders, nexts, answers):
    pages    [dict(folder, html, side, folders, nexts)], the last two only for this page (order links repeat between gifts)
    folders  {url: folder} for links; nexts {form action: folder or {way: folder}}; answers {form action: JSON text}
    What a form leads to is tried on the database and then undone, so all pages show the same moment."""
    ready = _copy(os.environ["OB_DB_PATH"], sqlite3.connect(":memory:"))
    pages, nexts, answers = {}, {}, {}
    couple, guest = Person(A, st["uid"]), Person(A)
    out = []

    def show(who, url, folder, html=None):
        html = html or who.get(url, lang)
        out.append(dict(folder=folder, html=html, side="guest" if who is guest else "couple", folders={}, nexts={}))
        pages.setdefault(url, folder)
        return html

    def sent(who, asks, url, folder):
        """The page after an order, and the tracking page it links to."""
        html = show(asks, url, folder, who.get("/concierge/thanks?done=1", lang))
        here = out[-1]
        todo = re.findall(r'href="(/o/[^"?#]+)', html)
        for link in todo:   # and from there, the pages of the gifts ordered together with it
            if link not in here["folders"]:
                here["folders"][link] = f"{folder}/track-{A._track_signer().loads(link.split('/')[2])}"
                page = who.get(link, lang)
                todo += re.findall(r'href="(/o/[^"?#]+)', page)
                out.append(dict(folder=here["folders"][link], html=page, side=here["side"], folders=here["folders"], nexts={}))

    def undo():
        con = sqlite3.connect(os.environ["OB_DB_PATH"])
        ready.backup(con)
        con.close()

    # ---- the couple
    show(guest, "/demo", "demo")
    out[0]["side"] = "list"
    for url, folder in (("/dashboard", "dashboard"), ("/registry/items", "manage"), ("/registry/left", "left-to-buy"),
                        ("/registry/questions", "questions"), ("/dashboard/thanks", "thank-yous"), ("/registry/receipts", "receipts"),
                        ("/registry/keilim", "keilim"),
                        ("/registry/share", "share"), ("/registry/share/picture", "share-picture"), ("/dashboard/print", "print"),
                        ("/registry/told", "told-us"), ("/dashboard/list", "paper-list"),
                        ("/dashboard/keepsake", "keepsake"), ("/registry/check", "list-check"), ("/registry/edit", "edit-registry"),
                        ("/registry/items/starter", "starter-packs"), ("/registry/people", "people"),
                        ("/account", "account"), ("/registry/left/order", "order-whats-left"),
                        ("/registry/left/order?all=1", "order-whats-left/all")):
        show(couple, url, "demo/" + folder)
    fresh = Person(A, st["new"])
    form = show(fresh, "/registry/new", "demo/new-registry")
    fresh.post("/registry/new", form, couple_names="Rivka & Dovid", event_type="wedding", city="Jerusalem")
    fresh.get("/dashboard", lang)                                       # "your registry is live" is said once
    show(fresh, "/dashboard#start", "demo/first-gifts")                 # what a couple sees before the first gift is on
    live = _sql("SELECT * FROM registry_items WHERE registry_id=? AND archived=0", st["rid"])
    for r in live:
        for what in ("edit", "swap"):
            url = f"/registry/items/{r['id']}/{what}"
            res = couple.c.get(url + "?lang=" + lang)
            if res.status_code == 200:
                show(couple, url, f"demo/{what}/{r['id']}", res.get_data(as_text=True))
    dash = couple.get("/dashboard/thanks", lang)
    for url in sorted(set(re.findall(r'href="(/dashboard/thanks/[^"/]+/card)', dash))):
        show(couple, url, "demo/thank-you-card/" + url.split("/")[3])
    for url in sorted(set(re.findall(r'href="(/o/[^"?#]+)', couple.get("/registry/left", lang)))):
        n = A._track_signer().loads(url.split("/")[2])
        show(couple, url, f"demo/our-order/{n}")
    pick = [i for i in (st["ids"]["cast-iron-pot-dutch-oven-26cm"], st["ids"]["duvet-double-hollofibre-premium"])]
    price = couple.post("/registry/left/order", f"/registry/left/order?lang={lang}", item=pick).get_data(as_text=True)
    show(couple, "/registry/left/order#price", "demo/order-whats-left/price", price)
    couple.post("/registry/left/order", price, item=pick, step="order", guest_name="Chana", guest_email="chana@example.com",
                currency="ILS", consent="1", recipient_name="Chana & Moshe", street="Rechov Hadugma 8", apt="3", city="Jerusalem")
    sent(couple, couple, "/concierge/thanks#own", "demo/order-whats-left/sent")
    undo()
    couple = Person(A, st["uid"])   # and forget what that browser remembered
    nexts["/registry/left/order"] = {"choose": "demo/order-whats-left/price", "send": "demo/order-whats-left/sent"}
    nexts["/signup"], nexts["/login"], nexts["/registry/new"] = "demo/new-registry", "demo/dashboard", "demo/first-gifts"
    nexts["/registry/edit"] = "demo/dashboard"
    nexts["/registry/told"], nexts["/dashboard/list"] = "demo/dashboard", "demo/paper-list"
    for start in ("/checklist/start", "/build-my-list/start"):
        nexts[start] = "demo/manage"

    # ---- a guest
    home = f"/r/{SLUG}"
    show(guest, home, "demo/registry")
    show(guest, st["q_url"], "demo/question")
    show(guest, f"{home}/ask", "demo/ask")
    nexts[f"{home}/ask"] = "demo/question"
    r = guest.post(f"{home}/us", home + "?lang=" + lang, headers={"X-Requested-With": "fetch", "Accept": "application/json"})
    answers[f"{home}/us"] = json.dumps(r.get_json(), ensure_ascii=False)
    show(guest, "/find?q=Chana", "demo/find")
    nexts["/find"] = "demo/find"
    g = Person(A)
    g.post("/find/ask", f"/find?q=Chana+Moshe&lang={lang}", q="Chana & Moshe", guest_name="Rivka", guest_email="rivka@example.com")
    show(guest, "/find#asked", "demo/find/asked", g.get("/find", lang))
    nexts["/find/ask"] = "demo/find/asked"
    undo()
    shop = guest.get(home, lang)
    open_ids = [r["id"] for r in live if f'action="{home}/claim/{r["id"]}"' in shop]
    for i in open_ids:
        ask = f"{home}/ask?item={i}"
        if ask in shop:
            show(guest, ask, f"demo/ask/{i}")
        ways = {}
        for way in ("buy", "cash", "chip", "order"):
            g = Person(A)
            page = g.get(home, lang)
            how = dict(GUEST, give=way, **({"chip_amount": "150"} if way == "chip" else {}))
            res = g.post(f"{home}/claim/{i}", page, **how)
            to = res.headers.get("Location", "")
            if res.status_code == 307:
                form = g.post(to, page, **how).get_data(as_text=True)
                folder = f"demo/order/{i}"
                show(guest, to.split("#")[0].replace("&amp;", "&"), folder, form)
                done = g.post(to.split("?")[0], form, reg=SLUG, ri=i, qty="1", currency="USD", consent="1", **GUEST)
                assert "/concierge/thanks" in done.headers["Location"], (i, done.status_code)
                out[-1]["nexts"][to.split("?")[0]] = folder + "/sent"
                sent(g, guest, f"/concierge/thanks#{i}", folder + "/sent")
                ways[way] = folder
            elif "/g/" in to:
                url = to.split("?")[0].split("#")[0]
                kind = _sql("SELECT kind FROM claims ORDER BY id DESC LIMIT 1")[0]["kind"]
                if (way == "cash") != (kind == "cash") or (way == "chip") != (kind == "chip"):
                    undo()
                    continue   # this gift doesn't have that way
                folder = f"demo/gift/{i}-{way}"
                mine = g.get(url + "?done=1", lang)
                show(guest, url, folder, mine)
                if way == "buy" and url + "/order" in mine:   # they'd rather we order it after all
                    show(g, url + "/order", folder + "/order")
                    out[-1]["side"] = "guest"
                    nexts[url + "/order"] = f"demo/order/{i}/sent"
                g.post(url + "/report", mine)
                show(guest, url + "#sent", folder + "/sent", g.get(url, lang))
                nexts[url + "/report"] = folder + "/sent"
                ways[way] = folder
            undo()
            _sql("DELETE FROM rate_events")
        nexts[f"{home}/claim/{i}"] = ways
    # money for anything, and a basket
    g = Person(A)
    url = g.post(f"{home}/cash", home + "?lang=" + lang, amount="250", currency="ILS", **GUEST).headers["Location"].split("?")[0]
    show(guest, url, "demo/gift/money", g.get(url + "?done=1", lang))
    nexts[f"{home}/cash"] = "demo/gift/money"
    undo()
    in_bag = [i for i in open_ids if f'data-basket-add="{i}"' in shop]   # not the one guests give together
    show(guest, f"{home}/basket?items=" + ",".join(map(str, in_bag)), "demo/basket")
    pages[f"{home}/basket"] = "demo/basket"
    three = [i for i in open_ids if "order" in nexts[f"{home}/claim/{i}"]][:3]
    g = Person(A)
    lines = g.get(f"{home}/basket?items=" + ",".join(map(str, three)), lang)
    for key, ways in (("buy", ["buy"] * 3), ("order", ["order"] * 3)):
        how = dict(GUEST, item=three, **{f"give_{i}": w for i, w in zip(three, ways)})
        res = g.post(f"{home}/basket", lines, **how)
        if key == "buy":
            url = res.headers["Location"].split("?")[0]
            mine = g.get(url + "?done=1", lang)
            show(guest, url, "demo/basket/reserved", mine)
            show(guest, url + "/order", "demo/basket/order-instead")
            for one in re.findall(r'order\?claim=(\d+)', mine):   # one gift of the basket: the same example
                pages[f"{url}/order?claim={one}"] = "demo/basket/order-instead"
            nexts[url + "/order"] = "demo/basket/order-sent"
            g.post(url + "/report", mine, claim=[r["id"] for r in _sql("SELECT id FROM claims ORDER BY id DESC LIMIT 3")])
            show(guest, url + "#sent", "demo/basket/on-its-way", g.get(url, lang))
            nexts[url + "/report"] = "demo/basket/on-its-way"
        else:
            page = res.get_data(as_text=True)
            show(guest, "#basket-order", "demo/basket/order", page)
            g.post(f"{home}/basket", page, step="order", currency="USD", consent="1", **how)
            sent(g, guest, "/concierge/thanks#basket", "demo/basket/order-sent")
        undo()
        _sql("DELETE FROM rate_events")
        g = Person(A)
        lines = g.get(f"{home}/basket?items=" + ",".join(map(str, three)), lang)
    nexts[f"{home}/basket"] = {"buy": "demo/basket/reserved", "cash": "demo/basket/reserved", "order": "demo/basket/order",
                               "send": "demo/basket/order-sent"}
    # a gift that isn't on the registry: a few to choose from, each with its order form
    A.ELSE_MAX = 12
    others = show(guest, f"{home}/something-else", "demo/something-else")
    nexts[f"{home}/something-else"] = "demo/something-else"
    one = ""
    for url in dict.fromkeys(re.findall(r'href="(/concierge/[^"]+)"', others)):
        one = url.split("?")[0]
        show(guest, url, "demo/something-else/" + one.rsplit("/", 1)[1])
        out[-1]["nexts"][one] = "demo/something-else/sent"
    g = Person(A)
    g.post(one, f"{one}?to={SLUG}&lang={lang}", to=SLUG, guest_name="Rivka", guest_email="rivka@example.com", currency="USD",
           consent="1")
    sent(g, guest, "/concierge/thanks#other", "demo/something-else/sent")
    undo()
    # a whole set for the couple: the set, its full price, and after sending it
    todo = re.findall(r'href="(/sets/[^"?]+)\?to=', others)
    for one in todo:
        folder = "demo/something-else/set-" + one.rsplit("/", 1)[1]
        todo += [u for u in dict.fromkeys(re.findall(r'href="(/sets/[^"?]+)\?to=', show(guest, f"{one}?to={SLUG}", folder)))
                 if u not in todo]
        out[-1]["nexts"][one + "/order"] = {"choose": folder + "/order", "send": "demo/something-else/set-sent"}
        g = Person(A)
        form = show(guest, f"{one}/order?to={SLUG}", folder + "/order")
        out[-1]["nexts"][one + "/order"] = {"send": "demo/something-else/set-sent"}
        out[-1]["folders"][one] = folder
    g.post(one + "/order", f"{one}/order?to={SLUG}&lang={lang}", to=SLUG, guest_name="Rivka", guest_email="rivka@example.com",
           currency="USD", consent="1")
    sent(g, guest, "/concierge/thanks#set", "demo/something-else/set-sent")
    undo()
    # friends give a set together: whoever starts it, the page friends open, and ordering it
    g = Person(A)
    start = f"/together/new?set=baking&to={SLUG}"
    form = show(guest, start, "demo/together", g.get(start, lang))
    pages["/together/new"] = "demo/together"
    items = re.findall(r'name="item" value="(\d+)"', form)
    mine = g.post("/together/new", form, set="baking", item=items, to=SLUG, name="Rivka", email="rivka@example.com",
                  currency="USD", mine="36", pay=FRIEND_PAY, how="Zelle 555-0100",
                  by_date=(date.today() + timedelta(days=12)).isoformat()).headers["Location"]
    nexts["/together/new"] = "demo/together/mine"
    friends = re.search(r'data-copy="https?://[^"]*?(/together/[^"?]+)', g.get(mine, lang)).group(1)
    for name, amount, words in (("Devorah", "25", {"en": "Mazal tov! Save us a piece of the first kugel.",
                                                  "he": "מזל טוב! שמרו לנו חתיכה מהקוגל הראשון."}[lang]), ("Shira", "18", "")):
        f = Person(A)
        f.post(friends, f.get(friends, lang), name=name, amount=amount, words=words)
        if name == "Devorah":
            f.post(friends, f.get(friends, lang), do="sent")
    f = Person(A)
    show(guest, friends, "demo/together/friends", f.get(friends, lang))
    f.post(friends, f.get(friends, lang), name="Naomi", amount="36")
    nexts[friends] = "demo/together/joined"
    page = show(guest, friends + "#in", "demo/together/joined", f.get(friends, lang))
    pages[re.search(r'data-my-gift="([^"]+)"', page).group(1)] = "demo/together/joined"
    page = show(guest, mine, "demo/together/mine", g.get(mine, lang))
    nexts[mine] = "demo/together/order"
    how = dict(give="order", guest_name="Rivka", guest_email="rivka@example.com", message=_field("message", page))
    to = g.post(mine, page, **how).headers["Location"]
    show(guest, "/together#order", "demo/together/order", g.post(to, page, **how).get_data(as_text=True))
    out[-1]["nexts"]["/sets/baking/order"] = {"send": "demo/something-else/set-sent"}
    undo()
    _sql("DELETE FROM rate_events")
    # one gift to several homes: the form, the total, and after sending it
    g, several = Person(A), "/send/several/towel-set"
    form = show(guest, several, "demo/homes", g.get(several, lang))
    nexts[several] = "demo/homes/total"
    total = g.post(several, form, do="next", paste=HOMES).get_data(as_text=True)
    show(guest, several + "#total", "demo/homes/total", total)
    out[-1]["nexts"][several] = "demo/homes/sent"
    g.post(several, total, do="send", list=ob_homes.pack(ob_homes.parse(HOMES)), guest_name="Rivka", guest_email="rivka@example.com",
           currency="USD", consent="1")
    sent(g, guest, "/concierge/thanks#homes", "demo/homes/sent")
    undo()
    # remember a simcha: after asking, and the page the emails link to
    g = Person(A)
    show(guest, "/remember?sent=1", "demo/remember/sent", g.get("/remember?sent=1", lang))
    with A.app.test_request_context("/"):
        mine = "/remember/" + A._dates_token(GUEST["guest_email"])
    for who, kind, day in (("Chana and Moshe" if lang == "en" else "חנה ומשה", "anniversary", date.today() - timedelta(days=300)),
                           ("Shira" if lang == "en" else "שירה", "wedding", date.today() + timedelta(days=80))):
        g.post(mine, g.get(mine, lang), who=who, kind=kind, on_date=day.isoformat())
    show(guest, "/remember/mine", "demo/remember/dates", g.get(mine, lang))
    undo()
    # an order from the catalog, with no registry
    g = Person(A)
    form = g.get("/concierge/shabbos-candlesticks", lang)
    g.post("/concierge/shabbos-candlesticks", form, guest_name="Rivka", guest_email="rivka@example.com", currency="USD", consent="1",
           recipient_name="The Example family", street="Rechov Hadugma 12", city="Jerusalem")
    sent(g, guest, "/concierge/thanks", "demo/order/sent")
    # the same order once we've sent the total: a payment link, and until when to pay
    (link, folder), = out[-1]["folders"].items()
    order = int(folder.rsplit("-", 1)[1])
    _order_moves(order, ("quoted", 2))
    _sql("UPDATE concierge_requests SET pay_link=?, pay_by=? WHERE id=?", ORDER_PAY,
         A._concierge_pay_by(_sql("SELECT * FROM concierge_requests WHERE id=?", order)), order)
    show(guest, "/o/to-pay", "demo/order/to-pay", g.get(link, lang))
    out[-1]["folders"][link] = "demo/order/to-pay"
    nexts["/concierge/"] = "demo/order/sent"
    undo()
    return out, pages, nexts, answers

