# -*- coding: utf-8 -*-
"""What people type and paste (scheduled run 2026-12-31). WhatsApp, a phone's contacts and Word put marks nobody sees around a copied
address or number. A price ends in .90. On a French or Belgian keyboard the comma is the decimal point."""
import json
import os
import re
import sqlite3
import subprocess
from pathlib import Path

import pytest

from conftest import add_item, create_registry, get_csrf, get_form_key, signup
from test_concierge_packet import _admin, _catalog, _post
from test_typing_direction import _node

MARKED = ["\u202a%s\u202c", "%s\u200f", "\u200e%s", "\u200b%s\ufeff", "\xa0%s\xa0", "\u2066%s\u2069"]


def _db():
    db = sqlite3.connect(os.environ["OB_DB_PATH"])
    db.row_factory = sqlite3.Row
    return db


def _one(sql, *args):
    db = _db()
    try:
        return db.execute(sql, args).fetchone()
    finally:
        db.close()


# ------------------------------------------------------------------ marks that can't be seen
@pytest.mark.parametrize("marked", MARKED)
def test_an_address_with_marks_is_the_address(client, app_module, marked):
    signup(client, email=marked % "a@b.com")
    assert _one("SELECT email FROM users")["email"] == "a@b.com"
    for typed in ("a@b.com", marked % "A@b.com"):
        c = app_module.app.test_client()
        page = c.get("/login").get_data(as_text=True)
        r = c.post("/login", data=dict(csrf_token=get_csrf(page), email=typed, password="password1"))
        assert r.status_code == 302, ascii(typed)


def test_addresses_saved_before_are_put_right(client, app_module):
    """Migration 83. Without it an account saved with the marks couldn't log in any more, not even by pasting."""
    import ob_db
    signup(client, email="a@b.com")
    signup(app_module.app.test_client(), email="c@d.com")
    db = _db()
    db.execute("UPDATE users SET email=? WHERE email='a@b.com'", ("\u202aa@b.com\u202c",))
    db.execute("INSERT INTO users (email, pw_hash, name) VALUES (?, 'x', 'Again')", ("c@d.com\u200f",))
    for _twice in range(2):
        ob_db._m083_addresses_as_they_look(db)
        assert [r["email"] for r in db.execute("SELECT email FROM users ORDER BY id")] == ["a@b.com", "c@d.com", "c@d.com\u200f"]
    db.commit()
    db.close()
    c = app_module.app.test_client()
    r = c.post("/login", data=dict(csrf_token=get_csrf(c.get("/login").get_data(as_text=True)), email="a@b.com", password="password1"))
    assert r.status_code == 302


def test_an_email_goes_to_the_address_as_it_looks(client, app_module):
    """Migration 83 put right the addresses of couples, guests and orders. One saved for a reminder, a question or a simcha to remember still has
    its marks, so they come off again when an email is written."""
    with app_module.app.app_context():
        db = app_module.get_db()
        for to in ("\u202arivka@example.com\u202c", "\u200eleah@example.com\ufeff "):
            assert app_module.ob_mail.enqueue(db, to, "Subject", "Body", reply_to=to)
        sent = [tuple(r) for r in db.execute("SELECT to_addr, reply_to FROM mail_outbox ORDER BY id DESC LIMIT 2")]
    assert sent == [("leah@example.com",) * 2, ("rivka@example.com",) * 2]


def test_a_guests_address_and_the_link_of_a_gift(client, app_module):
    signup(client)
    create_registry(client)
    add_item(client, url="\u202ahttps://ksp.co.il/web/item/123\u202c")
    item = _one("SELECT id, url FROM registry_items")
    assert item["url"] == "https://ksp.co.il/web/item/123"
    slug = _one("SELECT slug FROM registries")["slug"]
    guest = app_module.app.test_client()
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    guest.post(f"/r/{slug}/claim/{item['id']}", data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page), give="buy",
                                                          guest_name="Rivka", guest_email="\u202arivka@example.com\u202c"))
    assert _one("SELECT guest_email FROM claims")["guest_email"] == "rivka@example.com"


def test_names_messages_and_passwords_stay_as_typed(app_module):
    app = app_module.app
    typed = dict(name="שרה\u200f", message="שלום!\u200f", password="\u200fpass", email="a@b.com\u200f")
    with app.test_request_context("/signup", method="POST", data=typed):
        app_module.as_it_looks()
        form = app_module.request.form
        assert [form[k] for k in ("name", "message", "password")] == [typed[k] for k in ("name", "message", "password")]
        assert form["email"] == "a@b.com"


def test_every_box_for_an_address_or_a_link_is_one_of_them(app_module):
    """A new form's email, phone or link box has to be in PLAIN_BOXES."""
    missing = set()
    for f in (Path(app_module.__file__).parent / "templates").rglob("*.html"):
        for tag in re.findall(r"<input\b[^>]*>", f.read_text(encoding="utf-8")):
            name = re.search(r'\bname="(\w+)"', tag)
            if name and re.search(r'type="(?:email|url|tel)"|inputmode="(?:url|decimal)"', tag) and name.group(1) not in app_module.PLAIN_BOXES:
                missing.add(name.group(1))
    assert not missing


def test_a_phone_number_from_whatsapp_in_the_list_of_homes(app_module):
    import ob_homes
    import ob_security
    line = "Levi, Herzl 12, Jerusalem, \u202a+972\xa050\u2011123\u20114567\u202c"   # as an iPhone copies it
    assert ob_homes.parse(ob_security.plain(line)) == [
        dict(name="Levi", street="Herzl 12", apt="", city="Jerusalem", phone="+972 50-123-4567")]
    assert "paste" in app_module.PLAIN_BOXES


# ------------------------------------------------------------------ amounts
@pytest.mark.parametrize("raw,want", [
    ("89.90", "89.90"), ("89,90", "89.90"), ("36,5", "36.5"), ("1,299", "1299"), ("1.299", "1299"), ("1,299.90", "1299.90"),
    ("1.299,90", "1299.90"), ("1 299,90", "1299.90"), ("1,250,000", "1250000"), ("₪250", "250"), ("250 ₪", "250"), ("€36", "36"),
    ("250 ש״ח", "250"), ('250 ש"ח', "250"), ("NIS 250", "250"), ("250.", "250."), ("$1,250.50", "1250.50"),
    ("", ""), (None, ""), ("abc", ""), ("-5", ""), ("inf", ""), ("1e400", ""), ("1,2,3", ""), ("12 or 14", "")])
def test_an_amount_as_people_write_it(app_module, raw, want):
    import ob_money
    got = ob_money.typed_number(raw)
    assert got == want
    assert not got or ob_money.to_minor(got) >= 0


def test_a_price_with_agorot_is_rounded(client, app_module):
    signup(client)
    create_registry(client)
    for typed, saved in (("89.90", 90), ("1,299.90", 1300), ("₪250", 250), ("89.40", 89)):
        add_item(client, name="Pot " + typed, price_nis=typed, url="")
        assert _one("SELECT price_nis FROM registry_items WHERE name=?", "Pot " + typed)["price_nis"] == saved
    item = _one("SELECT id FROM registry_items ORDER BY id DESC LIMIT 1")["id"]
    page = client.get(f"/registry/items/{item}/edit").get_data(as_text=True)
    assert 'name="price_nis" type="number" min="0" max="99999" step="any"' in page   # else the browser wants 89 or 90
    client.post(f"/registry/items/{item}/edit", data=dict(csrf_token=get_csrf(page), name="Pot", qty_wanted="1", price_nis="129.90"))
    assert _one("SELECT price_nis FROM registry_items WHERE id=?", item)["price_nis"] == 130
    assert 'name="price_nis" type="number" min="0" max="99999" step="any"' in client.get("/registry/items").get_data(as_text=True)
    guest = app_module.app.test_client().get("/concierge/link").get_data(as_text=True)
    assert re.search(r'name="link_price" type="number"[^>]*step="any"', guest)


def test_a_part_of_a_gift_with_a_comma(app_module):
    """€36,50 was written down as €3,650."""
    amount = app_module._pool_amount
    assert [amount(x) for x in ("36,50", "36.50", "36 €", "1,250", "1.250")] == [3650, 3650, 3600, 125000, 125000]
    assert [amount(x) for x in ("", "abc", "0", "-5", "99999999999")] == [None] * 5


def test_the_operators_boxes_take_agorot(client, app_module):
    _catalog()
    _post(client, "test-kettle")
    admin = _admin(app_module)
    tok = get_csrf(admin.get("/admin/concierge/1").get_data(as_text=True))
    admin.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis="29.90"))
    row = _one("SELECT delivery_nis, delivery_exact FROM concierge_requests")
    assert (row["delivery_nis"], row["delivery_exact"]) == (30, 1)
    admin.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis=""))
    admin.post("/admin/concierge/1/delivery", data=dict(csrf_token=tok, delivery_nis="free"))
    assert _one("SELECT delivery_nis FROM concierge_requests")["delivery_nis"] == 30   # not 0
    assert [app_module._store_charge(x) for x in ("1,194.90", "89,90", "", "0")] == [1195, 90, 0, 0]
    for junk in ("abc", "-5", "1e9"):
        with pytest.raises(ValueError):
            app_module._store_charge(junk)


@pytest.mark.skipif(not _node(), reason="node not installed")
def test_the_page_puts_it_right_before_the_browser_refuses_it():
    js = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
    code = js[js.index("  var UNSEEN"):js.index("  // (end of numberIn)")]
    mails = {"\u202arivka@example.com\u202c": "rivka@example.com", "mailto:rivka@example.com": "rivka@example.com",
             "Rivka Stern <rivka@example.com> ": "rivka@example.com", "rivka@example.com": "rivka@example.com", "rivka": "rivka"}
    numbers = {"₪1,299.90": "1299.90", "\u200f300 ₪": "300", "89,90": "89.90", "1 299": "1299", "250 ש״ח": "250", "NIS 45.5": "45.5",
               "300": "", "2 or 3": "", "-5": "", "abc": "", "1.299,90": ""}
    r = subprocess.run(["node", "-e", code + "\nconsole.log(JSON.stringify([%s.map(plain).map(mailIn), %s.map(plain).map(numberIn)]));"
                        % (json.dumps(list(mails)), json.dumps(list(numbers)))], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [list(mails.values()), list(numbers.values())]


# ------------------------------------------------------------------ a link in a sentence
def test_a_stores_share_text_in_the_couples_own_form(client):
    signup(client)
    create_registry(client)
    link = "https://ksp.co.il/web/item/123"
    add_item(client, name="Shared", url=f"Look at this! {link}")
    item = _one("SELECT id, url FROM registry_items")
    assert item["url"] == link
    page = client.get(f"/registry/items/{item['id']}/edit").get_data(as_text=True)
    client.post(f"/registry/items/{item['id']}/edit", data=dict(csrf_token=get_csrf(page), name="Shared", qty_wanted="1", price_nis="10",
                                                                url=f"{link}9 תראו"))
    assert _one("SELECT url FROM registry_items")["url"] == link + "9"


# ------------------------------------------------------------------ a list out of WhatsApp
CHATS = ["[31/12/2026, 10:22:11] Rivka Stern: %s", "[12/31/26, 10:22:11\u202fAM] Rivka: %s", "[31/12, 10:22] Rivka: %s", "[12/31, 10:22 pm] +972 50-123-4567: %s",
         "[10:22, 31.12.2026] ~ Rivka: %s", "[10:22 AM, 12/31/2026] רבקה: %s", "31/12/2026, 10:22 - Rivka: %s", "31.12.2026, 10:22 - רבקה: %s"]


@pytest.mark.parametrize("chat", CHATS)
def test_messages_copied_together_are_their_gifts(app_module, chat):
    import ob_match
    text = "\n".join([chat % "kettle", chat % "2 towels", chat % "<Media omitted>", chat % "קומקום, פלטה"])
    assert [(x["text"], x["qty"]) for x in ob_match.parse_lines(text)] == [("kettle", 1), ("towels", 2), ("קומקום", 1), ("פלטה", 1)]


def test_what_only_looks_like_a_message_stays(app_module):
    import ob_match
    for line in ("Pots: milchig", "Clock 10:22", "[blue] towels", "Pan 24-28", "For Shabbos: urn"):
        assert [x["text"] for x in ob_match.parse_lines(line)] == [line]


def test_ticked_and_lettered_lines(app_module):
    import ob_match
    for line in ("☐ kettle", "✓ kettle", "[ ] kettle", "- [x] kettle", "א. kettle", "ב) kettle"):
        assert [x["text"] for x in ob_match.parse_lines(line)] == ["kettle"], line


def test_a_chat_pasted_into_the_add_box(client, app_module):
    signup(client)
    create_registry(client)
    page = client.get("/registry/items").get_data(as_text=True)
    text = "\u200e[31/12/2026, 10:22:11] Rivka: \u200fkettle\r\n\u200e[31/12/2026, 10:22:15] Rivka: \u200f- platta"
    r = client.post("/registry/add", data=dict(csrf_token=get_csrf(page), text=text))
    assert re.findall(r'name="text_\d" value="([^"]*)"', r.get_data(as_text=True)) == ["kettle", "platta"]


def test_homes_sent_as_messages(app_module):
    from test_homes import _slug
    c = app_module.app.test_client()
    url = "/send/several/" + _slug(app_module)
    page = c.get(url).get_data(as_text=True)
    paste = "[31/12, 10:22] Ima: Levi, Herzl 12, Jerusalem, \u202a+972\xa050\u2011123\u20114567\u202c\n[31/12, 10:23] Ima: Cohen, Rashi 5, Bnei Brak"
    page = c.post(url, data=dict(csrf_token=get_csrf(page), form_key=get_form_key(page), do="next", paste=paste)).get_data(as_text=True)
    packed = re.search(r'<textarea name="list" hidden>(.*?)</textarea>', page, re.S).group(1)
    assert packed.strip().splitlines()[0] == "Levi\tHerzl 12\t\tJerusalem\t+972 50-123-4567"
    assert packed.strip().splitlines()[1].startswith("Cohen\tRashi 5\t\tBnei Brak")
