# -*- coding: utf-8 -*-
"""A slip in an email address ("gmial.com", app.js, 2026-12-29). Everything we send goes there: a guest's way back to their gift, the
payment link of an order, a couple's news. The page asks "Did you mean ...?" and one press puts it right."""
import json
import re
import subprocess
from pathlib import Path

import pytest

import i18n
from test_typing_direction import _node

BASE = Path(__file__).resolve().parent.parent
JS = (BASE / "static" / "app.js").read_text(encoding="utf-8")
SLIPS = {
    "moshe@gmial.com": "moshe@gmail.com", "moshe@gamil.com": "moshe@gmail.com", "Moshe.L+1@GMAIL.CON": "Moshe.L+1@gmail.com",
    "moshe@gmail.co": "moshe@gmail.com", "moshe@gmail": "moshe@gmail.com", "moshe@gmailcom": "moshe@gmail.com",
    "moshe@gmaill.com": "moshe@gmail.com", "moshe@gmail.co.il": "moshe@gmail.com", "a@hotmial.com": "a@hotmail.com",
    "a@yaho.com": "a@yahoo.com", "a@outlok.com": "a@outlook.com", "a@iclould.com": "a@icloud.com", "a@wala.co.il": "a@walla.co.il",
}
FINE = ["moshe@gmail.com", "Moshe@Gmail.com", "a@mail.com", "a@ymail.com", "a@email.com", "a@walla.com", "a@walla.co.il", "a@yahoo.co.uk",
        "a@yahoo.co.il", "a@hotmail.co.uk", "a@live.com", "a@ourbayis.co.il", "a@neto.net.il", "a@aol.com", "a@me.com", "a@gmx.com",
        "", "moshe", "@gmial.com"]


@pytest.mark.skipif(not _node(), reason="node not installed")
def test_slips_are_seen_and_real_addresses_left_alone():
    code = JS[JS.index("  var MAIL_HOSTS"):JS.index("  // (end of mailSlip)")]
    r = subprocess.run(["node", "-e", code + "\nconsole.log(JSON.stringify(%s.map(mailSlip)));" % json.dumps(list(SLIPS) + FINE)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == list(SLIPS.values()) + [""] * len(FINE)


def test_the_question_is_on_every_page_in_its_language(client):
    for lang, words in (("en", i18n.T_EN), ("he", i18n.T_HE)):
        page = client.get("/signup?lang=" + lang).get_data(as_text=True)
        box = re.search(r'<template id="mail-slip">(.*?)</template>', page, re.S).group(1)
        assert words["mail_slip"].split("{email}")[0].strip() in box and words["mail_slip_fix"] in box
        assert '<bdi dir="ltr"' in box and 'type="button"' in box and 'role="alert"' in box


def test_not_where_an_account_logs_in(client):
    """There the address is the one they signed up with, whatever it is."""
    assert "data-as-is" in re.search(r'<input name="email"[^>]*>', client.get("/login").get_data(as_text=True)).group(0)
    assert "data-as-is" not in client.get("/signup").get_data(as_text=True)
    assert "[data-as-is]" in JS
