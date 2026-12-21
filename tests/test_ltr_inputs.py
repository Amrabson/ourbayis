"""Email and link boxes are typed left to right on Hebrew pages too.

In a right-to-left box Chromium shows "moshe@" as "@moshe" and "https://" as "//:https" while the guest is still
typing, because the trailing punctuation takes the page's direction. Every public box for an email address, a
phone number or a link carries dir="ltr"."""
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_LTR_BOX = re.compile(r'type="(email|url|tel)"|inputmode="url"|name="[a-z_]*(url|link|image)"')


def _public_inputs():
    for path in sorted(glob.glob(os.path.join(ROOT, "templates", "**", "*.html"), recursive=True)):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        if rel.startswith("templates/admin"):
            continue  # admin pages are English only
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        for m in re.finditer(r"<input\b[^>]*>", text, re.S):
            yield rel, text[:m.start()].count("\n") + 1, m.group(0)


def test_email_phone_and_link_boxes_are_ltr():
    missing = [f"{rel}:{line}" for rel, line, tag in _public_inputs()
               if 'type="hidden"' not in tag and _LTR_BOX.search(tag) and 'dir="ltr"' not in tag]
    assert not missing, "add dir=\"ltr\" to: " + ", ".join(missing)


def test_pay_link_boxes_ask_for_a_link_keyboard():
    with open(os.path.join(ROOT, "templates", "registry_form.html"), encoding="utf-8") as fh:
        text = fh.read()
    for name in ("paypal_url", "stripe_url", "bit_url"):
        tag = re.search(r'<input name="%s"[^>]*>' % name, text).group(0)
        assert 'inputmode="url"' in tag and 'dir="ltr"' in tag, name


def test_hebrew_placeholder_keeps_its_side():
    with open(os.path.join(ROOT, "static", "style.css"), encoding="utf-8") as fh:
        css = fh.read()
    assert 'html[dir="rtl"] input[type="email"][dir="ltr"]:placeholder-shown { direction: rtl; }' in css


def test_hebrew_login_and_signup_render_ltr_email(client):
    for path in ("/login?lang=he", "/signup?lang=he", "/forgot?lang=he", "/contact?lang=he"):
        html = client.get(path).get_data(as_text=True)
        tag = re.search(r'<input name="email"[^>]*>', html).group(0)
        assert 'dir="ltr"' in tag, path
