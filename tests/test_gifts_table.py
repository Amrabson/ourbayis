# -*- coding: utf-8 -*-
"""The couple's gifts as a table for Excel (2026-12-23): whole amounts, their language, the messages, who was thanked and
the gifts from outside the registry."""
import csv
import io

import pytest

import i18n
from conftest import get_csrf
from test_find_gift import _db, _give, shop  # noqa: F401 (shop is a fixture)
from test_hold_ran_out import _claims, _lapse

KEYS = [k for k in i18n.T_EN if k.startswith("csv_")]


def _rows(client, lang="en"):
    r = client.get(f"/dashboard/claims.csv?lang={lang}")
    raw = r.get_data()
    assert raw.startswith(b"\xef\xbb\xbf") and r.headers["Cache-Control"] == "no-store"
    head, *rows = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    return head, [dict(zip(head, row)) for row in rows]


def _cash(app_module, slug, name, amount, currency="ILS"):
    guest = app_module.app.test_client()
    tok = get_csrf(guest.get(f"/r/{slug}").get_data(as_text=True))
    guest.post(f"/r/{slug}/cash", data=dict(csrf_token=tok, guest_name=name, amount=amount, currency=currency, form_key=name))


@pytest.mark.parametrize("lang", ["en", "he"])
def test_table_in_their_language(client, app_module, shop, lang):
    slug, ids = shop
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    _give(app_module, slug, ids["Bowl"], message="Mazel tov, חנה")
    _db().execute("UPDATE registry_items SET name_he='קערה' WHERE name='Bowl'")
    head, rows = _rows(client, lang)
    assert head == [T["csv_h_" + h] for h in ("date", "name", "email", "gift", "qty", "kind", "amount", "currency",
                                              "status", "thanked", "message", "note")]
    row, = rows
    assert row[T["csv_h_gift"]] == ("קערה" if lang == "he" else "Bowl")
    assert row[T["csv_h_status"]] == T["csv_status_reserved"] and row[T["csv_h_thanked"]] == T["csv_no"]
    assert row[T["csv_h_message"]] == "Mazel tov, חנה" and row[T["csv_h_amount"]] == row[T["csv_h_currency"]] == ""
    _lapse()   # the dashboard says it ran out before the daily job does
    assert _rows(client, lang)[1][0][T["csv_h_status"]] == T["csv_status_expired"]


def test_amounts_are_in_shekels_and_dollars_not_agorot(client, app_module, shop):
    slug, _ids = shop
    _cash(app_module, slug, "Dovid", "300")
    _cash(app_module, slug, "Leah", "36.50", "USD")
    _cash(app_module, slug, "Moshe", "")
    rows = {r["Name"]: r for r in _rows(client)[1]}
    assert (rows["Dovid"]["Amount"], rows["Dovid"]["Currency"]) == ("300", "ILS")
    assert (rows["Leah"]["Amount"], rows["Leah"]["Currency"]) == ("36.50", "USD")
    assert (rows["Moshe"]["Amount"], rows["Moshe"]["Currency"]) == ("", "")
    assert rows["Dovid"]["Gift"] == i18n.T_EN["gift_cash"]


def test_outside_gifts_and_thanked(client, app_module, shop):
    slug, ids = shop
    page = client.get("/dashboard/thanks").get_data(as_text=True)
    assert "/dashboard/claims.csv" not in page   # nothing to download yet
    client.post("/dashboard/thanks/outside", data=dict(csrf_token=get_csrf(page), giver_name="Cohen", gift="=1+1"))
    _db().execute("UPDATE outside_gifts SET thanked=1")
    row, = _rows(client)[1]
    assert (row["Name"], row["Gift"], row["Thanked"]) == ("Cohen", "'=1+1", "Yes")   # a formula stays text
    assert "/dashboard/claims.csv" in client.get("/dashboard/thanks").get_data(as_text=True)


def test_only_their_own_gifts(client, app_module, shop):
    slug, ids = shop
    _give(app_module, slug, ids["Bowl"])
    assert _claims()["Rivka"]
    r = app_module.app.test_client().get("/dashboard/claims.csv")
    assert r.status_code == 302 and "/login" in r.location


def test_every_string_in_both_languages():
    assert len(KEYS) == 22
    for key in KEYS:
        assert i18n.T_EN[key] and i18n.T_HE[key] and i18n.T_EN[key] != i18n.T_HE[key], key
