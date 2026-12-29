# -*- coding: utf-8 -*-
"""Two people run one registry, each with a phone. A form that writes a whole row (the settings, one gift) must not put back what
the other one changed while the page was open (app.only_changed)."""
import html as H
import re

import pytest

from conftest import add_item, create_registry, signup

ADDRESS = "Rashi 5, apt 2, Bnei Brak"


def fields(page):
    """What a browser sends when nothing was touched: every named box of the page's main form, as it stands."""
    form = re.search(r'<form method="post"[^>]*class="stack-form".*?</form>', page, re.S).group(0)
    out = {}
    for tag in re.findall(r"<input\b[^>]*>", form):
        a = {k: H.unescape(v) for k, v in re.findall(r'([\w-]+)="([^"]*)"', tag)}
        if "name" not in a or " disabled" in tag:
            continue
        if a.get("type") in ("checkbox", "radio"):
            if re.search(r"\schecked\b", tag):
                out[a["name"]] = a.get("value", "on")
        else:
            out[a["name"]] = a.get("value", "")
    for name, text in re.findall(r'<textarea name="(\w+)"[^>]*>(.*?)</textarea>', form, re.S):
        out[name] = H.unescape(text).replace("\r\n", "\n").replace("\n", "\r\n")
    for name, options in re.findall(r'<select name="(\w+)"[^>]*>(.*?)</select>', form, re.S):
        chosen = re.search(r'<option value="([^"]*)"[^>]*\bselected', options) or re.search(r'<option value="([^"]*)"', options)
        out[name] = H.unescape(chosen.group(1))
    return out


@pytest.fixture
def couple(client, app_module):
    signup(client)
    create_registry(client, title="Our first home", couple="Sara & Dov")
    return client


def reg(app_module):
    with app_module.app.app_context():
        return dict(app_module.get_db().execute("SELECT * FROM registries").fetchone())


def flashes(r):
    return " ".join(re.findall(r'class="flash[^"]*"[^>]*>(.*?)</', r.get_data(as_text=True), re.S))


def edit(client, **typed):
    return client.post("/registry/edit", data=dict(fields(client.get("/registry/edit").get_data(as_text=True)), **typed),
                       follow_redirects=True)


def test_saving_an_untouched_page_changes_nothing(couple, app_module):
    edit(couple, message="Thank you\r\n\r\nto all of you", delivery_note=ADDRESS, city="Bnei Brak", event_date="2027-06-01", cover="rimonim",
         no_else="1", colors="white", us_zelle="s@example.com", us_holder="Sara", us_kind="savings", current_password="password1")
    was = reg(app_module)
    assert was["us_kind"] == "savings" and was["cover"] == "rimonim"
    r = edit(couple)
    now = reg(app_module)
    assert {k: v for k, v in was.items() if k != "preferences_json"} == {k: v for k, v in now.items() if k != "preferences_json"}
    assert "kept" not in flashes(r)


def test_what_the_other_one_changed_stays(couple, app_module):
    old = fields(couple.get("/registry/edit").get_data(as_text=True))   # her page, opened first
    edit(couple, delivery_note=ADDRESS, cover="rimonim", visibility="public", event_date="2027-06-01", colors="white", no_else="1")
    r = couple.post("/registry/edit", data=dict(old, message="Thank you"), follow_redirects=True)
    now, prefs = reg(app_module), app_module._prefs(reg(app_module))
    assert now["message"] == "Thank you"
    assert now["delivery_note"] == ADDRESS and now["cover"] == "rimonim" and now["visibility"] == "public"
    assert now["event_date"] == "2027-06-01" and prefs["colors"] == "white" and prefs["no_else"] == "1"
    said = flashes(r)
    assert "Registry saved." in said and "Where to send gifts" in said and "Cover" in said and "Names and date" in said


def test_a_date_moved_meanwhile_stays(couple, app_module):
    """The page has the date twice, the Hebrew one too; neither may bring the old one back, also when the form returns first."""
    edit(couple, event_date="2027-06-01")
    old = fields(couple.get("/registry/edit").get_data(as_text=True))
    assert old["hd_day"] == "25" and old["event_date"] == "2027-06-01"
    edit(couple, event_date="2027-06-08", hd_day="25")
    again = fields(couple.post("/registry/edit", data=dict(old, title="")).get_data(as_text=True))
    assert again["event_date"] == "2027-06-08" and again["hd_day"] == "3"
    for page in (old, dict(again, title="Our home")):
        couple.post("/registry/edit", data=dict(page, message="Thank you"))
        assert reg(app_module)["event_date"] == "2027-06-08"


def test_a_hebrew_date_picked_here_wins(couple, app_module):
    edit(couple, event_date="2027-06-01")
    old = fields(couple.get("/registry/edit").get_data(as_text=True))
    edit(couple, event_date="2027-06-08")
    couple.post("/registry/edit", data=dict(old, hd_day="20"))
    assert reg(app_module)["event_date"] not in ("2027-06-01", "2027-06-08")


def test_a_payment_link_put_in_meanwhile_stays_and_asks_no_password(couple, app_module):
    old = fields(couple.get("/registry/edit").get_data(as_text=True))
    edit(couple, paypal_url="paypal.me/saradov", current_password="password1")
    couple.post("/registry/edit", data=dict(old, message="Thank you"))
    now = reg(app_module)
    assert "saradov" in now["paypal_url"] and now["message"] == "Thank you"


def test_both_changed_the_same_box(couple, app_module):
    old = fields(couple.get("/registry/edit").get_data(as_text=True))
    edit(couple, delivery_note=ADDRESS)
    r = couple.post("/registry/edit", data=dict(old, delivery_note="Herzl 1, Netanya"), follow_redirects=True)
    assert reg(app_module)["delivery_note"] == "Herzl 1, Netanya"
    assert "What you typed now is what" in H.unescape(flashes(r))


def test_after_a_mistake_the_page_still_knows(couple, app_module):
    """The form comes back with something to correct: the second try keeps the other's change too."""
    old = fields(couple.get("/registry/edit").get_data(as_text=True))
    edit(couple, delivery_note=ADDRESS)
    page = couple.post("/registry/edit", data=dict(old, title="", message="Thank you")).get_data(as_text=True)
    again = fields(page)
    assert again["delivery_note"] == ADDRESS and again["message"] == "Thank you"
    couple.post("/registry/edit", data=dict(again, title="Our home"))
    now = reg(app_module)
    assert (now["title"], now["delivery_note"], now["message"]) == ("Our home", ADDRESS, "Thank you")


def test_in_hebrew(couple, app_module):
    old = fields(couple.get("/registry/edit?lang=he").get_data(as_text=True))
    edit(couple, delivery_note=ADDRESS)
    said = flashes(couple.post("/registry/edit", data=dict(old, message="Thank you"), follow_redirects=True))
    assert "לאן לשלוח מתנות" in said and not re.search("[a-z]{3}", said)


def test_one_gift(couple, app_module):
    add_item(couple, name="Kettle", price_nis="300")
    url = "/registry/items/1/edit"
    old = fields(couple.get(url).get_data(as_text=True))
    couple.post(url, data=dict(old, price_nis="250", variant="white", qty_wanted="2", priority="on"))
    r = couple.post(url, data=dict(old, note="From Zara's shop"), follow_redirects=True)
    with app_module.app.app_context():
        item = app_module.get_db().execute("SELECT * FROM registry_items").fetchone()
    assert (item["price_nis"], item["variant"], item["qty_wanted"], item["priority"]) == (250, "white", 2, 1)
    assert item["note"] == "From Zara's shop"
    assert "Price" in flashes(r)


def test_a_page_from_before_this_still_saves(couple, app_module):
    old = fields(couple.get("/registry/edit").get_data(as_text=True))
    old.pop("seen")
    couple.post("/registry/edit", data=dict(old, message="Thank you"))
    assert reg(app_module)["message"] == "Thank you"


def test_every_box_is_known(couple, app_module):
    """A new box that isn't in the lists would go back to being overwritten."""
    add_item(couple, name="Kettle")
    known = {"csrf_token", "seen", "current_password", "hd_day", "hd_month", "hd_year", "hdate_was"}
    for url, names in (("/registry/edit", app_module.SETTINGS_NAMES), ("/registry/items/1/edit", app_module.ITEM_NAMES)):
        page = couple.get(url).get_data(as_text=True)
        form = re.search(r'<form method="post"[^>]*class="stack-form".*?</form>', page, re.S).group(0)
        assert set(re.findall(r'<(?:input|select|textarea)\b[^>]*? name="(\w+)"', form)) - known == set(names), url
