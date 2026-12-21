"""English copy says "registry", never "gift list" or "your list" (Hebrew keeps רשימה)."""
import re

import i18n

_BANNED = re.compile(r"\bgift list|\byour list\b", re.I)


def test_english_strings_say_registry():
    bad = [k for k, v in i18n.T_EN.items() if _BANNED.search(v)]
    assert not bad, bad


def test_quiz_and_thank_you_pages_say_registry(client, app_module):
    html = client.get("/build-my-list").get_data(as_text=True)
    assert "draft registry from the catalog" in html
    assert not _BANNED.search(html)
