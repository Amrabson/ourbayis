# -*- coding: utf-8 -*-
"""The privacy page, the terms and the FAQ name every way a couple can get a cash gift (2026-12-22)."""
import pytest

import i18n


@pytest.mark.parametrize("lang,bank", [("en", "bank"), ("he", "בנק")])
def test_legal_pages_name_every_way_to_send_money(client, lang, bank):
    T = {"en": i18n.T_EN, "he": i18n.T_HE}[lang]
    for key in ("privacy_never_b", "terms_what_b", "terms_cash_b", "faq_a1"):
        assert "Zelle" in T[key] and bank in T[key], key
    for path, key in (("/privacy", "privacy_never_b"), ("/terms", "terms_cash_b")):
        assert T[key].replace("'", "&#39;") in client.get(f"{path}?lang={lang}").get_data(as_text=True)
