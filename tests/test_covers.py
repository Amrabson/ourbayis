"""Registry v6: a couple picks a drawn cover; guests see it on the registry and it is printed on the insert."""
import re
import xml.etree.ElementTree as ET

import pytest

import ob_covers
from conftest import BASE, create_registry, get_csrf, signup
from test_p2 import _db

BANDS = [k for k in ob_covers.COVERS if ob_covers.has_band(k)]


def _save(client, **extra):
    page = client.get("/registry/edit?lang=en").get_data(as_text=True)
    return client.post("/registry/edit", data=dict(csrf_token=get_csrf(page), title="Our Home", couple_names="Sarah & Dovid",
                                                   event_type="wedding", visibility="public", **extra))


def _guest_page(app_module, lang="en"):
    slug = _db().execute("SELECT slug FROM registries").fetchone()[0]
    return app_module.app.test_client().get(f"/r/{slug}?lang={lang}").get_data(as_text=True)


def test_picking_a_cover_shows_on_the_registry_and_the_insert(client, app_module):
    signup(client)
    create_registry(client)
    assert "cover-band" not in _guest_page(app_module)          # a registry from before covers looks as it did
    form = client.get("/registry/edit").get_data(as_text=True)
    assert form.count('name="cover"') == len(ob_covers.COVERS) and re.search(r'value="blush" checked', form)
    _save(client, cover="rimonim")
    assert 'class="reg-hero has-cover cover-rimonim"' in _guest_page(app_module)
    assert 'src="/static/covers/rimonim.svg' in client.get("/dashboard/print").get_data(as_text=True)
    assert re.search(r'value="rimonim" checked', client.get("/registry/edit").get_data(as_text=True))


def test_unknown_or_missing_cover_is_harmless(client, app_module):
    signup(client)
    create_registry(client)
    _save(client, cover="olive")
    _save(client)                                                # a form without the field keeps the choice
    assert _db().execute("SELECT cover FROM registries").fetchone()[0] == "olive"
    _save(client, cover='"><script>')
    assert _db().execute("SELECT cover FROM registries").fetchone()[0] == "blush"
    assert "cover-band" not in _guest_page(app_module)
    assert ob_covers.cover_of({}) == "blush"


@pytest.mark.parametrize("key", BANDS)
def test_every_cover_has_its_drawing_colours_and_names(key):
    import i18n
    root = ET.fromstring((BASE / "static" / "covers" / f"{key}.svg").read_text(encoding="utf-8"))
    assert root.get("viewBox") == "0 0 480 120"
    css = (BASE / "static" / "style.css").read_text(encoding="utf-8")
    rule = re.search(r"\.cover-%s \{([^}]*)\}" % key, css).group(1)
    assert f'covers/{key}.svg' in rule
    # the page's grey text sits on the cover's colour
    bg = re.search(r"--cover-bg: (#[0-9a-f]{6})", rule).group(1)
    soft = re.findall(r"--ink-soft: (#[0-9a-f]{6})", css)[-1]

    def lum(h):
        v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    assert (lum(bg) + .05) / (lum(soft) + .05) >= 4.5
    assert i18n.T_EN["cover_" + key] and i18n.T_HE["cover_" + key]


def test_drawings_match_their_script(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_covers", BASE / "tools" / "make_covers.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for key in BANDS:
        assert getattr(mod, key)() == (BASE / "static" / "covers" / f"{key}.svg").read_text(encoding="utf-8"), key


def test_sample_registry_shows_a_cover(client):
    assert "has-cover cover-rimonim" in client.get("/sample").get_data(as_text=True)
