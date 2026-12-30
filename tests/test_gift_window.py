# -*- coding: utf-8 -*-
"""The gift's window opens without the script too (2026-12-29). "Gift this" was a button that did nothing until app.js had loaded, and
nothing at all on phones without dialogs (iPhones before iOS 15.4). It's a link to the window now; the script still opens it as before."""
import re
from pathlib import Path

import pytest

from test_basket_order import shop  # noqa: F401  (a fixture)
from test_p2 import _db

STATIC = Path(__file__).resolve().parent.parent / "static"


@pytest.mark.parametrize("lang", ("en", "he"))
def test_every_opener_leads_to_its_window(shop, lang):  # noqa: F811
    guest, slug, ids = shop
    db = _db()
    db.execute("UPDATE registry_items SET chip_in=1 WHERE id=?", (ids["Platta"],))
    db.execute("UPDATE registry_items SET url='' WHERE id=?", (ids["Lamp"],))     # money only
    db.commit()
    html = guest.get(f"/r/{slug}?lang={lang}").get_data(as_text=True)
    openers = re.findall(r'<(\w+) [^>]*data-modal="([^"]+)"[^>]*>', html)
    assert {to for _tag, to in openers} == {"claim-%d" % i for i in ids.values()} | {"cash-modal"}
    for tag, to in openers:
        assert tag == "a" and f'<dialog class="modal" id="{to}"' in html
        assert re.search(r'<a [^>]*href="#%s" role="button" data-modal="%s"' % (to, to), html)
    # and the ✕ in it leads out of it
    assert html.count("data-close ") == html.count('<a class="modal-x" href="#gifts" role="button" data-close ') == len(ids) + 1 and 'id="gifts"' in html


def test_the_styles_and_the_script_agree():
    css, js = ((STATIC / f).read_text(encoding="utf-8") for f in ("style.css", "app.js"))
    assert re.search(r':root:not\(\.has-dialogs\) \.modal:target \{[^}]*display: block; position: fixed;', css)
    assert "dialog:not([open]):not(:target), .has-dialogs dialog:not([open]) { display: none; }" in css
    assert re.search(r'if \(dialogs\) \{\s*document\.documentElement\.classList\.add\("has-dialogs"\)', js)
    assert 'closest("a[role=button]")' in js   # the space bar presses a link that is a button
