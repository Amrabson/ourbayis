# -*- coding: utf-8 -*-
"""Remove and Add in the basket (2026-12-30): the page came back at its top with nothing said, and a gift taken out by a slip had to be looked for
on the registry again."""
import re

import pytest

import i18n
from conftest import get_csrf
from test_basket import _claims, _open, shop  # noqa: F401  (a fixture)
from test_together import _run


def _text(r):
    return r.get_data(as_text=True)


def _press(guest, slug, page, ids, **button):
    return _text(guest.post(f"/r/{slug}/basket", data=dict(csrf_token=get_csrf(page), item=ids, guest_name="Rivka", guest_email="rivka@example.com", message="Mazel tov!", **button)))


def _did(page):
    m = re.search(r'<div class="basket-did">.*?</div>', page, re.S)
    return m.group(0) if m else ""


@pytest.mark.parametrize("lang", ["en", "he"])
def test_taken_out_by_a_slip(shop, lang):  # noqa: F811
    guest, slug, ids = shop
    words = i18n.T_HE if lang == "he" else i18n.T_EN
    page = _open(guest, slug, [ids["Kettle"], ids["Towels"]], lang)
    assert _did(page) == ""                                        # nothing was pressed yet
    page = _press(guest, slug, page, [ids["Kettle"], ids["Towels"]], remove=ids["Kettle"])
    did = _did(page)
    assert words["basket_out"] in did and "<bdi>Kettle</bdi>" in did and "autofocus" in did and words["undo"] in did
    assert f'data-basket-ids="{ids["Towels"]}"' in page
    page = _press(guest, slug, page, [ids["Towels"]], add=ids["Kettle"])       # what its button sends
    assert f'data-basket-ids="{ids["Towels"]},{ids["Kettle"]}"' in page and 'value="Rivka"' in page and "Mazel tov!" in page
    assert words["basket_in"] in _did(page) and "<button" not in _did(page)
    assert not _claims()


def test_as_many_as_before(shop):  # noqa: F811
    guest, slug, ids = shop
    many = "qty_%d" % ids["Towels"]
    page = _press(guest, slug, _open(guest, slug, [ids["Kettle"], ids["Towels"]]), [ids["Kettle"], ids["Towels"]], remove=ids["Towels"], **{many: "3"})
    assert '<input type="hidden" name="%s" value="3">' % many in _did(page)
    page = _press(guest, slug, page, [ids["Kettle"]], add=ids["Towels"], **{many: "3"})
    assert '<option value="3" selected>3</option>' in page


def test_enter_in_a_box_still_sends_the_basket(shop):  # noqa: F811
    """Enter presses a form's first button. That must not be Undo."""
    guest, slug, ids = shop
    page = _press(guest, slug, _open(guest, slug, [ids["Kettle"], ids["Towels"]]), [ids["Kettle"], ids["Towels"]], remove=ids["Kettle"])
    form = page[page.index('class="basket-form"'):]
    assert "name=" not in re.search(r'<button type="submit"[^>]*>', form).group(0) and _did(form)


def test_the_last_one_taken_out(shop):  # noqa: F811
    """The basket is empty then, and what was typed goes along with Undo."""
    guest, slug, ids = shop
    page = _press(guest, slug, _open(guest, slug, [ids["Kettle"]]), [ids["Kettle"]], remove=ids["Kettle"])
    assert i18n.T_EN["basket_empty"] in page and "basket-form" not in page
    form = re.search(r'<form method="post" action="/r/[^"]*/basket">.*?</form>', page, re.S).group(0)
    sent = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)">', form))
    sent["add"] = re.search(r'name="add" value="(\d+)"', form).group(1)
    page = _text(guest.post(f"/r/{slug}/basket", data=sent))
    assert f'data-basket-ids="{ids["Kettle"]}"' in page and 'value="Rivka"' in page and "Mazel tov!" in page


def test_taken_by_somebody_else_meanwhile(shop):  # noqa: F811
    guest, slug, ids = shop
    page = _press(guest, slug, _open(guest, slug, [ids["Kettle"], ids["Towels"]]), [ids["Kettle"], ids["Towels"]], remove=ids["Kettle"])
    _run("INSERT INTO claims (registry_id, item_id, guest_name, qty, kind, status) SELECT registry_id, id, 'Dov', 1, 'item', 'received' FROM registry_items WHERE id=?", ids["Kettle"])
    page = _press(guest, slug, page, [ids["Towels"]], add=ids["Kettle"])
    assert i18n.T_EN["basket_gone_t"] in page and _did(page) == ""


def test_a_gift_the_couple_removed_is_not_named(shop):  # noqa: F811
    guest, slug, ids = shop
    page = _open(guest, slug, [ids["Kettle"], ids["Towels"]])
    _run("UPDATE registry_items SET archived=1 WHERE id=?", ids["Kettle"])
    page = _press(guest, slug, page, [ids["Kettle"], ids["Towels"]], remove=ids["Kettle"])
    assert "Kettle" not in page and _did(page) == ""


@pytest.mark.parametrize("what", ["999999", "abc", "<b>", ""])
def test_a_number_that_was_not_in_the_basket_says_nothing(shop, what):  # noqa: F811
    guest, slug, ids = shop
    page = _press(guest, slug, _open(guest, slug, [ids["Kettle"]]), [ids["Kettle"]], remove=what, back="1")
    assert _did(page) == "" and f'data-basket-ids="{ids["Kettle"]}"' in page
