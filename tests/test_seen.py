# -*- coding: utf-8 -*-
""""Seen 12 times" on the couple's overview is people who opened the registry (2026-12-30). WhatsApp fetches a page for its picture as soon as the
couple pastes the link, and Google comes by itself: those were counted, "Share your registry" was ticked off, and the email to a couple whose
registry nobody has opened was never sent."""
import pytest

from conftest import add_item
from test_find_gift import _db, shop  # noqa: F401  (a fixture)
from test_may_come_twice import _speak, _table
from test_money_and_links import _mails, _run, nudge  # noqa: F401  (a fixture)

PHONE = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile Safari/604.1"}


def text(r):
    return r.get_data(as_text=True)


def seen():
    return _db().execute("SELECT views FROM registries").fetchone()["views"]


@pytest.mark.parametrize("ua", ["WhatsApp/2.23.20.0 A", "facebookexternalhit/1.1", "TelegramBot (like TwitterBot)", "Mozilla/5.0 (compatible; Discordbot/2.0; +https://discordapp.com)", "SkypeUriPreview/0.5",
                                "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)", ""])
def test_a_program_that_fetches_the_page_is_nobody(client, app_module, shop, ua):  # noqa: F811
    slug, _ids = shop
    before = seen()
    assert app_module.app.test_client().get(f"/r/{slug}", headers={"User-Agent": ua}).status_code == 200   # it gets the page all the same
    assert seen() == before


@pytest.mark.parametrize("ua", ["Mozilla/5.0 (Linux; Android 10; CUBOT X30) AppleWebKit/537.36 Chrome/80.0.3987.99 Mobile Safari/537.36",
                                "Mozilla/5.0 (Linux; Android 14; K) AppleWebKit/537.36 Chrome/128.0.0.0 Mobile Safari/537.36 Telegram-Android/11.3.3"])
def test_a_phone_that_sounds_like_a_program_is_a_guest(app_module, shop, ua):  # noqa: F811
    slug, _ids = shop
    before = seen()
    app_module.app.test_client().get(f"/r/{slug}", headers={"User-Agent": ua})
    assert seen() == before + 1


@pytest.mark.parametrize("lang", ["en", "he"])
def test_a_guest_is_counted_once_a_visit(client, app_module, shop, lang):  # noqa: F811
    """Not again for coming back from the basket or a gift's page, or for another order of the gifts."""
    slug, _ids = shop
    _run("UPDATE registries SET views=0")
    guest = app_module.app.test_client()
    guest.get(f"/r/{slug}", headers=PHONE)
    assert seen() == 1
    for page in (f"/r/{slug}", f"/r/{slug}/basket?items=1", "/g/abc", "/b/abc", "/concierge/thanks", "/q/abc"):
        guest.get(f"/r/{slug}", headers=dict(PHONE, Referer="http://localhost" + page))
    assert seen() == 1
    _speak(client, lang)
    assert _table(lang)["tile_share_views_one"] in text(client.get("/dashboard"))
    for came in ({}, {"Referer": "https://www.google.com/"}, {"Referer": "http://localhost/find?q=Cohen"}):   # tomorrow, or from the search
        guest.get(f"/r/{slug}", headers=dict(PHONE, **came))
    assert seen() == 4


def test_the_couple_and_the_operator_are_not_guests(client, app_module, shop):  # noqa: F811
    from test_basket_order import _admin
    slug, _ids = shop
    before = seen()
    client.get(f"/r/{slug}", headers=PHONE)
    _admin(app_module).get(f"/r/{slug}", headers=PHONE)
    assert seen() == before


def test_a_registry_only_programs_opened_gets_the_email(client, app_module, nudge, shop):  # noqa: F811
    slug, ids = shop
    for n in range(5 - len(ids)):
        add_item(client, name="Lamp %d" % n)
    _run("UPDATE registries SET views=0, created_at=datetime('now', '-5 days')")
    _run("UPDATE registry_items SET created_at=datetime('now', '-4 days')")
    app_module.app.test_client().get(f"/r/{slug}", headers={"User-Agent": "WhatsApp/2.23.20.0 A"})
    assert nudge() == 1 and "/registry/share" in _mails()[-1]["body"]


def test_it_is_not_ticked_off_as_sent(app_module, shop):  # noqa: F811
    slug, _ids = shop
    _run("UPDATE registries SET views=0")

    def sent():
        with app_module.app.test_request_context():
            db = app_module.get_db()
            return dict(app_module._dashboard_checklist(db, db.execute("SELECT * FROM registries").fetchone(), 5, 5, []))["shared"]
    app_module.app.test_client().get(f"/r/{slug}", headers={"User-Agent": "WhatsApp/2.23.20.0 A"})
    assert not sent()
    app_module.app.test_client().get(f"/r/{slug}", headers=PHONE)
    assert sent()
