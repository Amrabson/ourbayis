# -*- coding: utf-8 -*-
"""An order's page on the admin side starts with what to do now (2026-12-27): send the quote, mark it paid, order it, mark it delivered.
Before, every order opened with the steps for ordering at the store, and the quote was five screens down on a phone."""
import re

import pytest

from test_concierge import _catalog, _db, _post
from test_concierge_packet import _admin


@pytest.fixture
def order(client, app_module):
    """The operator, and a function that sets the order's status and gives its page."""
    _catalog()
    _post(client, "test-kettle", recipient_phone="0501234567", guest_phone="+15551234567")
    admin = _admin(app_module)

    def page(status="new", **cols):
        db = _db()
        for k, v in dict(cols, status=status).items():
            db.execute("UPDATE concierge_requests SET %s=?" % k, (v,))
        db.commit()
        return admin.get("/admin/concierge/1").get_data(as_text=True)
    page.admin = admin
    return page


def _press(order, html, words):
    """Press the button that says `words`, with everything its form holds."""
    form = next(f for f in re.findall(r"<form.*?</form>", html, re.S) if words in f)
    fields = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', form))
    return order.admin.post(re.search(r'action="([^"]+)"', form).group(1), data=fields, follow_redirects=True).get_data(as_text=True)


def test_a_new_order_starts_with_the_quote(order):
    html = order()
    assert html.index("Send the quote</h2>") < html.index('name="delivery_nis"') < html.index('name="pay_link"') < html.index("adm-facts")
    fold = html[html.index('class="adm-done packet-later"'):]
    assert 'id="packet"' in fold and "once it's paid" in fold          # nothing to order yet
    assert html.count('id="packet"') == html.count('id="quote"') == html.count('name="delivery_nis"') == 1
    assert "₪400 + delivery" in html[html.index('id="quote"'):html.index('name="delivery_nis"')]


def test_a_quoted_order_is_marked_paid_in_one_press(order):
    html = order("quoted", pay_by="2027-01-26")
    top = html[:html.index('id="quote"')]
    assert "Waiting for the payment" in top and "To be paid by" in top and "#update-remind" not in top
    late = order("quoted", pay_link="https://paypal.me/x/60USD", updated_at="2026-12-01 10:00:00")
    assert 'href="#update-remind">Send a payment reminder' in late and 'id="update-remind"' in late   # it's in the folded part
    html = _press(order, late, "came in: mark it as paid")
    assert _db().execute("SELECT status FROM concierge_requests").fetchone()[0] == "paid"
    assert html.index('id="packet"') < html.index("adm-facts") and "packet-later" not in html and "came in: mark" not in html


def test_an_order_on_its_way_says_what_is_left(order):
    html = order("ordered", store_order_ref="KSP-1182", eta_date="2027-01-05")
    top = html[:html.index('id="packet"')]
    assert "Store order KSP-1182, expected 05.01.2027." in top and "hasn't been told yet: It&#39;s ordered" in top
    assert 'id="update-ordered"' in html
    db = _db()
    db.execute("INSERT INTO concierge_log (request_id, kind, text) VALUES (1, 'mail:ordered', 'sent')")
    db.commit()
    assert "hasn't been told yet" not in order("ordered")
    _press(order, html, "It arrived: mark as delivered")
    row = _db().execute("SELECT status, street FROM concierge_requests").fetchone()
    assert tuple(row) == ("delivered", "")
    assert "adm-now" not in order.admin.get("/admin/concierge/1").get_data(as_text=True)


def test_a_changed_price_is_settled_before_the_quote(order):
    order()
    db = _db()
    db.execute("UPDATE catalog_items SET price_nis=price_nis+40 WHERE seed_key='test-kettle'")
    db.commit()
    html = order()
    assert "packet-later" not in html
    assert html.index("The price has changed since the request") < html.index('id="quote"') < html.index('name="pay_link"')


@pytest.mark.parametrize("status", ["new", "quoted", "paid", "ordered", "delivered", "cancelled"])
def test_the_page_is_whole_at_every_stage(order, status):
    html = order(status)
    body = html[html.index("<main"):html.index("</main>")]
    for tag in ("section", "form", "details", "div", "p", "table", "ol", "ul"):
        assert len(re.findall(r"<%s[ >]" % tag, body)) == body.count("</%s>" % tag), tag
    assert not re.search(r"<p[^>]*>(?:(?!</p>).)*<form", body, re.S)          # a form inside a paragraph closes it: the buttons then touch
    ids = re.findall(r' id="([^"]+)"', body)
    assert len(ids) == len(set(ids))
    assert "Quote email" in body and "Move it along" in body and "Write to the guest" in body
