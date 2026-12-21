"""On a phone the registry's cards stand two across with the picture on top, so the Reserved / Received stamp sits in the
picture's corner. It once stretched across the whole card because a rule set both of its ends (2026-12-20)."""
from conftest import BASE


def test_phone_stamp_is_anchored_at_one_end_only():
    css = (BASE / "static" / "style.css").read_text(encoding="utf-8")
    desktop = css.rindex(".gift-card .stamp { top: 12px; inset-inline-end: 12px; }")
    phone = css.index(".reg-body .gift-card > .stamp {", desktop)
    rule = css[phone:css.index("}", phone)]
    assert "inset-inline-end: 10px" in rule and "inset-inline-start: auto" in rule
