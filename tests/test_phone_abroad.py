# -*- coding: utf-8 -*-
"""A guest abroad types their phone number as they would at home. WhatsApp needs the country in front of it, and "(917) 555-1234" was opened as it
stood: 91 is India, so the text about the order would have gone to somebody there (2026-12-30)."""
import pytest

from conftest import get_csrf
from test_concierge_packet import _admin, _catalog, _post


@pytest.mark.parametrize("typed,country,full", [
    ("(917) 555-1234", "", "19175551234"), ("(917) 555-1234", "Israel", "19175551234"), ("917.555.1234", "USA", "19175551234"), ("1-917-555-1234", "", "19175551234"), ("+1 (917) 555-1234", "Israel", "19175551234"),
    ("050-123-4567", "", "972501234567"), ("50 123 4567", "", "972501234567"), ("050-123-4567", "United States", "972501234567"), ("02-651-2345", "", "97226512345"),
    ("+972 050 123 4567", "", "972501234567"), ("00972-50-1234567", "", "972501234567"), ("011 972 50 123 4567", "USA", "972501234567"), ("972501234567", "", "972501234567"), ("972 0501234567", "", "972501234567"),
    ("07911 123456", "", "447911123456"), ("+44 (0)7911 123456", "", "447911123456"), ("7911 123456", "England", "447911123456"), ("0208 455 1234", "UK", "442084551234"),
    ("082 123 4567", "South Africa", "27821234567"), ("072 123 4567", "דרום אפריקה", "27721234567"), ("072-123-4567", "Israel", "972721234567"),
    ("0412 345 678", "New South Wales, Australia", "61412345678"), ("0471 23 45 67", "Antwerp, Belgium", "32471234567"), ("514-555-0123", "קנדה", "15145550123")])
def test_the_country_in_front(app_module, typed, country, full):
    assert app_module.wa_number(typed, country) == full


@pytest.mark.parametrize("typed,country", [("082 123 4567", ""), ("072 123 4567", ""), ("06 12 34 56 78", ""), ("0412 345 678", "Fiji"), ("555-1234", ""), ("call me", ""), ("", "USA"), (None, None), ("+", "")])
def test_no_guess_when_it_could_be_several(app_module, typed, country):
    assert app_module.wa_number(typed, country) == ""


def test_the_operator_sees_where_it_goes(client, app_module):
    _catalog()
    _post(client, "test-kettle", guest_phone="(917) 555-1234", guest_country="USA")
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "to +19175551234" in page and "typed (917) 555-1234" in page and "WhatsApp opens +19175551234" in page
    r = admin.post("/admin/concierge/1/whatsapp/quote", data=dict(csrf_token=get_csrf(page)))
    assert r.headers["Location"].startswith("https://wa.me/19175551234?text=")


def test_a_number_of_no_known_country_has_no_button(client, app_module):
    _catalog()
    _post(client, "test-kettle", guest_phone="082 123 4567")
    admin = _admin(app_module)
    page = admin.get("/admin/concierge/1").get_data(as_text=True)
    assert "Send the quote on WhatsApp" not in page and "which country" in page
    r = admin.post("/admin/concierge/1/whatsapp/quote", data=dict(csrf_token=get_csrf(page)))
    assert "wa.me" not in r.headers["Location"]


@pytest.mark.parametrize("lang", ["en", "he"])
def test_the_form_asks_for_the_country_code(client, app_module, lang):
    import i18n
    _catalog()
    page = client.get("/concierge/test-kettle?lang=" + lang).get_data(as_text=True)
    hint = (i18n.T_HE if lang == "he" else i18n.T_EN)["conc_f_phone_hint"]
    assert hint in page and 'aria-describedby="conc-phone-hint"' in page and '<bdi dir="ltr">+1 917 555 0100</bdi>' in page
