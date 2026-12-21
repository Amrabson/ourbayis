"""On a phone the gift card is a row (thumbnail beside the text), so the Reserved / Received stamp sits under the
thumbnail. A later `.gift-card .stamp` rule set both of its ends, which stretched the stamp across the whole card
and over the lot number (2026-12-20; checked in Chromium at 375px in both languages)."""
from conftest import BASE


def test_phone_rule_comes_after_the_desktop_stamp_rule():
    css = (BASE / "static" / "style.css").read_text(encoding="utf-8")
    desktop = css.rindex(".gift-card .stamp { top: 12px; inset-inline-end: 12px; }")
    phone = css.index("@media (max-width: 560px) { .gift-card .stamp {", desktop)
    rule = css[phone:css.index("}", phone + 30)]
    assert "inset-inline-end: auto" in rule and "top: 114px" in rule

