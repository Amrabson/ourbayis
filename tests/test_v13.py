# -*- coding: utf-8 -*-
"""v13 (2026-12-24): guests ask the couple, thank-you notes on the guest's gift page, what fits a budget, and shared gifts
for couples who only gave a bank account or Zelle."""
import re

import pytest

from conftest import get_csrf
from test_v11 import _db, _one, _post, _run, couple  # noqa: F401


@pytest.fixture
def reg(couple, app_module, monkeypatch):  # noqa: F811
    client, iid, models = couple
    monkeypatch.setattr(app_module.ob_mail, "configured", lambda: True)
    _run("UPDATE registries SET visibility='public'")
    return client, app_module.app.test_client(), _one("SELECT * FROM registries")["slug"], iid


def _ask(guest, slug, item=None, body="Which colour?", **kw):
    page = guest.get(f"/r/{slug}/ask" + (f"?item={item}" if item else "")).get_data(as_text=True)
    data = dict(csrf_token=get_csrf(page), form_key=re.search(r'name="form_key" value="([^"]+)"', page).group(1),
                guest_name="Aunt Rivka", body=body, **kw)
    if item:
        data["item"] = item
    return guest.post(f"/r/{slug}/ask", data=data), data


def _mails(to=None):
    with _db() as d:
        return [r for r in d.execute("SELECT * FROM mail_outbox ORDER BY id") if not to or to in dict(r).values()]


def test_question_goes_to_the_couple_and_the_answer_comes_back(reg):
    client, guest, slug, iid = reg
    assert f"/r/{slug}/ask?item={iid}" in guest.get(f"/r/{slug}").get_data(as_text=True)
    r, _ = _ask(guest, slug, iid, guest_email="rivka@example.test")
    mine = r.headers["Location"]
    assert r.status_code == 302 and "/q/" in mine
    page = guest.get(mine).get_data(as_text=True)
    assert "Which colour?" in page and "No answer yet" in page and "noindex" in page
    assert any("Aunt Rivka asked about a gift" in str(dict(m)) for m in _mails())
    dash = client.get("/dashboard?lang=en").get_data(as_text=True)
    assert "A guest asked you something" in dash and "Which colour?" in dash
    qid = _one("SELECT id FROM questions")[0]
    _post(client, "/registry/questions", page="/registry/questions", id=qid, answer="White, like the walls <b>")
    page = guest.get(mine).get_data(as_text=True)
    assert "White, like the walls &lt;b&gt;" in page and "No answer yet" not in page
    sent = [dict(m) for m in _mails("rivka@example.test")]
    assert len(sent) == 1 and "White" not in str(sent)      # the couple's words never travel in an email
    link = re.search(r"/q/[\w.\-]+", str(sent)).group(0)
    assert "White, like the walls" in guest.get(link).get_data(as_text=True)
    assert "A guest asked you something" not in client.get("/dashboard?lang=en").get_data(as_text=True)
    assert "White, like the walls" not in guest.get(f"/r/{slug}").get_data(as_text=True)   # private unless they say so


def test_shown_answers_have_no_name(reg):
    client, guest, slug, iid = reg
    _ask(guest, slug, iid)
    _ask(guest, slug, body="Do you still need towels?")
    for q in _db().execute("SELECT id FROM questions").fetchall():
        _post(client, "/registry/questions", page="/registry/questions", id=q["id"], answer=f"Answer {q['id']}!", shown="1")
    page = guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    assert "Answer 1!" in page and "Answer 2!" in page and "Do you still need towels?" in page and "Aunt Rivka" not in page


def test_a_question_sent_twice_is_kept_once(reg):
    _, guest, slug, iid = reg
    r, data = _ask(guest, slug, iid)
    again = guest.post(f"/r/{slug}/ask", data=data)
    assert _one("SELECT COUNT(*) FROM questions")[0] == 1
    assert "Which colour?" in guest.get(again.headers["Location"]).get_data(as_text=True)


def test_ask_needs_a_name_a_question_and_a_real_email(reg):
    _, guest, slug, iid = reg
    r, _ = _ask(guest, slug, iid, body="  ")
    assert r.status_code == 200 and _one("SELECT COUNT(*) FROM questions")[0] == 0
    r, _ = _ask(guest, slug, iid, guest_email="not an email", body="Kept text")
    assert "Kept text" in r.get_data(as_text=True) and _one("SELECT COUNT(*) FROM questions")[0] == 0


def test_ask_is_closed_for_drafts_and_closed_registries_and_other_couples_gifts(reg):
    _, guest, slug, iid = reg
    assert 'name="item"' not in guest.get(f"/r/{slug}/ask?item=99999").get_data(as_text=True)
    _run("UPDATE registries SET closed_at=datetime('now')")
    assert guest.get(f"/r/{slug}/ask").status_code == 404
    _run("UPDATE registries SET closed_at=NULL, visibility='draft'")
    assert guest.get(f"/r/{slug}/ask").status_code == 404
    assert guest.get("/q/nothing").status_code == 404


def test_only_the_couple_answers_or_deletes(reg, app_module):
    from conftest import create_registry, signup
    client, guest, slug, iid = reg
    _ask(guest, slug, iid)
    other = app_module.app.test_client()
    signup(other, email="other@example.test")
    create_registry(other)
    assert _post(other, "/registry/questions", id=1, answer="Mine now").status_code == 404
    assert _post(other, "/registry/questions", id=1, remove="1").status_code == 404
    assert "Which colour?" not in other.get("/registry/questions").get_data(as_text=True)
    assert _post(client, "/registry/questions", id=1, remove="1").status_code == 302
    assert _one("SELECT COUNT(*) FROM questions")[0] == 0


def test_questions_are_in_the_download_and_go_with_the_account(reg):
    client, guest, slug, iid = reg
    _ask(guest, slug, iid)
    assert client.get("/account/export.json").get_json()["questions"][0]["body"] == "Which colour?"


def _given(guest, slug, iid, email=""):
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    r = guest.post(f"/r/{slug}/claim/{iid}", data=dict(csrf_token=get_csrf(page), guest_name="Aunt Rivka",
                                                       guest_email=email, give="buy"))
    _run("UPDATE claims SET status='received', confirmed_at=datetime('now')")
    return r.headers["Location"].split("?")[0]


def test_thank_you_note_reaches_the_guests_page(reg):
    client, guest, slug, iid = reg
    mine = _given(guest, slug, iid, "rivka@example.test")
    page = client.get("/dashboard/thanks?lang=en").get_data(as_text=True)
    assert 'form="put-1"' in page and "Put it on their gift page" in page
    before = len(_mails("rivka@example.test"))
    _post(client, "/claim/1/thanked", page="/dashboard/thanks", send="1", back="thanks", note="We love it! <i>")
    html = guest.get(mine + "?lang=en").get_data(as_text=True)
    assert "We love it! &lt;i&gt;" in html and "A thank-you from" in html
    sent = [dict(m) for m in _mails("rivka@example.test")][before:]
    assert len(sent) == 1 and "We love it" not in str(sent)
    _post(client, "/claim/1/thanked", page="/dashboard/thanks", back="thanks")     # undo takes it off again
    assert "We love it" not in guest.get(mine).get_data(as_text=True)
    assert tuple(_one("SELECT thanked, thanks_note FROM claims")) == (0, "")


def test_marking_thanked_alone_keeps_no_note_and_sends_nothing(reg):
    client, guest, slug, iid = reg
    _given(guest, slug, iid, "rivka@example.test")
    before = len(_mails())
    _post(client, "/claim/1/thanked", page="/dashboard/thanks", back="thanks", note="typed but not sent")
    assert tuple(_one("SELECT thanked, thanks_note FROM claims")) == (1, "") and len(_mails()) == before


def test_a_note_cannot_be_put_on_a_gift_that_was_not_given(reg):
    client, guest, slug, iid = reg
    _given(guest, slug, iid, "rivka@example.test")
    _run("UPDATE claims SET status='reserved'")
    _post(client, "/claim/1/thanked", page="/dashboard/thanks", send="1", note="hello")
    assert _one("SELECT thanks_note FROM claims")[0] == ""


@pytest.mark.parametrize("cols", ["bank_holder='Dina Cohen', bank_code='10', bank_branch='684', bank_account='12345678'",
                                  "us_holder='Dina Cohen', us_zelle='dina@example.test'"])
def test_shared_gift_without_a_payment_link(reg, cols):
    client, guest, slug, iid = reg
    _run("UPDATE registries SET paypal_url='', stripe_url='', bit_url=''")
    _run("UPDATE registry_items SET qty_wanted=1, chip_in=1, price_nis=1000 WHERE id=?", iid)
    assert 'value="chip"' not in guest.get(f"/r/{slug}").get_data(as_text=True)
    _run("UPDATE registries SET " + cols)
    page = guest.get(f"/r/{slug}").get_data(as_text=True)
    assert 'value="chip"' in page and 'data-chip-left="1000"' in page
    r = guest.post(f"/r/{slug}/claim/{iid}", data=dict(csrf_token=get_csrf(page), guest_name="Aunt Rivka", give="chip",
                                                       chip_amount="200"))
    assert tuple(_one("SELECT kind, amount_minor FROM claims")) == ("chip", 20000)
    assert "Dina Cohen" in guest.get(r.headers["Location"]).get_data(as_text=True) or "zelle" in guest.get(
        r.headers["Location"]).get_data(as_text=True).lower()
    _post(client, "/registry/items/fund", page="/registry/items", name="Sefarim fund", goal="1500")
    assert _one("SELECT COUNT(*) FROM registry_items WHERE name='Sefarim fund'")[0] == 1


def test_budget_helper_is_offered_on_a_real_registry_only(reg):
    client, guest, slug, iid = reg
    assert "data-fit" not in guest.get(f"/r/{slug}").get_data(as_text=True)      # one gift: nothing to combine
    with _db() as d:
        ids = [r[0] for r in d.execute("SELECT id FROM catalog_items WHERE active=1 AND url != '' LIMIT 6")]
    for i in ids:
        _post(client, "/registry/items/add", catalog_id=i)
    page = guest.get(f"/r/{slug}?lang=en").get_data(as_text=True)
    assert "data-fit hidden" in page and 'id="fit-sum"' in page
    assert "data-fit" not in guest.get("/sample").get_data(as_text=True)


def test_hebrew_pages(reg):
    client, guest, slug, iid = reg
    _ask(guest, slug, iid)
    assert "שאלה לזוג" in guest.get(f"/r/{slug}/ask?lang=he").get_data(as_text=True)
    assert "שאלות מאורחים" in client.get("/registry/questions?lang=he").get_data(as_text=True)
