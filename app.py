# -*- coding: utf-8 -*-
"""OurBayis — gift registries for building a home in Israel.

Single-file Flask app (same architecture as BashertBench):
server-rendered Jinja2, SQLite next to the app, no build step.
Run:  python app.py   →  http://127.0.0.1:5001

Phase 1 (v3 P0): see SPEC_V3.md. Database, security, mail and money live in
the small ob_*.py helper modules; this file stays the routes file.
"""
import csv
import gzip
import hashlib
import io
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import time
import unicodedata
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache, wraps
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit
from pathlib import Path

from flask import (Flask, abort, flash, g, has_request_context, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.datastructures import ImmutableMultiDict
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.routing import IntegerConverter
from werkzeug.security import check_password_hash, generate_password_hash
from itsdangerous import BadSignature, URLSafeSerializer
from markupsafe import Markup, escape

import guides as ob_guides
import ob_collections
import i18n as i18n_mod
import ob_affiliate
import ob_checklist
import ob_covers
import ob_db
import ob_delivery
import ob_packet
import ob_hebcal
import ob_ics
import ob_homes
import ob_linkcheck
import ob_linkinfo
import ob_mail
import ob_mailhtml
import ob_match
import ob_pricecheck
import ob_quiz
import ob_money
import ob_search
import ob_security
import ob_sets
import ob_types
from i18n import CATEGORIES, EVENT_TYPES, T_EN, cat_label, format_date, t as _t, t_count

BASE = Path(__file__).resolve().parent
ob_security.load_env_file(ob_security.env_file_path(BASE))  # instance/ob.env, before any env read
DB_PATH =Path(os.environ.get("OB_DB_PATH") or (BASE / "ourbayis.db"))

BRAND = "OurBayis"
BRAND_HE = "OurBayis"
ILS_PER_USD = float(os.environ.get("OB_ILS_PER_USD", "3.1"))
CONTACT_WHATSAPP = os.environ.get("OB_WHATSAPP", "")  # e.g. 972501234567
BASE_URL = os.environ.get("OB_BASE_URL", "").rstrip("/")
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("OB_ALLOWED_HOSTS", "").split(",") if h.strip()]

# Optional SMTP — leave unset and the site works fine, mail just stays queued.
NOTIFY_EMAIL = os.environ.get("OB_NOTIFY_EMAIL", "")  # owner: contact msgs


def _env_int(name, default):
    try:
        return max(0, int(float(os.environ.get(name, "").strip() or default)))
    except ValueError:
        return default


# "We'll order it for you" (concierge requests, 2026-12-07): OB_CONCIERGE=0 hides it and 404s its routes
CONCIERGE_ON = os.environ.get("OB_CONCIERGE", "1").strip() != "0"
# Search-engine ownership checks (Google Search Console "HTML tag", Bing Webmaster Tools): the token from the
# meta tag they give you goes in instance/ob.env. Only plain token characters are accepted, so a pasted whole
# tag or a stray quote is ignored rather than injected into every page's <head>.
SITE_VERIFY = tuple(
    (meta, tok) for meta, tok in (
        ("google-site-verification", os.environ.get("OB_GOOGLE_SITE_VERIFICATION", "").strip()),
        ("msvalidate.01", os.environ.get("OB_BING_SITE_VERIFICATION", "").strip()))
    if re.fullmatch(r"[A-Za-z0-9_-]{8,100}", tok))
CONCIERGE_FEE_PCT = _env_int("OB_CONCIERGE_FEE_PCT", 8)
CONCIERGE_FEE_MIN = _env_int("OB_CONCIERGE_FEE_MIN", 35)  # shekels
CONCIERGE_FEE_HOME = _env_int("OB_CONCIERGE_FEE_HOME", 20)  # shekels, the least for each further home when one gift goes to several
CONCIERGE_TO = os.environ.get("OB_CONCIERGE_TO", "").strip()  # default: OB_NOTIFY_EMAIL
# The operator's PayPal.me name (or link): quotes get a ready payment link for the total in the guest's currency.
_ppm = re.sub(r"^(?:https?://)?(?:www\.)?paypal\.me/", "", os.environ.get("OB_CONCIERGE_PAYPALME", "").strip(),
              flags=re.I).strip("@/ ")
CONCIERGE_PAYPALME = _ppm if re.fullmatch(r"[A-Za-z0-9]{1,30}", _ppm) else ""

# Orders up to this many shekels get their payment link the moment they're sent, when we're sure of the total (_pay_now_ok).
# 0: every quote waits for the operator.
CONCIERGE_PAY_NOW = _env_int("OB_CONCIERGE_PAY_NOW", 0)

mimetypes.add_type("application/manifest+json", ".webmanifest")  # Flask's static route guesses from this
app = Flask(__name__)
if ob_security.env_bool("OB_TRUST_PROXY"):
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)


class _RowIdConverter(IntegerConverter):
    """<int:...> in a URL is always a row id: one too big for SQLite ("/go/c/99999999999999999999") is a 404, not
    an OverflowError and a server error."""

    def __init__(self, map, *args, **kwargs):
        kwargs.setdefault("max", 2 ** 63 - 1)
        super().__init__(map, *args, **kwargs)


app.url_map.converters["int"] = _RowIdConverter

# ---------------------------------------------------------------- secret key
_secret = os.environ.get("OB_SECRET_KEY")
if _secret and ob_security.weak_secret(_secret) and (
        ob_security.env_bool("OB_SECURE_COOKIES") or os.environ.get("OB_ENV") == "production"):
    raise RuntimeError(
        "OB_SECRET_KEY is a placeholder or shorter than 32 characters. Run "
        "`python manage.py setup-server` to write a random one into instance/ob.env, then Reload.")
if not _secret:
    if ob_security.env_bool("OB_SECURE_COOKIES") or os.environ.get("OB_ENV") == "production":
        raise RuntimeError(
            "OB_SECRET_KEY is required (OB_SECURE_COOKIES/OB_ENV=production is set). "
            "Run `python manage.py setup-server` (writes instance/ob.env), then Reload.")
    _instance = BASE / "instance"
    _instance.mkdir(exist_ok=True)
    _secret_file = _instance / "dev_secret.txt"
    if _secret_file.exists():
        _secret = _secret_file.read_text(encoding="utf-8").strip()
    if not _secret:
        _secret = secrets.token_hex(32)
        _secret_file.write_text(_secret, encoding="utf-8")

STAY_DAYS = 60  # how long "Stay logged in" lasts after the last visit
app.config.update(
    SECRET_KEY=_secret,
    PERMANENT_SESSION_LIFETIME=timedelta(days=STAY_DAYS),
    SESSION_REFRESH_EACH_REQUEST=False,   # keep_logged_in() does it once a day, and never on a static file
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=ob_security.env_bool("OB_SECURE_COOKIES"),
    MAX_CONTENT_LENGTH=2 * 1024 * 1024,
)

CONTENT_SECURITY_POLICY = (
    "default-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "font-src 'self'; "
    "script-src 'self'; "
    "img-src 'self' https: data:; "
    "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'"
)

PRIVATE_PATHS = ("/g/", "/b/", "/q/", "/o/", "/together/", "/remember/")  # a guest's own pages, reached only by their private link

NO_STORE_ENDPOINTS = {
    "find_ask", "basket_page", "home_keilim", "registry_questions", "quick_add", "gift_told", "paper_list", "account_email_confirm", "guest_order", "basket_hand_over",
    "dashboard", "registry_new", "registry_edit", "items_manage",
    "guest_manage", "admin_home", "admin_login", "reset_password", "forgot",
    "dashboard_thanks", "dashboard_keepsake", "registry_people", "join_registry", "registry_check", "digest_off", "add_from_link",
    "account", "registry_share", "dashboard_print", "concierge_thanks", "concierge_track", "remember",
}

# SPEC_V3 "Privacy / SEO": private/account/admin pages are never indexed.
# `registry` overrides this per-request based on `visibility` (see the route).
NOINDEX_ENDPOINTS = {
    "set_order", "gift_else", "find_ask", "ask_couple", "question_page", "home_keilim", "registry_questions", "quick_add", "gift_told", "paper_list", "guest_order", "basket_hand_over",
    "dashboard", "dashboard_qr", "dashboard_print", "dashboard_shared",
    "dashboard_claims_csv", "dashboard_thanks", "dashboard_keepsake", "registry_new", "registry_edit", "items_manage",
    "items_add", "items_starter", "collection_pick", "item_edit", "guest_manage", "account",
    "account_export", "account_delete", "admin_home", "admin_login",
    "concierge_form", "concierge_thanks", "concierge_track", "concierge_find", "guest_find", "gift_card_page", "basket_card_page", "thanks_card_page", "share_picture", "reset_password", "forgot", "signup", "login", "registry_people", "join_registry", "registry_check", "digest_off", "add_from_link",
}


# ---------------------------------------------------------------- compression
# Registered before every other after_request hook, so Flask runs it last (hooks run in reverse).
GZIP_MIMETYPES = {"text/html", "text/css", "text/plain", "text/csv", "text/javascript",
                  "application/javascript", "application/json", "application/xml", "image/svg+xml"}
# BREACH: compressing a page that holds a secret (the CSRF token) next to text an attacker can
# choose lets them guess the secret from response sizes. Only pages whose query string carries
# nothing but these (never echoed) keys are compressed; search/filter pages (?q=, ?cat=) are not.
GZIP_SAFE_ARGS = {"lang", "preview"}


_STATIC_GZ = {}  # (path, mtime) -> gzipped bytes, so each static file is compressed once per version


def _gzip_static(resp):
    """CSS/JS/SVG from Flask's own static route: compressed from the file (the response is a
    passthrough file stream, which gzip_response leaves alone). With a PythonAnywhere static
    mapping these requests never reach Flask; see DEPLOY_AI.md for checking that path."""
    path = os.path.join(app.static_folder, request.view_args.get("filename", ""))
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        return resp
    if key not in _STATIC_GZ:
        with open(path, "rb") as fh:
            data = fh.read()
        if path.endswith(".css"):   # a fifth of the stylesheet is notes to ourselves
            data = re.sub(rb"\s*\r?\n\s*", b"\n", re.sub(rb"/\*.*?\*/", b"", data, flags=re.S))
        _STATIC_GZ[key] = gzip.compress(data, compresslevel=9)
    resp.direct_passthrough = False
    resp.set_data(_STATIC_GZ[key])
    resp.headers["Content-Encoding"] = "gzip"
    resp.vary.add("Accept-Encoding")
    return resp


@app.after_request
def gzip_response(resp):
    """gzip text responses for browsers that accept it: the registry page carries one claim dialog
    per gift (~100 KB for 23 gifts -> ~10 KB). PythonAnywhere serves Flask output uncompressed."""
    if (request.endpoint == "static" and request.method == "GET" and resp.status_code == 200
            and resp.mimetype in ("text/css", "text/javascript", "application/javascript", "image/svg+xml")
            and "Content-Encoding" not in resp.headers and not request.range
            and "gzip" in (request.headers.get("Accept-Encoding") or "").lower()):
        return _gzip_static(resp)
    if (request.method != "GET" or not 200 <= resp.status_code < 300 or resp.direct_passthrough
            or resp.is_streamed or "Content-Encoding" in resp.headers
            or resp.mimetype not in GZIP_MIMETYPES
            or not set(request.args) <= GZIP_SAFE_ARGS
            or "gzip" not in (request.headers.get("Accept-Encoding") or "").lower()):
        return resp
    data = resp.get_data()
    if len(data) < 1024:
        return resp
    resp.set_data(gzip.compress(data, compresslevel=6))
    resp.headers["Content-Encoding"] = "gzip"
    resp.vary.add("Accept-Encoding")
    return resp


# ---------------------------------------------------------------- security
PUBLIC_VIEW_ENDPOINTS = {"index", "catalog_page", "registry", "sample", "how", "about",
                         "find", "search_page", "advertise", "privacy", "terms", "accessibility", "contact", "guides", "guide", "gift_ideas",
                         "catalog_item", "gift_category", "gift_type", "checklist_page", "list_quiz", "compare_index", "compare_group",
                         "send_page", "send_item", "sets_index", "gift_set", "collection_page", "card_page"}


@app.after_request
def count_page_views(resp):
    """Privacy-safe per-page counters (no IP, no UA, no path params): one
    funnel row per endpoint per day, for public HTML GETs only. Feeds the
    admin funnel table and the audience figures the owner can quote to
    advertisers. Owners viewing their own registry are not counted."""
    try:
        if (request.method == "GET" and resp.status_code == 200
                and request.endpoint in PUBLIC_VIEW_ENDPOINTS
                and resp.mimetype == "text/html" and not session.get("admin")):
            owner_uid = None
            if request.endpoint == "registry" and getattr(g, "registry_owner_uid", None):
                owner_uid = g.registry_owner_uid
            track("view:" + request.endpoint, owner_uid=owner_uid)
    except Exception:  # noqa: BLE001 — counting must never break a page
        pass
    return resp


@app.after_request
def send_waiting_mail(resp):
    """Emails go out once the page has: the reader has it, and this worker sends them before it takes the next one. The host runs no
    threads in a web app. What couldn't be sent earlier and is due another try goes too."""
    if request.endpoint != "static" and ob_mail.configured():
        resting = il_rest_now()
        if ob_mail.due(get_db(), resting):
            resp.call_on_close(lambda: ob_mail.send_waiting(DB_PATH, resting=resting))
    return resp


@app.before_request
def refresh_rates():
    ob_money.ensure_fresh()  # picks up instance/rates.json written by `manage.py fetch-rates`


@app.before_request
def remember_owner_lang():
    """Emails to a couple go out in the language they use the site in — not the language of
    the guest whose action triggered them."""
    lang = request.args.get("lang")
    if lang in ("en", "he") and session.get("uid"):
        get_db().execute("UPDATE users SET lang=? WHERE id=? AND lang IS NOT ?", (lang, session["uid"], lang))


def _stay_if_asked():
    """The "Stay logged in" box of the login and sign-up forms: the cookie outlives the browser. For a couple only, never for the admin side."""
    if request.form.get("stay") == "1":
        session.permanent = True
        session["stay"] = _today().isoformat()


@app.before_request
def keep_logged_in():
    """The first page of each day starts the STAY_DAYS again."""
    if request.endpoint != "static" and session.permanent and session.get("stay") != _today().isoformat():
        session["stay"] = _today().isoformat()


SOURCE_RE = re.compile(r"[a-z0-9-]{1,40}")


@app.before_request
def note_source():
    """?from=<code>: a link the owner gave someone who sends couples (/admin/sources). The first one of a visit counts, and
    goes with a registry or an order made in it."""
    code = (request.args.get("from") or "").lower()
    if (not code or request.method != "GET" or session.get("src") or session.get("admin") or not SOURCE_RE.fullmatch(code)
            or is_bot()):
        return
    db = get_db()
    row = db.execute("SELECT id FROM sources WHERE code=? AND closed=0", (code,)).fetchone()
    if row:
        session["src"] = row["id"]
        db.execute("UPDATE sources SET visits=visits+1 WHERE id=?", (row["id"],))


def current_slug(db, slug):
    """The address a registry has now, for the one in a link: itself, typed in capitals, or one it had before the couple
    chose another. An address nobody has comes back as it was."""
    if db.execute("SELECT 1 FROM registries WHERE slug=?", (slug,)).fetchone():
        return slug
    low = slug.lower()
    row = (db.execute("SELECT slug FROM registries WHERE slug=?", (low,)).fetchone()
           or db.execute("SELECT r.slug FROM registry_links l JOIN registries r ON r.id = l.registry_id"
                         " WHERE l.slug=?", (low,)).fetchone())
    return row["slug"] if row else slug


@app.before_request
def follow_old_link():
    """Invitations, messages and open pages carry the registry's earlier address: a page moves to the present one, and a
    form sent from an old page still lands."""
    if not (request.url_rule and request.url_rule.rule.startswith("/r/<slug>")):
        return None
    now = current_slug(get_db(), request.view_args["slug"])
    if now == request.view_args["slug"]:
        return None
    if request.method in ("GET", "HEAD"):
        query = request.query_string.decode("ascii", "ignore")
        return redirect(url_for(request.endpoint, slug=now) + ("?" + query if query else ""))
    request.view_args["slug"] = now
    return None


@app.before_request
def check_host():
    if ALLOWED_HOSTS and request.host.split(":")[0] not in ALLOWED_HOSTS:
        abort(400)


@app.after_request
def set_security_headers(resp):
    resp.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
    if app.config["SESSION_COOKIE_SECURE"]:  # live site (https only): browsers stay on https for a year
        resp.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.endpoint in NO_STORE_ENDPOINTS or (request.path.startswith(PRIVATE_PATHS)):
        resp.headers["Cache-Control"] = "no-store"
    elif (request.endpoint == "static" and resp.status_code == 200
          and (request.args.get("v") or request.path.endswith(".woff2"))):
        # versioned URL (see static_cache_bust) — a new file gets a new URL, so cache for good. The fonts are asked for by
        # their plain address (from style.css too): a new one needs a new name.
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    if resp.mimetype == "text/html":
        resp.vary.add("Accept-Language")     # current_lang() falls back to it on a first visit
    return resp


@app.url_defaults
def static_cache_bust(endpoint, values):
    """Append ?v=<mtime> to every url_for('static', ...) so browsers can keep
    CSS/JS/images cached (one fewer round-trip per page for guests abroad)
    and still pick up a deploy immediately."""
    if endpoint == "static" and "v" not in values and values.get("filename"):
        try:
            mtime = os.stat(os.path.join(app.static_folder, values["filename"])).st_mtime_ns
        except (OSError, ValueError):
            return
        values["v"] = format(mtime // 1_000_000, "x")


def _ensure_csrf():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def page_token(reg):
    """The `csrf_token` of a page: for a couple also which registry it was opened for, since another one may be active by the time
    they press something on it (user_registry reads it back)."""
    return _ensure_csrf() + (".%d" % reg["id"] if reg else "")


def _stale_page(login=None):
    """Almost always a page left open past a sign-out or a server restart: say that, not "something went wrong". `login` is the
    endpoint to log in at, for what belongs to an account."""
    abort(app.make_response((render_template(
        "error.html", code=400, csrf_failed=True,
        login=login and not session.get("uid") and url_for(login, next=ob_security.same_origin_referrer())), 400)))


# Boxes for an address, a link, a number or a place: what's in them is meant as it looks. Not names and messages, where such a mark can be
# what keeps a Hebrew sentence in order, and not passwords.
PLAIN_BOXES = frozenset((
    "email", "guest_email", "phone", "guest_phone", "recipient_phone", "guest_country", "street", "apt", "city", "deliver_from", "paste", "list",
    "url", "link", "link_url", "image", "test_url", "host", "other_host", "q", "store_order_ref",
    "paypal_url", "bit_url", "stripe_url", "pay", "pay_link", "bank_branch", "bank_account", "bank_iban", "us_routing", "us_account", "us_zelle",
    "price_nis", "link_price", "price", "goal", "amount", "chip_amount", "mine", "delivery_nis", "store_paid_nis", "paid_amount"))


@app.before_request
def as_it_looks():
    """An email address pasted from WhatsApp has marks around it that nobody sees (ob_security.plain). A couple who signed up with one
    couldn't log in by typing it, and a guest's emails went nowhere."""
    for part in ("args", "form") if request.method == "POST" else ("args",):
        sent = [(k, ob_security.plain(v) if k in PLAIN_BOXES or k.startswith("h_") else v) for k, v in getattr(request, part).items(multi=True)]
        if sent != list(getattr(request, part).items(multi=True)):
            setattr(request, part, ImmutableMultiDict(sent))


@app.before_request
def csrf_protect():
    if request.method == "POST":
        token = session.get("_csrf")
        sent, _dot, rid = request.form.get("csrf_token", "").partition(".")
        # bytes: compare_digest raises TypeError (a 500) on a str with non-ASCII characters
        if not token or not secrets.compare_digest(token.encode("utf-8"), sent.encode("utf-8", "replace")):
            if request.endpoint == "digest_off" and request.form.get("List-Unsubscribe") == "One-Click":
                return   # "Unsubscribe" pressed in a mail program, whose server sends this; the signed address says who it is
            login = getattr(app.view_functions.get(request.endpoint), "login", None)
            # A guest's phone forgets the token when the browser is closed, or never keeps it. The gift they're giving is the same,
            # and there is no account here that another site could act for.
            if not login and not session.get("uid") and not session.get("admin") and ob_security.same_origin_form():
                return
            _stale_page(login)
        g.page_rid = session.get("uid") and _row_id(rid)


@app.before_request
def open_right_registry():
    """`?rid=` in an email's link (couple_url), or the page of one gift: when it's about another of this account's registries than
    the active one, that one becomes active. The number doesn't stay in the address: switching from there has to work."""
    if request.method == "POST" or getattr(app.view_functions.get(request.endpoint), "login", "") != "login" or not current_user():
        return None
    item, rid = request.view_args.get("item_id"), _row_id(request.args.get("rid"))
    if item:
        rid = (get_db().execute("SELECT registry_id FROM registry_items WHERE id=?", (item,)).fetchone() or [0])[0]
    if rid and any(r["id"] == rid for r in user_registries()):
        _make_active(rid)
    elif rid and not item:
        flash(_t("reg_not_yours", current_lang()), "warn")
    if "rid" not in request.args:
        return None
    rest = urlencode({k: v for k, v in request.args.items() if k != "rid"})
    return redirect(request.path + ("?" + rest if rest else ""))


ONE_ADDRESS = 6   # how many visitors' worth of anything one internet address may do


def _visitor():
    """Who is asking, for the limits: the account, else the session (hashed), else the address itself for someone who keeps no cookies."""
    if session.get("uid"):
        return "u%s" % session["uid"]
    return "s" + ob_security.hash_token(session["_csrf"])[:24] if session.get("_csrf") else "-%s" % request.remote_addr


def rate_limited(bucket, limit=20, per=600, shared=None):
    """Too many times? `limit` is what one visitor may do. A whole yeshiva, or everybody with the same internet filter, comes from one
    address, so the address may do `shared` (ONE_ADDRESS) times that; it stops whoever comes without cookies each time. shared=1:
    the address alone counts, for the doors of the admin side and for a couple's US account details."""
    db, shared = get_db(), shared or ONE_ADDRESS
    return ((shared > 1 and ob_security.rate_limited(db, bucket, _visitor(), limit, per))
            or ob_security.rate_limited(db, bucket, request.remote_addr, limit * shared, per))


def send_mail(to, subject, body, reply_to="", html=None, about=""):
    return ob_mail.enqueue(get_db(), to, subject, body, reply_to=reply_to, html=html, about=about)


def mail_html(lang, body, button=None, item=None, footer=None, typed=(), also=None):
    """The designed HTML twin of a finished text `body` (same paragraphs; `footer` lifted off the end;
    `button` = (label, url) or a list; `item` = registry/catalog row, pictured only when it has an https
    image). Never raises: on any failure the email simply goes out as text only."""
    try:
        paras, foot = ob_mailhtml.split_body(body, footer)
        return ob_mailhtml.safe_html(lang, paras, button=button, item=mail_item_pic(item, lang),
                                     footer=foot, typed=typed, also=also)
    except Exception:  # noqa: BLE001
        return None


def mail_item_pic(item, lang="en"):
    """{"name", "image"} for an item row with a picture, else None (no picture, no item block)."""
    try:
        image = (item["image"] or "").strip()
        if not image.startswith("https://"):
            return None
        return {"name": pick(item, "name", lang), "image": image}
    except (KeyError, IndexError, TypeError):
        return None


# the emails to a couple about a gift someone has just taken
TAKEN_MAILS = {"mail_reserved_item", "mail_reserved_cash", "mail_reserved_chip", "mail_reserved_many", "mail_reserved_order"}


def _nothing_left(db, reg):
    """Is every gift on the registry taken, with guests still to come?"""
    day = _event_day(reg["event_date"])
    if reg["closed_at"] or (day and day < _today()):
        return False
    items = db.execute("SELECT * FROM registry_items WHERE registry_id=? AND archived=0", (reg["id"],)).fetchall()
    breakdown = item_claim_breakdown(reg["id"])
    return bool(items) and all(gift_status(i, breakdown)["left"] <= 0 for i in items)


def notify_owner(db, reg, key, fallback_lang, item=None, qty=1, to_helpers=False, item_label=None, items=None, **kw):
    """`<key>_subj` / `<key>_body` to the registry owner — and, with `to_helpers` (the gift emails),
    to every helper who turned them on — each in their own language (users.lang; falls back to the
    current reader's), with the registry title / item name in that language and a dashboard link.
    `items`: a function lang -> text, for an email about several gifts (its {items}).
    When the gift was the last one, the email says so: until they add more, a guest who opens the registry finds nothing."""
    last = key in TAKEN_MAILS and _nothing_left(db, reg)
    people = [db.execute("SELECT email, lang FROM users WHERE id=?", (reg["user_id"],)).fetchone()]
    if to_helpers:
        people += db.execute(
            "SELECT u.email, u.lang FROM registry_members m JOIN users u ON u.id = m.user_id"
            " WHERE m.registry_id=? AND m.notify=1 ORDER BY u.id", (reg["id"],)).fetchall()
    for person in people:
        if not person or not person["email"]:
            continue
        lang = person["lang"] if person["lang"] in ("en", "he") else fallback_lang
        he = lang == "he"
        words = {k: v.get(lang, "") if isinstance(v, dict) else v for k, v in kw.items()}  # {"en": ..., "he": ...}
        words.setdefault("note", "")
        words.setdefault("title", (reg["title_he"] if he and reg["title_he"] else reg["title"]))
        words["msg"] = (_t("mail_reserved_msg", lang).format(msg=kw["guest_message"])
                        if kw.get("guest_message") else "")
        if item is not None:
            name = pick(item, "name", lang)
            words["item"] = f"{name} ×{qty}" if qty > 1 else name
        elif item_label:  # a ready-made label: a general cash gift, or a chip-in ("₪180 toward Fridge")
            words["item"] = item_label
        if items is not None:
            words["items"] = items(lang)
        dash = couple_url(reg, "dashboard", lang)
        footer = _t("mail_owner_footer", lang).format(link=dash)
        body = _t(key + "_body", lang).format(**words)
        if last:
            body += "\n\n" + tf("mail_last_gift", lang, link=couple_url(reg, "items_manage", lang, _anchor="add-more"))
        body += "\n\n" + footer
        # what the email asks them to do is its first button
        asks = [(_t("mail_btn_address", lang), couple_url(reg, "registry_edit", lang, _anchor="delivery")),
                (_t("mail_btn_add_more", lang), couple_url(reg, "items_manage", lang, _anchor="add-more"))]
        html = mail_html(lang, body, button=[b for b in asks if b[1] in body] + [(_t("mail_btn_dashboard", lang), dash)], footer=footer,
                         item=item,
                         typed=(words.get("name"), kw.get("guest_message"), kw.get("message"),
                                words.get("item"), words.get("title"), kw.get("note_raw")))
        send_mail(person["email"], _t(key + "_subj", lang).format(**words), body, html=html)


def chip_label(amount_minor, item_name, item_name_he, lang):
    """"₪180 toward Fridge" / "₪180 עבור מקרר": how a chip-in contribution reads in mails and lists."""
    name = he_order(item_name_he or item_name) if lang == "he" else item_name
    return tf("chip_toward", lang, amount=ob_money.fmt_minor(amount_minor or 0, "ILS", lang), item=name or "")


def notify_guest(db, claim, key, note=None, more=0, reply_to="", about=""):
    """`<key>_subj` / `<key>_body` to the guest who made `claim`, if they left an email — in the
    language they reserved in (both languages for claims from before that was recorded).
    `note`: a function (lang, page) -> text for the body's {note}; `page` is the guest's private page: the order's
    own page for a gift we order, where /g/ would tell them to buy it themselves.
    `more`: how many other gifts from the same basket the email is about ("Kettle and 2 more").
    Returns True when a message was queued."""
    if not claim["guest_email"]:
        return False
    reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
    item = (db.execute("SELECT name, name_he, image FROM registry_items WHERE id=?", (claim["item_id"],)).fetchone()
            if claim["item_id"] else None)
    langs = [claim["lang"]] if claim["lang"] in ("en", "he") else ["en", "he"]
    order = concierge_of_claim(db, claim["id"])
    parts = []
    htmls = []
    for lang in langs:
        he = lang == "he"
        kw = dict(couple=(reg["couple_names_he"] if he and reg["couple_names_he"] else reg["couple_names"]) or _t("the_couple", lang),
                  title=reg["title_he"] if he and reg["title_he"] else reg["title"],
                  item=pick(item, "name", lang) if item else _t("gift_cash", lang),
                  link=mail_url("registry", lang, slug=reg["slug"]))
        if claim["kind"] == "chip" and item:
            kw["item"] = chip_label(claim["amount_minor"], item["name"], item["name_he"], lang)
        if more:
            kw["item"] = tf("mail_remind_more", lang, item=kw["item"], n=more)
        page = (concierge_track_url(order["id"], lang) if order is not None
                else gift_page_url(claim["id"], claim["group_id"], lang))
        kw["note"] = note(lang, page) if note else ""
        text = _t(key + "_body", lang).format(**kw)
        parts.append((_t(key + "_subj", lang).format(**kw), text))
        # a button only when the text itself carries the link
        btn = ((_t("conc_track_btn" if order is not None else "mail_btn_gifts_page" if claim["group_id"]
                   else "mail_btn_gift_page", lang), page) if page in text
               else (_t("mail_btn_registry", lang), kw["link"]) if kw["link"] in text else None)
        paras, _foot = ob_mailhtml.split_body(text)
        htmls.append(dict(lang=lang, paragraphs=paras, button=btn, item=mail_item_pic(item, lang),
                          typed=(kw["couple"], kw["item"], kw["title"])))
    html = ob_mailhtml.safe_html(htmls[0]["lang"], htmls[0]["paragraphs"], button=htmls[0]["button"],
                                 item=htmls[0]["item"], typed=htmls[0]["typed"],
                                 also=htmls[1] if len(htmls) > 1 else None)
    send_mail(claim["guest_email"], parts[0][0], "\n\n— — —\n\n".join(b for _, b in parts), reply_to=reply_to, html=html, about=about)
    return True


def send_guest_link(db, claim_id, token, to, lang):
    """The guest's own confirmation: which gift and for whom, the next step that fits it (store, cash
    amount, or buy-anywhere), how long it's held, and the private link — their only way back to it."""
    c = db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone()
    reg = db.execute("SELECT * FROM registries WHERE id=?", (c["registry_id"],)).fetchone()
    item = (db.execute("SELECT * FROM registry_items WHERE id=?", (c["item_id"],)).fetchone()
            if c["item_id"] else None)
    he = lang == "he"
    couple = (reg["couple_names_he"] if he and reg["couple_names_he"] else reg["couple_names"]) or _t("the_couple", lang)
    if item is not None and c["kind"] == "chip":
        item_label = chip_label(c["amount_minor"], item["name"], item["name_he"], lang)
    elif item is not None:
        name = pick(item, "name", lang)
        item_label = f"{name} ×{c['qty']}" if (c["qty"] or 1) > 1 else name
    else:
        item_label = _t("gift_cash", lang)
    kw = dict(couple=couple, item=item_label, link=mail_url("guest_manage", lang, token=token))
    store_btn = None
    if item is None:  # a general cash gift is recorded as already reported
        body = _t("mail_guest_cash_body", lang).format(**kw)
    elif c["status"] != "reserved" or hold_over(c):  # "email me this link" later on: nothing is held any more
        body = _t("mail_guest_again_body", lang).format(**kw)
    else:
        if c["kind"] in ("cash", "chip"):
            nxt = (_t("mail_guest_next_cash_open", lang) if c["amount_minor"] is None else
                   _t("mail_guest_next_cash", lang).format(
                       amount=ob_money.fmt_minor(c["amount_minor"], c["currency"] or "ILS", lang)))
        elif item is not None and item["url"]:
            address = reg_address(reg, lang)
            store = (item["store"] or "").strip()
            # " from KSP" / " ב-KSP" ("ב" alone before a Hebrew store name); nothing when the store isn't named
            store_part = ("" if not store else f" ב{'' if _HE_LETTER.match(store) else '-'}{store}" if he
                          else f" from {store}")
            nxt = _t("mail_guest_next_store", lang).format(
                store_part=store_part, store_link=ext_url("go_item", item_id=item["id"]),
                address=(_t("mail_guest_address", lang).format(address=address) if address
                         else _t("mail_guest_no_address", lang)) + (_t("mail_guest_want", lang) if item["variant"] else ""))
            store_btn = (_t("mail_btn_store", lang).format(store=store) if store
                         else _t("mail_btn_store_plain", lang), ext_url("go_item", item_id=item["id"]))
        else:
            nxt = _t("mail_guest_next_plain", lang) + (_t("mail_guest_want", lang) if item is not None and item["variant"] else "")
        held = (_t("mail_guest_held", lang).format(date=format_date(c["expires_at"][:10], lang))
                if c["expires_at"] else "")
        body = _t("mail_guest_manage_body", lang).format(next=nxt, held=held, **kw)
    buttons = ([store_btn] if store_btn else []) + [(_t("mail_btn_gift_page", lang), kw["link"])]
    html = mail_html(lang, body, button=buttons, item=item,
                     typed=(couple, item_label, (item["store"] if item is not None else ""),
                            reg_address(reg, lang)))
    send_mail(to, _t("mail_guest_manage_subj", lang).format(**kw), body, html=html)


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = ob_db.connect(DB_PATH)
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Run migrations once at import time, then seed-sync the catalog
    (catalog seeding stays here — it's not part of the Phase 1 module split).
    See ob_db.seed_sync() for the adoption/insert rules (SPEC_V3 "Catalog")."""
    db = ob_db.connect(DB_PATH)
    try:
        ob_db.migrate(db)
        seed_path = BASE / "seed_catalog.json"
        if seed_path.exists():
            seed = json.loads(seed_path.read_text(encoding="utf-8"))
            with ob_db.write_txn(db):
                ob_db.seed_sync(db, seed.get("items", []))
    finally:
        db.close()


# ---------------------------------------------------------------- helpers
def _fresh_session(*keep):
    """session.clear() for login/signup/logout (no fixation, no leftovers) — but the reader's
    language survives, or a Hebrew couple lands on an English dashboard right after logging in."""
    saved = {k: session[k] for k in ("lang", "src") + keep if k in session}
    session.clear()
    session.update(saved)


def current_lang():
    if request.path == "/admin" or request.path.startswith("/admin/"):
        return "en"   # the admin side is in English only: laid out right to left its sentences come out scrambled
    lang = request.args.get("lang")
    if lang in ("en", "he"):
        session["lang"] = lang
        return lang
    if "lang" in session:
        return session["lang"]
    # first visit, no choice made yet: a phone set to Hebrew (an Israeli relative opening the
    # couple's link) gets Hebrew. Not stored, so the first tap on the language button decides.
    # Crawlers send no Accept-Language and keep getting English at the x-default URL.
    best = request.accept_languages.best_match(["en", "he", "iw"])
    return "he" if best in ("he", "iw") else "en"


def slugify(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text or "registry"


def usd(nis):
    try:
        return int(round(float(nis) / ILS_PER_USD))
    except (TypeError, ValueError):
        return 0


def valid_http_url(u):
    return ob_security.validate_url(u)


PRICE_MAX_NIS = 99999  # the price boxes say max="99999"; a bigger number is a typo (or a script) and won't fit SQLite


def form_price(raw, top=PRICE_MAX_NIS):
    """A price from a form box, in whole shekels: "89.90", as most prices here end, is 90. '' or junk -> 0, held to 0..top. A number
    too big for SQLite ("99999999999999999999") used to reach the database and answer with a server error."""
    return int(min(Decimal(ob_money.typed_number(raw) or 0), Decimal(top)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


# How people write the country they live in, for the number in front of their phone number
DIAL_CODES = (
    ("61", r"australia|אוסטרליה"), ("27", r"south africa|דרום אפריקה"), ("972", r"israel|ישראל"),
    ("1", r"\bu\.? ?s\.?( ?a)?\b|united states|states of america|^america|canada|ארה[\"״']?ב|ארצות הברית|^אמריקה|קנדה"),
    ("44", r"\bu\.? ?k\b|united kingdom|britain|england|scotland|אנגליה|בריטניה"),
    ("32", r"belgium|בלגיה"), ("33", r"france|צרפת"), ("41", r"switzerland|שוו?ייץ"), ("43", r"austria|אוסטריה"), ("49", r"germany|גרמניה"))


def wa_number(raw, country=""):
    """The digits for a wa.me link, with the country in front; "" when there's no telling which country it is. People abroad type their
    number as at home: "(917) 555-1234" was opened as it stood, and 91 is India."""
    raw = (raw or "").replace("(0)", "")   # +44 (0)7911 ...
    digits = re.sub(r"\D", "", raw.split("+", 1)[-1])
    code = next((c for c, names in DIAL_CODES if re.search(names, (country or "").strip(), re.I)), "")
    whole = "+" in raw
    if not whole and (digits.startswith("00") or digits.startswith("011") and len(digits) > 11):   # (011: how Americans dial abroad)
        whole, digits = True, digits[2 if digits.startswith("00") else 3:]
    if whole:
        pass
    elif re.fullmatch(r"05\d{8}|0[23489]\d{7}", digits) and code in ("", "1", "44", "972"):
        digits = "972" + digits[1:]
    elif digits.startswith("0"):
        code = code or ("44" if re.fullmatch(r"07\d{9}", digits) else "")   # (ten digits from 07 can be Israel, South Africa or France)
        digits = code + digits[1:] if code and code != "1" else ""
    elif re.fullmatch(r"[2-9]\d\d[2-9]\d{6}", digits) and code in ("", "1", "972"):
        digits = "1" + digits
    elif re.fullmatch(r"5\d{8}", digits) and code in ("", "1", "972"):
        digits = "972" + digits
    elif len(digits) < 11:
        digits = code + digits if code and code != "1" else ""
    digits = re.sub(r"^(%s)0" % "|".join(c for c, _names in DIAL_CODES if c != "1"), r"\1", digits)   # +972 052-...
    return digits if 9 <= len(digits) <= 15 else ""


app.jinja_env.filters["wa_number"] = wa_number


def wa_sure(raw, country=""):
    """Is wa_number's answer what the guest wrote, not a guess? Yes when they typed the country code themselves (+, 00, 011), or wrote
    a country and the number is that country's. "050-123-4567" with no country is Israel only most likely (05... is also a South African
    landline), and "9876543210" reads as America but is an Indian mobile. A message about an order opens only to a sure number, or after
    the operator says the number is right (2026-12-31)."""
    number = wa_number(raw, country)
    if not number:
        return False
    raw = (raw or "").replace("(0)", "")
    digits = re.sub(r"\D", "", raw)
    if "+" in raw or digits.startswith("00") or digits.startswith("011") and len(digits) > 11:
        return True
    code = next((c for c, names in DIAL_CODES if re.search(names, (country or "").strip(), re.I)), "")
    return bool(code) and number.startswith(code)


def days_until(iso):
    """Whole days from today to a YYYY-MM-DD date (negative = past); None if it isn't one."""
    try:
        return (datetime.strptime((iso or "")[:10], "%Y-%m-%d").date() - date.today()).days
    except ValueError:
        return None


app.jinja_env.filters["days_until"] = days_until


def img_thumb(url):
    """A smaller copy of a store's product picture for cards and lists, where the store's image server makes one on
    request: IKEA (`?f=s`, 600 px, ~32 KB instead of ~220 KB) and Shopify stores (`width=600`; cdn.shopify.com and
    the stores' own /cdn/shop/ paths). Anything else is returned unchanged. Templates pair it with
    data-full="<original>" so app.js swaps back to the full picture if the small one ever fails to load."""
    if not url or not isinstance(url, str):
        return url
    try:
        p = urlsplit(url)
    except ValueError:
        return url
    host = (p.hostname or "").lower()
    if p.scheme != "https":
        return url
    pairs = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)]
    if host.endswith("ikea.com") and "/images/products/" in p.path:
        pairs = [(k, v) for k, v in pairs if k != "f"] + [("f", "s")]
    elif host == "cdn.shopify.com" or p.path.startswith("/cdn/shop/"):
        pairs = [(k, v) for k, v in pairs if k != "width"] + [("width", "600")]
    else:
        return url
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(pairs), p.fragment))


app.jinja_env.filters["thumb"] = img_thumb


def ext_url(endpoint, **kw):
    """External URL for emails/sitemap/robots/share links — uses OB_BASE_URL
    when set (so it's correct behind a proxy without OB_TRUST_PROXY), else
    falls back to Flask's own _external=True."""
    if BASE_URL:
        return BASE_URL + url_for(endpoint, **kw)
    return url_for(endpoint, _external=True, **kw)


def mail_url(endpoint, lang, **kw):
    """ext_url for a link inside an email written in `lang`: a Hebrew email opens Hebrew pages, also in a mail app's
    own browser, which has never seen the site and may be set to English."""
    if lang == "he":
        kw["lang"] = "he"
    return ext_url(endpoint, **kw)


def couple_url(reg, endpoint, lang, **kw):
    """mail_url to a page of the couple's, for this registry. The page itself shows the active one, so when somebody who runs this
    registry has another one too, the link says which (open_right_registry)."""
    rid = reg["id"]
    several = get_db().execute(
        "SELECT 1 FROM (SELECT user_id FROM registries WHERE id=? UNION SELECT user_id FROM registry_members WHERE registry_id=?) p"
        " WHERE EXISTS (SELECT 1 FROM registries r WHERE r.user_id = p.user_id AND r.id != ?)"
        " OR EXISTS (SELECT 1 FROM registry_members m WHERE m.user_id = p.user_id AND m.registry_id != ?)", (rid,) * 4).fetchone()
    return mail_url(endpoint, lang, **(dict(kw, rid=rid) if several else kw))


def own_link(reg, endpoint, **kw):
    """From a registry's public page to a page of the couple's (Jinja): the link says which registry when another one is active."""
    active = user_registry()
    return url_for(endpoint, **(dict(kw, rid=reg["id"]) if active and active["id"] != reg["id"] else kw))


def _mail_host_trusted():
    """True when emailed account links (password reset) get their address from settings, not from the
    request's Host header: OB_BASE_URL, or OB_ALLOWED_HOSTS rejecting any other Host. Always true off the
    live (https-cookie) setup, where there is no proxy to forge a Host through."""
    return bool(BASE_URL or ALLOWED_HOSTS) or not app.config["SESSION_COOKIE_SECURE"]


def registry_share_url(slug):
    """The registry link a couple (or a guest) shares — in the language they're using, so a
    Hebrew-speaking couple's WhatsApp preview, QR code and landing page are Hebrew too
    (guests can still switch). Jinja global."""
    return ext_url("registry", slug=slug, **({"lang": "he"} if current_lang() == "he" else {}))


def current_user():
    uid = session.get("uid")
    if not uid:
        return None
    row = get_db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not row or row["session_ver"] != session.get("sv"):
        return None
    return row


def login_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        if not current_user():
            current_lang()  # keeps a ?lang= from an email link: `next` carries only the path
            rid = _row_id(request.args.get("rid"))
            return redirect(url_for("login", next=request.path + ("?rid=%d" % rid if rid else "")))
        return f(*a, **kw)
    wrapper.login = "login"      # where to log in for it (csrf_protect)
    return wrapper


ADMIN_SESSION_HOURS = 12  # admin can download the whole DB — don't keep that open for days


def current_admin():
    name = session.get("admin")
    if not name:
        return None
    try:
        started = datetime.fromisoformat(session.get("admin_at") or "")
    except ValueError:
        return None  # sessions from before admin_at existed have to log in again
    if datetime.now(timezone.utc).replace(tzinfo=None) - started > timedelta(hours=ADMIN_SESSION_HOURS):
        return None
    row = get_db().execute("SELECT * FROM admins WHERE username=?", (name,)).fetchone()
    if not row or row["session_ver"] != session.get("admin_sv"):
        return None
    return row


# What someone who helps run the site may open (admins.role = 'helper'): orders, messages and product requests. Every other
# admin page is the owner's alone, a new one too until it's named here.
HELPER_PAGES = {"admin_home", "admin_messages", "admin_msg_resolve", "admin_requests", "admin_request_done", "admin_password",
                "admin_concierge", "admin_concierge_detail", "admin_concierge_take", "admin_concierge_money",
                "admin_concierge_owed_received", "admin_concierge_link_price", "admin_concierge_read_link",
                "admin_concierge_answered", "admin_concierge_note", "admin_concierge_send_quote", "admin_concierge_whatsapp",
                "admin_concierge_send_update", "admin_concierge_reprice", "admin_concierge_ordered", "admin_concierge_status",
                "admin_concierge_save", "admin_concierge_delivery"}


def admin_owner():
    """Is the owner logged in to the admin side (and not a helper)? Jinja global."""
    row = current_admin()
    return row is not None and row["role"] == "owner"


def admin_required(f):
    @wraps(f)
    def wrapper(*a, **kw):
        row = current_admin()
        if not row:
            return redirect(url_for("admin_login"))
        if row["role"] != "owner" and request.endpoint not in HELPER_PAGES:
            flash("Only the site's owner can open that page.", "err")
            return redirect(url_for("admin_home"))
        return f(*a, **kw)
    wrapper.login = "admin_login"
    return wrapper


def _make_active(rid):
    g.page_rid = None
    if session.get("rid") != rid:
        session["rid"] = rid
    get_db().execute("UPDATE users SET last_reg=? WHERE id=? AND last_reg != ?", (rid, session.get("uid"), rid))   # it opens the next time they log in


def user_registry():
    """The registry this account manages: its own, or the one it was invited to help with. With several, the active one; and in
    a request that writes, the one its page was opened for, which becomes active. Not theirs any more: nothing is saved,
    least of all on another one."""
    reg, page = _active_registry(), g.pop("page_rid", None)
    if page and (reg is None or reg["id"] != page) and current_user():
        if not any(r["id"] == page for r in user_registries()):
            _stale_page()
        _make_active(page)
        reg = _active_registry()
    return reg


def _active_registry():
    """The one of this browser. It's kept from the first page on: switching on one phone must not change what the other one shows."""
    row = _registry_to_open()
    if row and session.get("rid") != row["id"]:
        session["rid"] = row["id"]
    return row


def _registry_to_open():
    uid, user = session.get("uid"), current_user()
    if not uid or not user:
        return None
    db = get_db()
    for rid in filter(None, (session.get("rid"), user["last_reg"])):
        # the registry picked in the switcher, or the last time, while this account still owns it or helps with it
        row = db.execute(
            "SELECT * FROM registries WHERE id=? AND (user_id=? OR EXISTS"
            " (SELECT 1 FROM registry_members m WHERE m.registry_id = registries.id AND m.user_id=?))",
            (rid, uid, uid)).fetchone()
        if row:
            return row
        session.pop("rid", None)  # deleted, or no longer ours
    return (db.execute("SELECT * FROM registries WHERE user_id=? ORDER BY closed_at IS NOT NULL, id LIMIT 1", (uid,)).fetchone()
            or db.execute("SELECT r.* FROM registries r JOIN registry_members m ON m.registry_id = r.id"
                          " WHERE m.user_id=? ORDER BY m.added_at, r.id", (uid,)).fetchone())


MAX_REGISTRIES = 10   # registries one account can own (anti-abuse); it can help with any number


def user_registries(uid=None):
    """Every registry the account owns or helps with, each with a `role` ('owner' / 'helper'):
    owned first, newest first within each group."""
    uid = uid or session.get("uid")
    if not uid:
        return []
    return get_db().execute(
        "SELECT r.*, 'owner' AS role FROM registries r WHERE r.user_id=?"
        " UNION ALL SELECT r.*, 'helper' AS role FROM registries r JOIN registry_members m ON m.registry_id = r.id"
        " WHERE m.user_id=? AND r.user_id != ?"
        " ORDER BY role DESC, id DESC", (uid, uid, uid)).fetchall()


def is_reg_owner(reg):
    """The account that made the registry (or was handed it). Only the owner changes the payment
    links, decides who else can help, and deletes the registry along with their account."""
    return bool(reg) and session.get("uid") == reg["user_id"]


def registry_owner_name(reg):
    row = get_db().execute("SELECT name FROM users WHERE id=?", (reg["user_id"],)).fetchone() if reg else None
    return row["name"] if row else ""


def can_manage(reg):
    """Owner or helper — used where a page is looked up by slug rather than through user_registry()."""
    uid = session.get("uid")
    if not reg or not uid:
        return False
    return uid == reg["user_id"] or get_db().execute(
        "SELECT 1 FROM registry_members WHERE registry_id=? AND user_id=?", (reg["id"], uid)).fetchone() is not None


# (each piece has a limit, or a long English message with numbers in it would take seconds)
_HE_APART = re.compile(r"([A-Za-z][^\u0590-\u05FF\u200f]{0,80}?)(?=\s{0,3}[,;:·|—–(]\s{0,3}[₪$~≈×]?\d[\d.,×x/%+\s-]{0,30}[\u05D0-\u05EA])")
_HE_PLUS = re.compile(r"([A-Za-z][^\u0590-\u05FF]{0,80}\+)(?=[\s,)]|$)")


@lru_cache(maxsize=8192)
def he_order(text):
    """A Hebrew line that a browser shows in order. After a name in English letters it takes a number as part of the name, so "Midea
    (14 מערכות)" has the 14 on the wrong side, and the plus of "IKEA 365+" goes before IKEA. A mark that isn't seen, right-to-left
    after the name (U+200F) or left-to-right after the plus (U+200E), puts it right."""
    return _HE_APART.sub("\\1\u200f", _HE_PLUS.sub("\\1\u200e", text)) if text and _HEBREW.search(text) else text


def pick(row, field, lang):
    """Bilingual column: prefer the *_he variant in Hebrew, fall back to EN."""
    if lang == "he":
        he = row[field + "_he"] if (field + "_he") in row.keys() else ""
        if he:
            return he_order(he)
        if isinstance(row[field], str):
            return he_order(row[field])   # a couple's own words, in one language
    return row[field]


def reg_address(reg, lang):
    """The couple's delivery address for this reader. Couples who wrote it in one language only still have an address."""
    first, other = ("delivery_note_he", "delivery_note") if lang == "he" else ("delivery_note", "delivery_note_he")
    return (reg[first] or "").strip() or (reg[other] or "").strip()


def is_spam():
    """Honeypot: the hidden 'website' field is invisible to humans; bots fill it."""
    return bool(request.form.get("website"))


def _today():
    """Today's date; one place so tests can pin it (guest reminders count in days)."""
    return date.today()


REMIND_MIN_DAYS = 3   # a registry whose simcha is closer than this offers no reminder


def _event_day(iso):
    """The registry's event_date as a date, or None."""
    try:
        return date.fromisoformat((iso or "")[:10])
    except ValueError:
        return None


def reminder_send_on(event, today):
    """The day a guest's "remind me" email goes out: a week before the simcha, two days before when it is
    less than 9 days away, never earlier than tomorrow. None when the event is under REMIND_MIN_DAYS away."""
    days = (event - today).days
    if days < REMIND_MIN_DAYS:
        return None
    send = event - timedelta(days=2 if days < 9 else 7)
    return max(send, today + timedelta(days=1))


def sent_key(same=("message", "note", "guest_email", "guest_phone", "guest_country")):
    """What tells a form sent twice (a double tap, a retry) from another gift: the key its page came with and what the form asks
    for, without the fields in `same`. "" for a form with no key. The key alone isn't enough: Back on a phone brings the page as it was
    left, key and all, and the next gift chosen on it was taken for the first one sent again and never written down."""
    key = (request.form.get("form_key") or "").strip()[:80]
    asks = sorted((k, v.strip()) for k, v in request.form.items(multi=True) if k not in ("csrf_token", "form_key", "website") + same)
    return key and key + "." + hashlib.sha256(repr((request.path, asks)).encode("utf-8", "replace")).hexdigest()[:20]


def _sent_before(db, form_key):
    """What this very form already gave or asked us to order, as _basket_done takes it; "" when nothing. The database is asked and not
    the browser: on a bad line the gift is written down, the answer never arrives, and the guest sends the form again. What was
    cancelled since doesn't count, so it can be given again from the same page."""
    if not form_key:
        return ""
    order = db.execute("SELECT id, claim_id FROM concierge_requests WHERE form_key=? AND status != 'cancelled' ORDER BY id", (form_key,)).fetchone()
    if order:
        own = db.execute("SELECT w.id, w.group_id FROM claims c JOIN claims w ON w.id=c.given_with WHERE c.id=?", (order["claim_id"],)).fetchone()
        if own:   # the gifts of the same basket they give themselves
            session["conc_rest"] = dict(id=order["id"], url=url_for("guest_basket" if own["group_id"] else "guest_manage",
                                                                    token=gift_page_token(own["id"], own["group_id"])))
        return "o:%d" % order["id"]
    group = db.execute("SELECT id FROM claim_groups WHERE form_key=?", (form_key,)).fetchone()
    claims = db.execute("SELECT id, status FROM claims WHERE %s=?" % ("group_id" if group else "idempotency_key"),
                        (group["id"] if group else form_key,)).fetchall()
    if any(c["status"] != "cancelled" for c in claims):
        return ((session.get("claim_tokens") or {}).get(form_key)
                or ("b:" + gift_page_token(0, group["id"]) if group else gift_page_token(claims[0]["id"])))
    if group or claims:
        db.execute("UPDATE claim_groups SET form_key=NULL WHERE form_key=?", (form_key,))
        db.execute("UPDATE claims SET idempotency_key=NULL WHERE idempotency_key=?", (form_key,))
    return ""


class _SentTwice(Exception):
    """The same form came twice at the same moment: `response` leads to what the first one made."""
    def __init__(self, response):
        super().__init__()
        self.response = response


def _once(db, form_key):
    """First thing inside the transaction that writes an order. The form was asked about before it was read, but two of the same can
    come together (a button pressed twice before app.js is there to stop it), and only here is the other one done."""
    was = _sent_before(db, form_key)
    if was:
        raise _SentTwice(_basket_done(was, done=None))


@app.errorhandler(_SentTwice)
def _sent_twice(e):
    return e.response


def _remember_claim_token(form_key, token):
    """After a gift is written down, keep form_key -> its raw token in the guest's own session (capped at 10), so the same form
    sent again leads to the very address they have. The database only has the token's hash; without the session _sent_before
    makes a signed one."""
    if not form_key:
        return
    tokens = session.get("claim_tokens") or {}
    tokens[form_key] = token
    if len(tokens) > 10:
        for k in list(tokens)[:len(tokens) - 10]:
            del tokens[k]
    session["claim_tokens"] = tokens


def _prefs(reg):
    """Parse registries.preferences_json -> dict, never raising."""
    try:
        return json.loads(reg["preferences_json"] or "{}")
    except (ValueError, TypeError):
        return {}


# ---- a form that writes a whole row, open on two phones (2026-12-29)
def _seen_mark(v):
    return hashlib.sha256(("" if v is None else str(v)).replace("\r\n", "\n").strip().encode("utf-8", "replace")).hexdigest()[:8]


def seen_marks(shown):
    """The hidden `seen` of such a form: what each box held when the page was opened, as short marks."""
    return " ".join("%s:%s" % (k, _seen_mark(v)) for k, v in shown.items())


def only_changed(f, now):
    """The couple are two people with two phones, and the one who saved last used to put back everything the other had changed while
    the page was open. Returns (form, kept, over): the form with the boxes this person left alone as they are `now`; `kept` = those
    that somebody else changed meanwhile; `over` = those both changed (what was typed here is saved)."""
    seen = dict(p.split(":", 1) for p in (f.get("seen") or "").split() if ":" in p)
    f, kept, over = f.copy(), [], []
    for k, v in now.items():
        if seen.get(k) in (None, _seen_mark(v)):
            continue
        if _seen_mark(f.get(k)) == seen[k]:
            kept.append(k)
            f[k], seen[k] = "" if v is None else str(v), _seen_mark(v)
        elif _seen_mark(f.get(k)) != _seen_mark(v):
            over.append(k)
    f["seen"] = " ".join("%s:%s" % p for p in seen.items())
    return f, kept, over


def _flash_both(kept, over, names, lang):
    """After saving such a form: which parts somebody else changed meanwhile. `names`: box -> the i18n key of its label or part."""
    for key, boxes, kind in (("both_kept", kept, "ok"), ("both_over", over, "warn")):
        what = list(dict.fromkeys(_t(names[b], lang).split(" (")[0] for b in boxes))
        if what:
            flash(tf(key, lang, what=", ".join(what)), kind)


def reg_pay_links(reg):
    """[(t-key, url), ...] for whichever cash-gift links the couple added and
    that still classify to a known provider."""
    links = []
    for col, key in (("paypal_url", "pay_paypal"), ("stripe_url", "pay_stripe"),
                     ("bit_url", "pay_bit")):
        u = reg[col] if col in reg.keys() else ""
        if u:
            try:
                _provider, canon = ob_security.classify_pay_url(u)
                links.append((key, canon))
            except ValueError:
                continue
    return links


def paypal_base(url):
    """The couple's paypal.me link without anything after their name, or "" when it is some other kind of link. Only
    a bare paypal.me/<name> can carry an amount; a link the couple already gave an amount stays as they wrote it."""
    m = re.match(r"^https?://(?:www\.)?(?:paypal\.me|paypal\.com/paypalme)/([A-Za-z0-9]{1,40})/?$", url or "", re.I)
    return "https://paypal.me/" + m.group(1) if m else ""


# currencies the site can show and PayPal can send. Not the rand: paypal.me/<name>/500ZAR doesn't open
PAYPAL_CURRENCIES = ("ILS", "USD", "EUR", "GBP", "CAD", "AUD", "CHF")


def pay_url(url, minor=None, currency="ILS"):
    """The couple's own payment link, opening with the amount already filled in where the provider allows it (PayPal,
    and Venmo on a page for friends).
    The money still goes from the guest straight to the couple."""
    base = paypal_base(url)
    venmo = re.match(r"^https?://(?:www\.|account\.)?venmo\.com/(?:u/)?([\w-]{3,40})/?$", url or "", re.I | re.A)
    if venmo and minor and currency == "USD" and venmo.group(1).lower() != "code":   # (/code is a QR code's link: as it is)
        return "https://venmo.com/%s?txn=pay&amount=%d.%02d" % ((venmo.group(1),) + divmod(int(minor), 100))
    if not base or not minor or currency not in PAYPAL_CURRENCIES:
        return url
    whole, rest = divmod(int(minor), 100)
    return "%s/%d%s%s" % (base, whole, ".%02d" % rest if rest else "", currency)


TRANSFER_SERVICES = {"wise": "https://wise.com/", "remitly": "https://www.remitly.com/"}


def reg_bank(reg):
    """The couple's complete Israeli bank details as a dict for the registry page, or None when they added none
    (or only part of them). Re-validated on every read, so a bad row can never show."""
    if not reg or "bank_holder" not in reg.keys():
        return None
    data, err = ob_security.validate_bank(reg["bank_holder"], reg["bank_code"], reg["bank_branch"],
                                          reg["bank_account"], reg["bank_iban"])
    if err or not data["bank_holder"]:
        return None
    en, he, bic = ob_security.IL_BANKS.get(data["bank_code"], ("Bank " + data["bank_code"], "בנק " + data["bank_code"], ""))
    iban = data["bank_iban"]
    return dict(holder=data["bank_holder"], code=data["bank_code"], name_en=en, name_he=he, bic=bic,
                branch=data["bank_branch"], account=data["bank_account"], iban=iban,
                iban_display=" ".join(iban[i:i + 4] for i in range(0, len(iban), 4)))



def reg_us(reg):
    """The couple's own Zelle and/or US bank account, or None. Re-validated on every read. Pages only say that it
    exists; the details themselves come from /r/<slug>/us, so a crawler or a page's source never has them."""
    if not reg or "us_holder" not in reg.keys():
        return None
    data, err = ob_security.validate_us(*(reg[c] for c in US_COLS))
    if err or not data["us_holder"]:
        return None
    return dict(holder=data["us_holder"], zelle=data["us_zelle"], routing=data["us_routing"],
                account=data["us_account"], kind=data["us_kind"])


def reg_cash_ok(reg):
    """Can a guest send this couple money at all: a pay link, the Israeli account, or US details."""
    return bool(reg_pay_links(reg) or reg_bank(reg) or reg_us(reg))


def item_routes(item, pay_links):
    """Card-rule plumbing (SPEC_V3 "Catalog" -> "Card rules"): what can a
    guest actually do with this gift?
      store — a valid store link exists -> "Reserve and buy from the store"
      cash  — the couple has at least one working pay link -> "Send money
              for this gift" (allowed even for a kind='idea' row: an idea
              still needs money, it just has no store link to click through)
    Neither -> shown as an idea with no button; the dashboard flags it."""
    has_url = bool(item["url"]) if "url" in item.keys() else False
    return dict(store=has_url, cash=bool(pay_links))


def _active_affiliate_rules():
    """Active affiliate rules, read once per request (go_url runs per card)."""
    if "aff_rules" not in g:
        g.aff_rules = get_db().execute("SELECT * FROM affiliate_rules WHERE active=1").fetchall()
    return g.aff_rules


def _direct_destination(item):
    """The tagged store URL when the active rule matching this item's URL is a 'param' rule marked
    `direct` (Amazon: its rules disfavour a redirect that hides the referring page); else None."""
    url = item["url"] if "url" in item.keys() else ""
    if not url:
        return None
    rules = _active_affiliate_rules()
    if not rules:
        return None
    final, rule_id = ob_affiliate.tag_url(url, rules)
    if rule_id is None or not valid_http_url(final):
        return None
    rule = next((r for r in rules if r["id"] == rule_id), None)
    if rule is None or rule["kind"] != "param" or not rule["direct"]:
        return None
    return final


def _go_path(item):
    if "category" in item.keys() and "registry_id" not in item.keys() and "sort" in item.keys():
        return url_for("go_catalog", catalog_id=item["id"])
    return url_for("go_item", item_id=item["id"])


def go_url(item):
    """/go/ handoff-click URL for a catalog or registry item. Jinja global —
    see PROJECT_KNOWLEDGE.md "Click tracking" for the return-key contract.
    A 'direct' affiliate rule links the tagged store URL itself (see go_attrs for the click ping)."""
    if "clicks" not in item.keys():
        return item["url"] if "url" in item.keys() else ""
    direct = _direct_destination(item)
    return direct if direct else _go_path(item)


def go_attrs(item):
    """Extra attributes for a link built with go_url(): for a direct link, `data-go-ping` names the
    POST endpoint app.js beacons so the click is still counted. Empty otherwise. Jinja global."""
    if "clicks" not in item.keys() or not _direct_destination(item):
        return ""
    return Markup(' data-go-ping="%s"' % escape(_go_path(item) + "/ping"))


def fmt_date(iso, lang=None):
    """Human-readable date for display ("15 December 2026" / "15 בדצמבר 2026")
    from a stored ISO date or datetime string (i18n.format_date). The stored
    value is never changed; anything unparsable is returned as-is."""
    return format_date(iso, lang or current_lang())


def estimate_label(price_nis, lang=None):
    """"≈ $49 (approx., rate as of 2026-09-01)" in the session/registry display
    currency, or '' when that currency is ILS (no estimate needed) or isn't
    configured in OB_RATES. Jinja global for public templates."""
    lang = lang or current_lang()
    cur = (session.get("cur") or getattr(g, "display_currency", None)
           or ("USD" if "USD" in ob_money.CURRENCIES else "ILS"))
    if cur == "ILS" or not price_nis:
        return ""
    minor = int(price_nis) * 100
    est_minor = ob_money.estimate(minor, cur)
    if est_minor is None:
        return ""
    est_minor = int(round(est_minor / 100.0)) * 100  # approximate → whole units
    body = ob_money.fmt_minor(est_minor, cur, lang)
    return _t("estimate_label", lang).format(amount=body)


def estimate_note(lang=None):
    """One-per-page footnote explaining the ≈ estimates (currency, rate date).
    Empty when the display currency is ILS, so pages show nothing extra."""
    lang = lang or current_lang()
    cur = (session.get("cur") or getattr(g, "display_currency", None)
           or ("USD" if "USD" in ob_money.CURRENCIES else "ILS"))
    if cur == "ILS" or cur not in ob_money.CURRENCIES:
        return ""
    date = "⁨" + fmt_date(ob_money.RATES_DATE, lang) + "⁩" if ob_money.RATES_DATE else ""
    key = "estimate_note_dated" if ob_money.RATES_DATE else "estimate_note"
    return _t(key, lang).format(cur=cur, date=date)


def _insert_registry_item_from_catalog(db, reg_id, c):
    """Copy a catalog_items row onto a registry (used by items_add, items_starter,
    and pending_add-after-signup). Carries kind/price_status/price_checked_at
    forward per SPEC_V3 "Card rules". A gift the couple removed earlier comes back as it was (same row, with
    any reservations on it) instead of being added a second time. Returns the row's id."""
    old = db.execute("SELECT id FROM registry_items WHERE registry_id=? AND catalog_id=? AND archived != 0"
                     " ORDER BY archived, id DESC LIMIT 1", (reg_id, c["id"])).fetchone()
    if old:
        db.execute("UPDATE registry_items SET archived=0, removed_at=NULL, position=NULL WHERE id=?", (old["id"],))
        return old["id"]
    return _copy_catalog_item(db, reg_id, c)


def _copy_catalog_item(db, reg_id, c):
    """A new registry_items row with the catalog item's details. Returns its id."""
    def _c(field, default=""):
        return c[field] if field in c.keys() and c[field] is not None else default
    return db.execute(
        "INSERT INTO registry_items (registry_id, catalog_id, name, name_he, brand,"
        " category, price_nis, store, url, image, kind, price_status, price_checked_at,"
        " model, model_he, availability, notes, notes_he)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (reg_id, c["id"], c["name"], c["name_he"], c["brand"], c["category"],
         c["price_nis"], c["store"], c["url"], c["image"], _c("kind", "product"),
         _c("price_status", "estimate"), _c("price_checked_at"),
         _c("model"), _c("model_he"), _c("availability", "unknown"), _c("notes"), _c("notes_he"))).lastrowid


def _apply_pending_add(db, reg_id, catalog_ids):
    """Apply session['pending_add'] catalog ids (queued while the guest was
    logged out) onto a freshly-created registry. Skips inactive/missing ids
    and ones already on the registry. Returns how many were added."""
    added = 0
    for cid in catalog_ids:
        c = db.execute("SELECT * FROM catalog_items WHERE id=? AND active=1", (cid,)).fetchone()
        if not c:
            continue
        exists = db.execute("SELECT 1 FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id=?",
                            (reg_id, c["id"])).fetchone()
        if not exists:
            _insert_registry_item_from_catalog(db, reg_id, c)
            added += 1
            q = (session.get("pending_qty") or {}).get(str(c["id"]))  # set by the list quiz
            if isinstance(q, int) and 1 < q < 100:
                db.execute("UPDATE registry_items SET qty_wanted=? WHERE registry_id=? AND catalog_id=?",
                           (q, reg_id, c["id"]))
    return added


def _blank_breakdown():
    return dict(reserved=0, reported=0, received=0, committed=0, chip_minor=0, chip_reserved_minor=0,
                chip_reported_minor=0, chip_received_minor=0, chip_count=0)


def _chip_state(price_nis, b):
    """(fully_funded, state) for a chip-in item from its chip sums `b` (see item_claim_breakdown) and
    price. state = 'received' when every active chip was confirmed, 'reported' when none is merely
    reserved, else 'reserved'. (False, None) while the goal (price in agorot) isn't met."""
    goal = int(price_nis or 0) * 100
    funded = b.get("chip_minor", 0)
    if not b.get("chip_count") or goal <= 0 or funded < goal:
        return False, None
    if b.get("chip_received_minor", 0) >= funded:
        return True, "received"
    if b.get("chip_reserved_minor", 0) == 0:
        return True, "reported"
    return True, "reserved"


def item_order(reg):
    """ORDER BY for a registry's gifts: the couple's own order once they have dragged one (gifts added since come
    last), else most wanted first, then by category."""
    own = "own_order" in reg.keys() and reg["own_order"]
    return " ORDER BY position IS NULL, position, category, id" if own else " ORDER BY priority DESC, category, id"


def item_claim_breakdown(registry_id):
    """Per-item committed quantity split by lifecycle status:
    {item_id: {'reserved': n, 'reported': n, 'received': n, 'committed': n, chip_*...}}.
    Expired reservations (status still 'reserved' but past expires_at) are not
    counted — they free the quantity again even before `manage.py
    expire-claims` runs. The public registry page uses this to label a card
    Reserved / Reported / Received instead of a blanket "Gifted".
    Chip-in contributions (kind='chip', qty=0) add to the chip_* sums: chip_minor (active total),
    chip_reserved_minor / chip_reported_minor / chip_received_minor, chip_count (active rows).
    A FULLY funded chip-in item also counts as one committed unit (in the bucket its chips
    imply), so every caller that counts taken gifts from `committed` treats it as taken, and a
    partly funded one as still open."""
    now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    db = get_db()
    rows = db.execute(
        "SELECT item_id, status, COALESCE(SUM(qty),0) AS n,"
        " COALESCE(SUM(CASE WHEN kind='chip' THEN amount_minor END),0) AS chip_minor,"
        " COALESCE(SUM(kind='chip'),0) AS chip_n FROM claims"
        " WHERE registry_id=? AND item_id IS NOT NULL"
        " AND status IN ('reserved','reported','received')"
        " AND (expires_at IS NULL OR expires_at > ? OR status != 'reserved')"
        " GROUP BY item_id, status", (registry_id, now)).fetchall()
    out = {}
    for r in rows:
        d = out.setdefault(r["item_id"], _blank_breakdown())
        d[r["status"]] += r["n"]
        d["committed"] += r["n"]
        d["chip_minor"] += r["chip_minor"]
        d["chip_" + r["status"] + "_minor"] += r["chip_minor"]
        d["chip_count"] += r["chip_n"]
    chip_ids = [i for i, d in out.items() if d["chip_count"]]
    if chip_ids:
        prices = {r["id"]: r["price_nis"] for r in db.execute(
            "SELECT id, price_nis FROM registry_items WHERE registry_id=? AND id IN (%s)"
            % ",".join("?" * len(chip_ids)), [registry_id] + chip_ids)}
        for i in chip_ids:
            d = out[i]
            if d["committed"]:
                continue  # a whole-item claim holds it (chip-in and whole claims never coexist)
            full, state = _chip_state(prices.get(i), d)
            if full:
                d[state] += 1
                d["committed"] += 1
                d["chip_full"] = True
    return out


def item_claim_counts(registry_id):
    """Committed quantity per item (reserved + reported + received, minus
    expired reservations). Thin wrapper over item_claim_breakdown()."""
    return {k: v["committed"] for k, v in item_claim_breakdown(registry_id).items()}


def gift_status(item, breakdown):
    """Shared presentation rule for a registry item's gift state (used by the
    public registry, the sample, the items page and tests):
      state  — 'open' (nothing committed), 'partial' (some units still
               available), or, when nothing is left: 'received' (every
               committed unit confirmed by the couple), 'reported' (a guest
               says it's bought/sent, not yet confirmed) or 'reserved'.
      left   — units a guest can still take (never negative)
      chip   — for a chip-in item: dict(funded_minor, goal_minor, remaining_minor, pct, count), else None.
               Funded < goal -> state 'partial', left 1; funded >= goal -> left 0 and state by the chips.
    Nothing here implies payment verification; 'reported' is the guest's own
    word and 'received' is the couple's confirmation."""
    qty = item["qty_wanted"] if "qty_wanted" in item.keys() else 1
    b = dict(_blank_breakdown(), **((breakdown or {}).get(item["id"]) or {}))
    keys = item.keys()
    chip = None
    if (b["chip_count"] or ("chip_in" in keys and item["chip_in"])) and (not b["committed"] or b.get("chip_full")):
        # chips are the only claims on this item: take the unit buckets from them (the breakdown may
        # already carry the "fully funded" unit, so reset rather than add it twice)
        b.update(reserved=0, reported=0, received=0, committed=0)
        goal = int(item["price_nis"] or 0) * 100 if "price_nis" in keys else 0
        funded = b["chip_minor"]
        full, state = _chip_state(item["price_nis"] if "price_nis" in keys else 0, b)
        if full:
            b[state] = 1
            b["committed"] = 1
        chip = dict(funded_minor=funded, goal_minor=goal, remaining_minor=max(goal - funded, 0),
                    pct=min(100, funded * 100 // goal) if goal else 0, count=b["chip_count"])
    left = max(qty - b["committed"], 0)
    if left > 0:
        state = "partial" if (b["committed"] or b["chip_count"]) else "open"
    elif b["received"] >= qty:
        state = "received"
    elif b["reported"]:
        state = "reported"
    else:
        state = "reserved"
    return dict(state=state, left=left, qty=qty, chip=chip, **b)


# keyword -> item-specific line illustration (<symbol id="ill-*"> in base.html).
# Only used when an item has no photo; falls back to the category drawing.
_ILLUSTRATION_RULES = (
    (("shtender",), "shtender"),  # 2026-11-25; not the Hebrew: "סטנדר" is inside "סטנדרטי"
    # 2026-12-05 baby & bris: pram / crib drawings; anything else in the baby category gets the category drawing
    (("stroller", "pushchair", "pram ", "עגלת"), "baby"),
    (("crib", "baby cot", "travel cot", "מיטת תינוק", "עריסה"), "crib"),
    # 2026-11-23 additions, checked first so a broader rule ("shabbos", "fan", "table") cannot steal them
    (("air conditioner", "מזגן"), "aircon"),
    (("water bar", "בר מים", "tami4", "tami 4"), "waterbar"),
    (("bed frame", "מסגרת מיטה"), "bed"),
    (("wardrobe", "ארון בגדים"), "wardrobe"),
    (("shabbos timer", "shabbos clock", "שעון שבת"), "timer"),
    # cash funds ("Sefarim fund", "קרן ספרים"): the money-box drawing, ahead of every keyword rule
    (("fund ", "קרן "), "boxes"),
    # 2026-11-21 additions, checked early so "organizer"/"bowl"/"fan" in a longer name cannot steal them
    (("smoke detector", "smoke alarm", "גלאי עשן"), "detector"),
    (("power strip", "extension cord", "extension lead", "surge protector", "מפצל חשמל", "כבל מאריך", "מאריך חשמל",
      "travel adapter", "travel plug", "plug adapter", "מתאם נסיעות", "מתאם חשמל"), "powerstrip"),   # 2026-12-30: the nearest drawing
    (("toothbrush", "מברשת שיניים", "מחזיק מברשות"), "toothbrush"),
    (("pedal bin", "waste bin", "trash can", "rubbish bin", "kitchen bin", "bathroom bin", "swing bin", "bin with lid", "פח אשפה", "פח פדל", "פח קטן", "פח עם מכסה"), "bin"),  # not bare "פח": it also means tin (תבנית פח)
    # checked before the broad rules below: "cookie sheets" must not hit "sheet" (bedding)
    (("cookie sheet", "baking pan", "baking dish", "oven dish", "kugel pan", "loaf", "תבנית"), "bakeware"),
    # 2026-10-25 additions, checked first: the more specific names before the broad rules below
    (("cutting board", "קרש חיתוך"), "board"),
    (("cake stand", "rotating", "lazy susan", "מעמד עוגה", "מגש הגשה מסתובב"), "cakestand"),
    (("measuring", "kitchen scale", "מדידה", "משקל מטבח"), "measure"),
    (("spice", "salt", "תבלינים", "מלחייה"), "spices"),
    (("rolling pin", "pastry", "מערוך"), "rolling"),
    (("garlic", "peeler", "מכבש שום", "קולפן"), "cutlery"),
    (("hamper", "laundry basket", "clothes drying", "סל כביסה", "ייבוש כביסה"), "hamper"),
    (("drying rack", "dish rack", "מתקן ייבוש"), "dishrack"),
    (("havdalah", "הבדלה"), "havdalah"),
    (("netilas", "washing cup", "mayim achronim", "נטלה", "נטילת ידיים", "מים אחרונים"), "netilas"),
    (("seder", "קערת ליל הסדר", "קערת סדר"), "seder"),
    (("ironing", "steam iron", "מגהץ"), "iron"),
    (("hanger", "coat stand", "קולב", "מתלה לכובעים"), "hanger"),
    (("storage box", "container", "organizer", "קופסאות אחסון", "מארגנ", "shoe cabinet", "ארון נעליים", "tzedakah", "tallit bag", "tallis bag", "קופסת צדקה", "תיק טלית"), "boxes"),
    (("step stool", "stool", "שרפרף"), "stool"),
    (("tool kit", "toolbox", "first aid", "ארגז כלים", "עזרה ראשונה"), "toolbox"),
    (("sandwich", "waffle", "panini", "טוסטר לחיצה", "וופל"), "press"),
    (("carbonator", "soda", "סודה"), "soda"),
    (("guest bed", "folding bed", "מיטה מתקפלת", "מיטות מתקפלות"), "bedding"),
    (("bowl", "colander", "strainer", "honey dish", "קערה", "קערות", "מסננת", "קערית דבש"), "bowls"),
    (("bath mat", "shower", "מקלחת", "אמבטיה"), "towel"),
    (("hot plate", "platta", "פלטה"), "platta"),
    (("urn", "meicham", "pump pot", "מיחם"), "urn"),
    (("kettle", "flask", "thermos", "קומקום", "תרמוס"), "kettle"),
    (("stand mixer", "hand mixer", "מיקסר"), "mixer"),
    (("slow cooker", "rice cooker", "crock", "cholent", "בישול איטי", "סיר אורז"), "slowcooker"),
    (("towel", "bathrobe", "מגבת", "מגבות", "חלוק"), "towel"),
    (("candlestick", "פמוט"), "candlesticks"),
    (("kiddush", "קידוש"), "kiddush"),
    (("challah", "matzah", "חלה", "מצות"), "challah"),
    (("menorah", "chanukah", "חנוכייה"), "menorah"),
    (("mezuzah", "מזוזה"), "mezuzah"),
    (("dinnerware", "plates", "porcelain", "צלחות", "כלי אוכל"), "dinnerware"),
    (("cutlery", "knife", "knives", "salad servers", "סכו", "סכין", "כלי הגשה לסלט"), "cutlery"),
    (("glassware", "wine", "pitcher", "carafe", "כוסות", "יין"), "glassware"),
    (("pots", "frying pan", "cast-iron", "cast iron", "dutch", "deep fryer", "סירים", "מחבת", "סיר לחם", "סיר טיגון"), "pots"),
    (("table", "chairs", "שולחן", "כיסא"), "table"),
    (("sheet", "duvet", "blanket", "pillow", "bedspread", "mattress", "linen", "מצעים", "שמיכ", "כרית"), "bedding"),
    (("fridge", "freezer", "מקרר", "מקפיא"), "fridge"),
    (("washing", "washer", "dryer", "dishwasher", "מכונת כביסה", "מדיח", "מייבש"), "washer"),
    (("oven", "microwave", "toaster", "air fryer", "bread maker", "תנור", "מיקרוגל", "טוסטר", "אופה לחם"), "oven"),
    (("blender", "food processor", "בלנדר", "מעבד מזון"), "blender"),
    (("coffee", "frother", "קפה"), "coffee"),
    (("vacuum", "sponja", "broom", "bucket", "שואב", "ספונג", "דלי ניקוי"), "cleaning"),
    (("bookcase", "sefarim", "shas", "chumash", "siddur", "machzor", "bentcher", "mishna berura", "ספרי", "ספרייה",
      "משנה ברורה"), "books"),
    (("sukkah", "esrog", "סוכה", "אתרוג"), "sukkah"),
    (("lamp", "מנורה"), "lamp"),
    (("fan", "heater", "radiator", "dehumidifier", "מאוורר", "חימום", "רדיאטור", "לחות"), "fan"),
    (("couch", "sofa", "rug", "curtain", "mirror", "door mat", "ספה", "שטיח", "וילון", "מראה"), "sofa"),
    # 2026-12-05 product batch: checked last, so they only catch names no rule above matched
    (("cordless screwdriver", "cordless drill", "מברגה", "מקדחה"), "toolbox"),
    (("wall clock", "שעון קיר"), "timer"),
    (("folding chair", "dining chair", "כיסא מתקפל", "כיסא אוכל"), "stool"),
    (("kos eliyahu", "כוס אליהו"), "kiddush"),
    (("tallis", "טלית"), "towel"),
    (("tehillim", "kitzur shulchan aruch", "תהילים", "קיצור שולחן ערוך"), "books"),
    (("stockpot", "saucepan", "wok", "סיר", "ווק"), "pots"),
    (("cake pan", "springform", "roasting pan", "תבנית"), "bakeware"),
    (("teapot", "tea set", "קומקום תה", "סט תה"), "kettle"),
    (("cake dome", "פעמון עוגה"), "cakestand"),
    (("salad spinner", "מייבש חסה"), "bowls"),
    (("bread box", "storage jar", "glass jar", "קופסת לחם", "צנצנת"), "boxes"),
    (("serving tray", "מגש הגשה"), "board"),
    # 2026-12-06 batch
    (("desk chair", "office chair", "כיסא משרדי", "כיסא מחשב"), "stool"),
    (("desk", "שולחן כתיבה"), "table"),
    (("kitchen trolley", "עגלת מטבח"), "boxes"),
    (("dish drainer", "מתקן ייבוש כלים"), "dishrack"),
    (("bathroom cabinet", "ארון אמבטיה"), "wardrobe"),
    (("step ladder", "סולם"), "stool"),
    (("hand tool set", "סט כלי עבודה"), "toolbox"),
    (("flashlight", "פנס"), "lamp"),
    (("juicer", "מסחטה", "מסחטת"), "blender"),
    (("popcorn", "פופקורן"), "bowls"),
    (("mishnayos", "rambam", "ein yaakov", "midrash", "tanach", "משניות", "רמב״ם", "עין יעקב", "מדרש", "תנ״ך"), "books"),
    (("besamim", "בשמים"), "havdalah"),
    (("candle tray", "מגש נרות"), "candlesticks"),
    # 2026-12-07 batch
    (("meat grinder", "egg cooker", "ice cream maker", "humidifier", "מטחנת בשר", "מכשיר לבישול ביצים", "מכונת גלידה", "מכשיר אדים"), "blender"),
    (("steam floor cleaner", "dustpan", "מנקה קיטור", "יעה"), "cleaning"),
    (("dish-soap dispenser", "oil bottle", "drinks dispenser", "מתקן סבון", "בקבוק שמן", "מתקן שתייה"), "glassware"),
    (("serving spoons", "כפות הגשה"), "cutlery"),
    (("storage ottoman", "shoe rack", "הדום אחסון", "מעמד נעליים"), "boxes"),
    (("haggadah", "zemiros", "הגדה", "זמירות"), "books"),
    (("schach", "סכך"), "sukkah"),
    (("birkas habayis", "eishes chayil", "hafrashas challah", "brachon", "plaque", "ברכת הבית", "אשת חיל", "הפרשת חלה", "שלט"), "mezuzah"),
    # 2026-12-08 batch
    (("serving plate", "צלחת הגשה"), "board"),
    (("cheese board", "מגש גבינות"), "board"),
    (("cloth napkins", "מפיות בד"), "towel"),
    # 2026-12-10 batch
    (("utensil holder", "can opener", "whisk", "cooking utensils", "מעמד לכלי מטבח", "פותחן", "מטרפה", "כלי בישול"), "cutlery"),
    (("chest of drawers", "שידת מגירות"), "wardrobe"),
    (("pressure cooker", "סיר לחץ"), "pots"),
    (("wall shelf", "hook rack", "מדף לקיר", "מתלה לקיר"), "boxes"),
    (("vase", "אגרטל"), "glassware"),
    (("scissors", "shears", "מספריים"), "cutlery"),
    # 2026-12-28 batch: the small everyday things
    (("mug", "french press", "ספל", "פרנץ"), "coffee"),
    (("apron", "סינר"), "towel"),
    (("placemat", "פלייסמט"), "dinnerware"),
    (("trivet", "coaster", "bed tray", "תחתית", "תחתיות", "מגש למיטה"), "board"),
    (("napkin holder", "lunch box", "מתקן למפיות", "קופסת אוכל"), "boxes"),
    (("muffin", "מאפינס"), "bakeware"),
    (("toilet brush", "toilet paper", "מברשת לאסלה", "נייר טואלט"), "toothbrush"),
    (("bathroom scale", "משקל אדם"), "measure"),
    (("armchair", "recliner", "wing chair", "roller blind", "כורסה"), "sofa"),
    (("air purifier", "מטהר אוויר"), "fan"),
    (("tongs", "מלקחיים"), "cutlery"),
    (("water bottle", "בקבוק מים"), "kettle"),
    (("bookend", "תומכי ספרים"), "books"),
    (("tealight", "נרות"), "candlesticks"),
    (("picture frame", "memo board", "מסגרת לתמונה", "לוח מודעות"), "frame"),
    (("umbrella", "מטרייה", "מטריה"), "umbrella"),
    (("suitcase", "luggage", "מזווד"), "suitcase"),
    (("sewing", "תפירה"), "sewing"),
)


def illustration_for(item):
    """Symbol id (without the 'ill-' prefix) for an item without a photo:
    item-specific when a keyword matches, otherwise the category drawing."""
    name = ((item["name"] if "name" in item.keys() else "") or "").lower()
    key = ((item["seed_key"] if "seed_key" in item.keys() else "") or "").lower().replace("-", " ")
    hay = name + " " + key
    for words, symbol in _ILLUSTRATION_RULES:
        if any(w in hay for w in words):
            return symbol
    cat = item["category"] if "category" in item.keys() else "home"
    return cat if cat in CATEGORIES else "home"


def csv_safe(cell):
    """CSV-injection guard: prefix a leading apostrophe if the cell could be
    interpreted as a formula by Excel/Sheets."""
    text = "" if cell is None else str(cell)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


_BOT_UA_RE = re.compile(
    # (a CUBOT is a phone, and a guest can read this in Telegram's own browser: TelegramBot is the one that fetches)
    r"(?<!cu)bot|crawl|spider|slurp|preview|fetch|scan|monitor|curl|wget|python-|httpx|go-http|java/|"
    r"headless|lighthouse|facebookexternalhit|^whatsapp", re.I)


def is_bot():
    """Crawlers, link-preview fetchers and scripts: they still get every page and
    redirect, but aren't counted — the funnel and click numbers are what the owner
    quotes to advertisers, so they must be people."""
    ua = request.headers.get("User-Agent") or ""
    return not ua or bool(_BOT_UA_RE.search(ua))


def track(name, owner_uid=None):
    """No-PII daily funnel counters. Skipped for admins, for bots (is_bot), and for
    the registry owner viewing their own registry (so self-visits don't inflate funnels)."""
    if session.get("admin") or is_bot():
        return
    if owner_uid is not None and session.get("uid") == owner_uid:
        return
    day = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d")
    db = get_db()
    with ob_db.write_txn(db):
        db.execute(
            "INSERT INTO funnel_events (day, name, n) VALUES (?, ?, 1)"
            " ON CONFLICT(day, name) DO UPDATE SET n = n + 1", (day, name))


def _is_a_visit():
    """Does this opening of a registry count in the couple's "Seen 12 times"? Not a program that fetches the page (WhatsApp does, for
    its picture, before anybody has the message), nor us, nor a guest who comes back to it from a gift, the basket, an order or a question."""
    if session.get("admin") or is_bot():
        return False
    return not (ob_security.same_origin_referrer() or "").startswith(("/r/", "/g/", "/b/", "/q/", "/concierge/"))


def _maybe_track_first_gifts(db, registry_id, added=1):
    """Fire the `first_gifts` funnel event the moment a registry reaches 5
    usable items — SPEC_V3 "Privacy / SEO" funnel counters list. Cheap COUNT
    each call; fine at this scale (idempotent day+name PK on funnel_events,
    but we still only want to fire once per registry: only when these `added`
    items took it from under 5 to 5 or more. Before 2026-12-22 it fired at
    exactly 5, so eight picks or a collection added at once never counted)."""
    n = db.execute("SELECT COUNT(*) FROM registry_items WHERE registry_id=? AND archived=0",
                   (registry_id,)).fetchone()[0]
    if n >= 5 > n - added:
        track("first_gifts")


def _log_claim_event(db, claim_id, event, actor, note=""):
    db.execute(
        "INSERT INTO claim_events (claim_id, event, actor, note) VALUES (?,?,?,?)",
        (claim_id, event, actor, note))


def _canonical_and_alts():
    """canonical_url + alt_urls (en/he) for the current GET request. Filter/
    search params are dropped on purpose (SPEC_V3 "Privacy / SEO": don't index
    search-result/filter combinations); only the `lang=he` variant survives."""
    if request.method != "GET":
        return None, {}
    canonical = ext_url_path(request.path, {}, "he" if current_lang() == "he" else None)
    alts = {"en": ext_url_path(request.path, {}, None),
            "he": ext_url_path(request.path, {}, "he")}
    return canonical, alts


def ext_url_path(path, args, lang_code):
    q = dict(args)
    if lang_code:
        q["lang"] = lang_code
    qs = urlencode(q)
    full = (BASE_URL or request.host_url.rstrip("/")) + path
    return full + (("?" + qs) if qs else "")


# Hebrew one-letter prefixes (ב/מ/ל/ה/ו/כ/ש, up to two) take a maqaf before a Latin word or a
# number: "ב-KSP", "מ-Machsanei Chashmal" — but "במחסני חשמל" when the store name is Hebrew.
_HE_PREFIX_BEFORE_LATIN = re.compile(r"(?<![\w-])([ובלמהכש]{1,2})(?=[A-Za-z0-9])")


def tf(key, lang, **kw):
    """Translated string with values filled in (the `tf` Jinja global)."""
    s = (t_count(key, kw["n"], lang) if isinstance(kw.get("n"), int) else _t(key, lang)).format(**kw)
    return _HE_PREFIX_BEFORE_LATIN.sub(r"\1-", s) if lang == "he" else s


def amazon_associate_active():
    """True when an active affiliate rule targets an Amazon host (so the
    Associates disclosure sentence must be shown). Cached per request."""
    if not hasattr(g, "_amazon_assoc"):
        g._amazon_assoc = bool(get_db().execute(
            "SELECT 1 FROM affiliate_rules WHERE active=1 AND host LIKE '%amazon%' LIMIT 1").fetchone())
    return g._amazon_assoc


COUPLE_MENU = {   # the couple's five places, each with its icon and its pages: (the page's name, endpoint)
    "home": ("home", (("home", "dashboard"), ("asks", "registry_questions"))),
    "gifts": ("gift", (("mine", "items_manage"), ("left", "registry_left"), ("keilim", "home_keilim"), ("papers", "home_receipts"))),
    "thanks": ("check", (("thanks", "dashboard_thanks"),)),
    "share": ("link", (("send", "registry_share"), ("paper", "paper_list"), ("insert", "dashboard_print"))),
    "settings": ("gear", (("details", "registry_edit"), ("people", "registry_people"), ("account", "account")))}
COUPLE_PAGES = {ep: (place, key) for place, (_i, pages) in COUPLE_MENU.items() for key, ep in pages}
COUPLE_PAGES.update({ep: COUPLE_PAGES[at] for ep, at in dict(   # pages opened from one of those
    item_edit="items_manage", item_swap="items_manage", items_starter="items_manage", items_paste="items_manage",
    quick_add="items_manage", registry_check="items_manage", gift_told="items_manage", left_order="registry_left").items()})


def couple_menu():
    """The couple's own menu, in place of the shop's, on the pages where they run their registry: [dict(label, icon, url, n,
    on, pages)], `pages` being the row under the place they're in. `n` = how many things wait for them there. Empty on
    every other page, or without a registry."""
    here = COUPLE_PAGES.get(request.endpoint or "")
    reg = user_registry() if here else None
    if not reg:
        return []
    lang, db = current_lang(), get_db()
    n = lambda sql: db.execute(sql, (reg["id"],)).fetchone()[0]  # noqa: E731
    asked = n("SELECT COUNT(*) FROM questions WHERE registry_id=?")
    waiting = dict(
        home=n("SELECT COUNT(*) FROM claims WHERE registry_id=? AND status='reported'") + len(holds_in_doubt(db, reg)) + len(changed_gifts(db, reg))
        + n("SELECT COUNT(*) FROM link_asks WHERE registry_id=? AND created_at >= datetime('now', '-%d days')" % LOOKING_DAYS),
        thanks=notes_to_write(db, reg["id"]),
        asks=n("SELECT COUNT(*) FROM questions WHERE registry_id=? AND answer=''"))
    out = []
    for place, (icon, pages) in COUPLE_MENU.items():
        on = here[0] == place
        rows = [dict(label=_t("cmenu_" + key, lang), url=url_for(ep), n=waiting.get(key, 0) if key == "asks" else 0,
                     on=on and key == here[1])
                for key, ep in pages if key != "asks" or asked or here[1] == "asks"]   # until a guest asks, there's nothing there
        out.append(dict(label=_t("cmenu_" + place, lang), icon=icon, url=url_for(pages[0][1]), on=on,
                        n=waiting.get(place, 0) + (waiting["asks"] if place == "home" else 0),
                        pages=rows if on and len(rows) > 1 else []))
    return out


ADMIN_MENU = (   # the admin side's five places, each with its icon and its pages: (the page's name, endpoint)
    ("today", "Today", "home", (("Today", "admin_home"),)),
    ("orders", "Orders", "gift", (("Orders", "admin_concierge"),)),
    ("inbox", "Messages", "link", (("Messages", "admin_messages"), ("Asked for", "admin_requests"))),
    ("shop", "Shop", "search", (("Catalog", "admin_catalog"), ("Prices", "admin_prices"), ("Store links", "admin_links"),
                                ("Affiliates", "admin_affiliates"), ("Ads", "admin_ads"))),
    ("more", "More", "gear", (("Money", "admin_money"), ("Numbers", "admin_insights"), ("Your links", "admin_sources"), ("People", "admin_people"), ("Setup", "admin_setup"), ("Emails", "admin_outbox"),
                              ("Your password", "admin_password"))))
ADMIN_PAGES = dict(admin_concierge_detail="admin_concierge", admin_catalog_edit="admin_catalog", admin_catalog_import="admin_catalog", admin_mail_preview="admin_outbox",
                   admin_mail_preview_kind="admin_outbox")


def admin_waiting(db):
    """How many things wait for someone, by place of ADMIN_MENU."""
    n = lambda sql: db.execute(sql).fetchone()[0]  # noqa: E731
    return dict(orders=concierge_todo_count(db), inbox=n("SELECT COUNT(*) FROM messages WHERE resolved=0")
                + n("SELECT COUNT(*) FROM product_requests WHERE status='new'"))


def admin_menu():
    """The admin side's menu, in the shape of couple_menu(). A helper sees only what they can open. Empty elsewhere."""
    ep = request.endpoint or ""
    row = current_admin() if ep.startswith("admin_") and ep not in ("admin_login", "admin_join") else None
    if row is None:
        return []
    here, waiting, out = ADMIN_PAGES.get(ep, ep), admin_waiting(get_db()), []
    for key, label, icon, pages in ADMIN_MENU:
        pages = [p for p in pages if row["role"] == "owner" or p[1] in HELPER_PAGES]
        if not pages:
            continue
        on = any(e == here for _l, e in pages)
        out.append(dict(label=label if len(pages) > 1 or key != "more" else "Password", icon=icon, on=on, n=waiting.get(key, 0),
                        url=url_for(pages[0][1], todo=1 if key == "orders" and waiting["orders"] else None), pages=[dict(label=lb, url=url_for(e), n=0, on=e == here)
                                                         for lb, e in pages] if on and len(pages) > 1 else []))
    return out


def reg_bar():
    """For a couple looking through the shop, or adding their very first gift on the dashboard: how many gifts are on
    their registry. None = no bar."""
    ep = request.endpoint or ""
    reg = user_registry() if ep == "dashboard" or ep in PICK_PAGES - {"index"} else None
    if not reg:
        return None
    n = get_db().execute("SELECT COUNT(*) FROM registry_items WHERE registry_id=? AND archived=0", (reg["id"],)).fetchone()[0]
    return None if n and ep == "dashboard" else n


@app.context_processor
def inject_globals():
    lang = current_lang()
    canonical_url, alt_urls = _canonical_and_alts()
    ep = request.endpoint or ""
    g.page_rid = None   # (a page being drawn writes nothing any more)
    mine = user_registry()
    filtered = any(k != "lang" for k in request.args)  # ?q=/?cat= result pages
    default_noindex = (ep.startswith("admin") or ep in NOINDEX_ENDPOINTS
                       or request.path.startswith(PRIVATE_PATHS) or filtered)
    return dict(
        brand=BRAND,
        picks=pick_ids() or [],
        pick_bar=ep in PICK_PAGES and pick_ids() is not None,
        lang=lang,
        rtl=(lang == "he"),
        t=lambda key: _t(key, lang),
        tf=lambda key, **kw: tf(key, lang, **kw),
        stay_days=STAY_DAYS,
        registry_share_url=registry_share_url,
        pick=lambda row, field: pick(row, field, lang),
        pick_he=lambda row, field: pick(row, field, "he"),   # what app.js keeps for the Hebrew pages
        city_name=lambda city: ob_packet.city_shown(city, lang),
        cat_label=lambda slug: cat_label(slug, lang),
        categories=CATEGORIES,
        event_types=EVENT_TYPES,
        usd=usd,
        fmt_money=lambda minor, cur: ob_money.fmt_minor(minor, cur, lang),
        fmt_hdate=lambda iso: ob_hebcal.format_hebrew(iso, lang),
        estimate_label=lambda price_nis: estimate_label(price_nis, lang),
        rates_date=ob_money.RATES_DATE,
        display_currency=(session.get("cur") or getattr(g, "display_currency", None)
                          or ("USD" if "USD" in ob_money.CURRENCIES else "ILS")),
        currencies=ob_money.CURRENCIES,
        csrf_token=page_token(mine),
        user=current_user(),
        my_registry=mine,
        my_registries=user_registries(),
        couple_menu=couple_menu, admin_menu=admin_menu, admin_owner=admin_owner,
        reg_bar=reg_bar,
        site_ad=get_db().execute(
            "SELECT * FROM ads WHERE active=1 ORDER BY RANDOM() LIMIT 1").fetchone(),
        whatsapp_contact=CONTACT_WHATSAPP,
        site_verify=SITE_VERIFY,
        now_year=datetime.now().year,
        classify_pay_url=ob_security.classify_pay_url,
        il_banks=ob_security.IL_BANKS,
        form_key=secrets.token_urlsafe(16),
        gift_routes=lambda item: item_routes(item, reg_pay_links_for_item(item)), reg_cash_ok=reg_cash_ok,
        paypal_base=paypal_base, pay_url=pay_url, paypal_currencies=PAYPAL_CURRENCIES, concierge_on=CONCIERGE_ON, t_en=lambda k: _t(k, "en"), t_he=lambda k: _t(k, "he"),
        item_url=item_url,
        gift_category_url=gift_category_url,
        gift_type_url=gift_type_url,
        deliver_from_line=deliver_from_line,
        go_url=go_url,
        go_attrs=go_attrs,
        amazon_associate=amazon_associate_active(),
        ext_url=ext_url,
        estimate_note=lambda: estimate_note(lang),
        gpick=lambda obj, field: ob_guides.pick(obj, field, lang),
        all_collections=ob_collections.COLLECTIONS,
        first_sentence=ob_collections.first_sentence,
        guide_cta=guide_cta,
        gift_status=gift_status,
        basket_ok=basket_ok,
        cover_of=ob_covers.cover_of,
        has_cover_band=ob_covers.has_band,
        all_covers=ob_covers.COVERS,
        basket_max=BASKET_MAX,
        illustration_for=illustration_for,
        option_count=option_count,
        preconnect_links=preconnect_links,
        compare_name=compare_name,
        compare_url=compare_url,
        fmt_date=lambda iso: fmt_date(iso, lang),
        canonical_url=canonical_url,
        alt_urls=alt_urls,
        noindex=default_noindex,
    )


def reg_pay_links_for_item(item):
    """gift_routes(item) needs the owning registry's pay links; item rows
    (registry_items / claims joins) don't carry them, so look the registry
    up. Cheap: one indexed lookup, only called from templates that already
    have `pay_links` in scope most of the time — kept for the documented
    Jinja `gift_routes()` contract in PROJECT_KNOWLEDGE.md."""
    if "registry_id" not in item.keys():
        return []
    reg = get_db().execute("SELECT * FROM registries WHERE id=?", (item["registry_id"],)).fetchone()
    return (reg_pay_links(reg) or reg_cash_ok(reg)) if reg else []


# ---------------------------------------------------------------- public pages
def featured_items(db, limit=8):
    """Featured catalog items for promotional placement. Items flagged out of
    stock at the last check sort last so the default strip prefers things a
    guest can actually order today (the badge still shows if one is included)."""
    return db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND featured=1"
        " ORDER BY (availability='unavailable'), (url=''), sort LIMIT ?", (limit,)).fetchall()


# The one canonical sample registry (review 2026-09-15). Built from the live
# catalog so it stays in step with real prices/links, with synthetic gift
# states so visitors can see Reserved / Reported / Received and a multi-qty
# card. Never a real couple, never a real payment destination — the sample
# has no pay links and its buttons are inert (`is_sample`).
_SAMPLE_STATES = [  # (qty_wanted, reserved, reported, received)
    (1, 0, 0, 0), (2, 1, 0, 0), (1, 0, 0, 1), (1, 0, 1, 0), (1, 0, 0, 0), (1, 1, 0, 0),
    (1, 0, 0, 0), (1, 0, 0, 0), (1, 0, 0, 1), (1, 0, 0, 0), (2, 0, 0, 0), (1, 1, 0, 0),
    (1, 0, 0, 0), (1, 0, 0, 0), (1, 0, 0, 0), (1, 0, 0, 1),
]  # ten weeks out most of a real list is still open


def _sample_date():
    """The sample couple's wedding: a Tuesday about ten weeks out (never Yom Tov or Chol
    Hamoed), so the sample shows a date with its Hebrew date and never goes stale."""
    d = date.today() + timedelta(days=70)
    d += timedelta(days=(1 - d.weekday()) % 7)
    while ob_hebcal.day_note(d):
        d += timedelta(days=7)
    return d.isoformat()


def sample_registry(db, limit=16):
    """The featured strip's items first, then two linked, orderable items from each category,
    so the sample reads like a real first-apartment list rather than a handful of cards."""
    lang = current_lang()
    items, breakdown = [], {}
    picks = list(featured_items(db, limit=min(limit, 8)))
    seen, per_cat = {c["id"] for c in picks}, {}
    for c in db.execute("SELECT * FROM catalog_items WHERE active=1 AND url != ''"
                        " AND COALESCE(availability, '') != 'unavailable' ORDER BY category, sort"):
        if len(picks) >= limit:
            break
        if c["id"] not in seen and per_cat.get(c["category"], 0) < 2:
            picks.append(c)
            per_cat[c["category"]] = per_cat.get(c["category"], 0) + 1
    # one big-ticket appliance is open to chip-in, about 60% given by four (synthetic) guests
    big = db.execute("SELECT * FROM catalog_items WHERE active=1 AND category='appliances' AND price_nis >= 1500"
                     " AND url != '' AND COALESCE(availability, '') != 'unavailable' ORDER BY price_nis, id").fetchone()
    if big and big["id"] not in {c["id"] for c in picks}:
        if len(picks) >= limit:
            picks.pop()
        picks.insert(min(len(picks), len(featured_items(db, limit=min(limit, 8)))), big)
    chip_cid = big["id"] if big else None
    for i, c in enumerate(picks):
        qty, res, rep, rec = _SAMPLE_STATES[i % len(_SAMPLE_STATES)]
        row = dict(c)
        row.update(id=-(i + 1), registry_id=0, catalog_id=c["id"], qty_wanted=qty,
                   priority=1 if i == 0 else 0, archived=0, note="", note_he="", clicks=0)
        items.append(row)
        if c["id"] == chip_cid:
            row.update(qty_wanted=1, chip_in=1)
            shares = [round(row["price_nis"] * f) for f in (0.25, 0.15, 0.1, 0.1)]
            b = _blank_breakdown()
            b.update(chip_minor=sum(shares) * 100, chip_count=len(shares),
                     chip_received_minor=(shares[0] + shares[1]) * 100,
                     chip_reported_minor=shares[2] * 100, chip_reserved_minor=shares[3] * 100)
            breakdown[row["id"]] = b
        elif res or rep or rec:
            breakdown[row["id"]] = dict(reserved=res, reported=rep, received=rec,
                                        committed=res + rep + rec)
    reg = dict(id=0, slug="sample", cover="rimonim", own_order=0, title=_t("sample_reg_title", "en"),
               title_he=_t("sample_reg_title", "he"), couple_names=_t("sample_reg_couple", "en"),
               couple_names_he=_t("sample_reg_couple", "he"), event_type="wedding",
               event_date=_sample_date(), city=_t("sample_reg_city", lang), message=_t("sample_reg_message", "en"),
               message_he=_t("sample_reg_message", "he"), visibility="public",
               display_currency="ILS", delivery_note="", delivery_note_he="",
               paypal_url="", stripe_url="", bit_url="", views=0, user_id=0, closed_at=None)
    return reg, items, breakdown


# The homepage floor plan: each sample gift pinned where it lives in the apartment (x, y in the
# drawing's 620x470 viewBox), with a synthetic state like the /sample fixture's. Owner, 2026-10-26:
# the meicham is in the kitchen, leichter on the dining-room sideboard, challah board at the head
# of the table; 2026-10-27: the slow cooker on the kitchen counter, not by the door. `origin` n -> plan_from_<n> ("from London" ...), None for an open gift.
PLAN_PINS = (
    ("shabbos-urn-meicham", 563, 112, "received", 1),
    ("shabbos-hot-plate-platta", 563, 168, "open", None),
    ("stand-mixer", 376, 57, "reserved", 3),
    ("shabbos-candlesticks", 284, 49, "received", 2),
    ("challah-board-knife", 98, 130, "open", None),
    ("slow-cooker-for-cholent", 526, 57, "reported", 4),  # on the counter beside the hob
    ("towel-set", 68, 338, "received", 5),
    ("sheet-sets-x2", 497, 352, "reserved", 4),
)


def plan_pins(db):
    pins = []
    for key, x, y, state, origin in PLAN_PINS:
        row = db.execute("SELECT * FROM catalog_items WHERE seed_key=? AND active=1", (key,)).fetchone()
        if row:
            pins.append(dict(item=row, x=f"{x / 620 * 100:.1f}%", y=f"{y / 470 * 100:.1f}%",
                             state=state, origin=f"plan_from_{origin}" if origin else None))
    return pins


WANTED_MIN = 3        # this many different couples and buyers before a gift moves up: one family can't push it there
WANTED_DAYS = 365


def most_wanted_items(db, limit=12):
    """The homepage's "Most-wanted gifts": what couples put on their registries and guests really give, the past year.
    Each registry with the gift counts once; each registry it was given on, and each buyer who had us send it without a
    registry, counts twice. Gifts with too little behind them keep the hand-picked order (featured, starter pack), after
    the ones that earned a place. One of each option group, so a row isn't four urns."""
    since = f"-{WANTED_DAYS} days"
    seen, score = {}, {}
    for sql, points in (
            ("SELECT DISTINCT catalog_id, 'r' || registry_id FROM registry_items WHERE catalog_id IS NOT NULL AND archived=0"
             " AND created_at >= datetime('now', ?)", 1),
            ("SELECT DISTINCT i.catalog_id, 'r' || c.registry_id FROM claims c JOIN registry_items i ON i.id=c.item_id"
             " WHERE i.catalog_id IS NOT NULL AND c.kind='item' AND c.status IN ('reported', 'received')"
             " AND c.created_at >= datetime('now', ?)", 2),
            ("SELECT DISTINCT catalog_id, 'g' || LOWER(guest_email) FROM concierge_requests WHERE catalog_id IS NOT NULL"
             " AND registry_id IS NULL AND status IN ('paid', 'ordered', 'delivered') AND created_at >= datetime('now', ?)", 2)):
        for cid, who in db.execute(sql, (since,)).fetchall():
            seen.setdefault(cid, set()).add(who)
            score[cid] = score.get(cid, 0) + points
    rows = db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND image != '' AND url != '' AND COALESCE(availability, '') != 'unavailable'"
        " ORDER BY featured DESC, (COALESCE(starter_group, '') != '') DESC, sort").fetchall()
    earned = {cid: n for cid, n in score.items() if len(seen[cid]) >= WANTED_MIN}
    picks, groups = [], set()
    for r in sorted(rows, key=lambda r: -earned.get(r["id"], 0)):   # a stable sort: the rest stay as they were
        if r["option_group"] and r["option_group"] in groups:
            continue
        groups.add(r["option_group"])
        picks.append(r)
        if len(picks) == limit:
            break
    return picks


@app.route("/")
def index():
    db = get_db()
    rooms = [{"slug": slug} for slug in CATEGORIES if db.execute(
        "SELECT 1 FROM catalog_items WHERE active=1 AND category=? LIMIT 1", (slug,)).fetchone()]
    # 2026-11-30 redesign: the hero is a table of real catalog products (store pictures, no people), each tagged
    # with its name and price; then the stores behind the catalog.
    hero = [r for k in HERO_KEYS for r in [db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND seed_key=? AND image != ''", (k,)).fetchone()] if r]
    if len(hero) < 4:
        have = {r["id"] for r in hero}
        hero += [r for r in db.execute(
            "SELECT * FROM catalog_items WHERE active=1 AND image != '' AND COALESCE(availability, '') != 'unavailable'"
            " ORDER BY featured DESC, sort LIMIT 12").fetchall() if r["id"] not in have][:4 - len(hero)]
    stores = [r["store"] for r in db.execute(
        "SELECT store, COUNT(*) AS n FROM catalog_items WHERE active=1 AND url != '' AND store != ''"
        " GROUP BY store ORDER BY n DESC, store LIMIT 8").fetchall()]
    # store-style rows (2026-11-30, after The Knot's registry store): a most-wanted carousel, a picture per room,
    # brands with one of their products. Only items a guest can buy today, with a store picture.
    buyable = "active=1 AND image != '' AND url != '' AND COALESCE(availability, '') != 'unavailable'"
    most_wanted = most_wanted_items(db)
    big = db.execute("SELECT * FROM catalog_items WHERE " + buyable + " AND seed_key LIKE 'fridge-%' AND price_nis >= 2000"
                     " ORDER BY featured DESC, sort LIMIT 1").fetchone()   # the picture of guests sharing a big gift
    room_pics = {}
    for r in rooms:
        row = db.execute("SELECT * FROM catalog_items WHERE " + buyable + " AND category=?"
                         " ORDER BY featured DESC, (COALESCE(starter_group, '') != '') DESC, sort LIMIT 1",
                         (r["slug"],)).fetchone()
        if row:
            room_pics[r["slug"]] = row
    brand_tiles = []
    for b in db.execute("SELECT brand, COUNT(*) AS n FROM catalog_items WHERE " + buyable + " AND brand != ''"
                        " GROUP BY brand HAVING n >= 2 ORDER BY (brand = 'Universe') DESC, n DESC, brand LIMIT 8"):
        pic = db.execute("SELECT * FROM catalog_items WHERE " + buyable + " AND brand=? ORDER BY featured DESC, sort"
                         " LIMIT 1", (b["brand"],)).fetchone()
        brand_tiles.append({"brand": b["brand"], "n": b["n"], "item": pic})
    reg = user_registry()
    have = {r["catalog_id"] for r in db.execute(
        "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
        (reg["id"],))} if reg else set()
    return render_template("index.html", rooms=rooms, hero_items=hero, hero_stores=stores,
                           most_wanted=most_wanted, big=big, room_pics=room_pics, have=have, has_reg=bool(reg),
                           brand_tiles=brand_tiles, season_bands=season_bands(db))


HERO_KEYS = ("shabbos-candlesticks", "shabbos-urn-universe-nr713-13l", "stand-mixer-kenwood-kmix-kmx753",
             "towel-set")  # homepage table, in this order; missing ones are filled from featured items


@app.route("/sample")
def sample():
    """Read-only sample registry: the public registry template rendered on the
    synthetic fixture. No claims can be made here (no dialogs, no POST routes
    for slug 'sample'); `is_sample` disables every button."""
    db = get_db()
    reg, items, breakdown = sample_registry(db)
    total = sum(i["qty_wanted"] for i in items)
    done = sum(min(breakdown.get(i["id"], {}).get("committed", 0), i["qty_wanted"]) for i in items)
    return render_template("registry.html", reg=reg, items=items, claimed={},
                           breakdown=breakdown, total=total, done=done, bought_item=None,
                           pay_links=[], days_to_go=None, is_owner=False, is_preview=False,
                           is_sample=True, price_bands=CATALOG_PRICE_BANDS, reg_find_min=REG_FIND_MIN,
                           room_fills=room_fills_for(items, {k: v["committed"] for k, v in breakdown.items()}))


@app.route("/lang/<code>")
def set_lang(code):
    back = ob_security.same_origin_referrer() or url_for("index")
    if code in ("en", "he"):
        session["lang"] = code
        # a page reached as ?lang=he (Hebrew share links, hreflang URLs, Hebrew searches) would
        # switch straight back to Hebrew on return — so the button seemed to do nothing
        parts = urlsplit(back)
        query = parse_qsl(parts.query, keep_blank_values=True)
        if any(k == "lang" for k, _ in query):
            back = urlunsplit(("", "", parts.path,
                               urlencode([(k, code if k == "lang" else v) for k, v in query]), ""))
    return redirect(back)


@app.route("/currency", defaults={"code": None})
@app.route("/currency/<code>")
def set_currency(code):
    code = (code or request.args.get("code") or "").upper()
    if code in ob_money.CURRENCIES:
        session["cur"] = code
    return redirect(ob_security.same_origin_referrer() or url_for("index"))


@app.route("/how-it-works")
def how():
    return render_template("how.html")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/terms")
def terms():
    return render_template("terms.html", terms_updated=i18n_mod.TERMS_UPDATED,
                           terms_reviewed=i18n_mod.TERMS_REVIEWED, concierge_on=CONCIERGE_ON)


@app.route("/accessibility")
def accessibility():
    """Accessibility statement (IS 5568 / WCAG 2.0 AA). The named contact is free text from the
    environment, shown as is (Jinja escapes it)."""
    contact = (os.environ.get("OB_ACCESSIBILITY_CONTACT") or "").strip()[:300]
    return render_template("accessibility.html", a11y_updated=i18n_mod.ACCESSIBILITY_UPDATED,
                           a11y_contact=contact)


# ---------------------------------------------------------------- gift ideas by budget
IDEAS_BANDS = {"under-200": "under200", "200-500": "200_500", "500-1500": "500_1500", "1500-plus": "1500plus"}


def _band_items(db, key):
    """Active catalog items in one CATALOG_PRICE_BANDS band, featured first, then cheapest; out of stock last."""
    lo, hi = CATALOG_PRICE_BANDS[key]
    sql, params = "SELECT * FROM catalog_items WHERE active=1 AND price_nis >= ?", [lo]
    if hi is not None:
        sql += " AND price_nis < ?"
        params.append(hi)
    return db.execute(sql + " ORDER BY COALESCE(availability, '') = 'unavailable', featured DESC, price_nis, sort", params).fetchall()


BAND_SHELF = 8   # gifts of a category on a budget's page; the catalog has them all


def _band_shelf(rows, cat):
    """BAND_SHELF of a category's gifts in one budget, cheapest first: some of each type (ob_types), from the middle of its
    prices, so that a budget of 200 isn't a page of ₪15 gifts. With a picture and in stock where possible. All of them when few."""
    if len(rows) <= BAND_SHELF:
        return rows
    seen = [r for r in rows if r["image"] and r["availability"] != "unavailable"]
    kinds = [sorted(its, key=lambda r: r["price_nis"]) for _s, its in ob_types.by_type(seen if len(seen) >= BAND_SHELF else rows, cat)]
    take = [0] * len(kinds)
    for _ in range(BAND_SHELF):   # one of each type first, then more of the ones with the most to choose from
        i = max(range(len(kinds)), key=lambda i: (not take[i], len(kinds[i]) / (take[i] + 1)))
        take[i] += 1
    return sorted((its[len(its) * (2 * j + 1) // (2 * n)] for its, n in zip(kinds, take) for j in range(n)), key=lambda r: r["price_nis"])


@app.route("/gift-ideas", defaults={"band": None})
@app.route("/gift-ideas/<band>")
def gift_ideas(band):
    """Gift ideas: public, indexable landing pages built from the catalog. The index
    is the one place to start from: a budget, a ready set, a season or a room; a band page has a shelf of each
    category (_band_shelf), with the catalog's own cards (so a couple can add from here too), and leads to the rest."""
    if band is not None and band not in IDEAS_BANDS:
        abort(404)
    db = get_db()
    key = IDEAS_BANDS.get(band)
    bands = []
    for slug, k in IDEAS_BANDS.items():
        items = _band_items(db, k)
        bands.append(dict(slug=slug, key=k, n=len(items)))
    groups, have = [], set()
    reg = user_registry()
    if key:
        items = _band_items(db, key)
        groups = [(cat, [i for i in items if i["category"] == cat]) for cat in CATEGORIES]
        groups = [(cat, _band_shelf(its, cat), len(its)) for cat, its in groups if its]
    if reg:
        have = {r["catalog_id"] for r in db.execute(
            "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
            (reg["id"],))}
    return render_template("gift_ideas.html", band=key, bands=bands, groups=groups, cards=[] if key else collection_cards(db),
                           sets=[] if key or not CONCIERGE_ON else gift_sets(db)[:3],
                           have=have, has_reg=bool(reg), cat_links=GIFT_CATS)


# ---------------------------------------------------------------- category landing pages
# Indexable /gifts/<slug>, one per i18n.CATEGORIES entry (the filtered /catalog?cat= view stays noindex).
GIFT_CATS = {  # URL slug -> internal category slug
    "kitchen": "kitchen",
    "appliances": "appliances",
    "shabbos-table": "dining",
    "bedding-and-bath": "bedding",
    "judaica": "judaica",
    "home-essentials": "home",
    "baby-and-bris": "baby",
}
GIFT_CAT_SLUG = {v: k for k, v in GIFT_CATS.items()}


def gift_category_url(cat):
    """Path of a category's landing page (Jinja global); falls back to the catalog filter."""
    slug = GIFT_CAT_SLUG.get(cat)
    return url_for("gift_category", cat_slug=slug) if slug else url_for("catalog_page", cat=cat)


SHELF = 4   # gifts of a type on its category's page; the type's own page has them all


def _shelf(rows):
    """SHELF of a type's gifts, from the cheapest to the dearest, with a picture where possible. All of them when few."""
    if len(rows) <= SHELF:
        return rows
    seen = [r for r in rows if r["image"] and r["availability"] != "unavailable"]
    seen = seen if len(seen) >= SHELF else rows
    return [seen[i * (len(seen) - 1) // (SHELF - 1)] for i in range(SHELF)]


def _shop_have():
    """(catalog ids on the couple's own registry, do they have one) for the "+" on the shop's cards."""
    reg = user_registry()
    if not reg:
        return set(), False
    return {r["catalog_id"] for r in get_db().execute(
        "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
        (reg["id"],))}, True


def _cat_rows(db, cat):
    return db.execute("SELECT * FROM catalog_items WHERE active=1 AND category=?"
                      " ORDER BY COALESCE(availability, '') = 'unavailable', price_nis, sort, id", (cat,)).fetchall()


@app.route("/gifts/<cat_slug>")
def gift_category(cat_slug):
    """One category: a shelf of each type of thing in it (ob_types), linking to the type's own page."""
    cat = GIFT_CATS.get(cat_slug)
    if not cat:
        abort(404)
    db = get_db()
    rows = _cat_rows(db, cat)
    types = [dict(slug=slug, name=ob_types.name(cat, slug, current_lang()), n=len(its),
                  shelf=its if slug == ob_types.MORE else _shelf(its), more=slug != ob_types.MORE and len(its) > SHELF)
             for slug, its in ob_types.by_type(rows, cat)]
    have, has_reg = _shop_have()
    return render_template("gift_category.html", cat=cat, cat_slug=cat_slug, types=types, items=rows,
                           have=have, has_reg=has_reg, cat_links=GIFT_CATS,
                           cmp_groups=[(s, r) for s, r in compare_groups(db).items() if compare_cat(r) == cat],
                           guide_obj=ob_guides.BY_SLUG.get(ITEM_GUIDES.get(cat, "")))


@app.route("/gifts/<cat_slug>/<type_slug>")
def gift_type(cat_slug, type_slug):
    """Every gift of one type, cheapest first; what no store had at the last check comes last."""
    cat = GIFT_CATS.get(cat_slug)
    if not cat or (cat, type_slug) not in ob_types.NAMES or type_slug == ob_types.MORE:
        abort(404)
    db = get_db()
    found = ob_types.by_type(_cat_rows(db, cat), cat)
    items = dict(found).get(type_slug)
    if not items:
        abort(404)
    lang = current_lang()
    have, has_reg = _shop_have()
    groups = {r["option_group"] for r in items}
    return render_template("gift_type.html", cat=cat, cat_slug=cat_slug, type_slug=type_slug, items=items,
                           name=ob_types.name(cat, type_slug, lang), have=have, has_reg=has_reg,
                           others=[(s, ob_types.name(cat, s, lang)) for s, _its in found if s != ob_types.MORE],
                           cmp_groups=[(s, r) for s, r in compare_groups(db).items() if s in groups])


def gift_types(db):
    """[(category's address, type)] of every type page there is today (sitemap, the exported preview)."""
    return [(slug, kind) for slug, cat in GIFT_CATS.items() for kind, _its in ob_types.by_type(_cat_rows(db, cat), cat)
            if kind != ob_types.MORE]


def gift_type_url(item):
    """(address, name) of the page with the same type of gift as this one; None when it has no type. Jinja global."""
    slug = ob_types.type_of(item)
    if slug == ob_types.MORE or item["category"] not in GIFT_CAT_SLUG:
        return None
    return (url_for("gift_type", cat_slug=GIFT_CAT_SLUG[item["category"]], type_slug=slug),
            ob_types.name(item["category"], slug, current_lang()))


@app.route("/guides")
def guides():
    topics = []
    for topic, rows in ob_guides.by_topic():
        cards = compare_cards(get_db(), ob_guides.GUIDE_COMPARE.get(rows[0]["slug"]) or ()) if rows else []
        topics.append(dict(key=topic, guides=rows, pics=[c["cheapest"] for c in cards if c["cheapest"]["image"]][:3]))
    return render_template("guides.html", topics=[t for t in topics if t["guides"]])


@app.route("/guides/<slug>")
def guide(slug):
    g = ob_guides.BY_SLUG.get(slug)
    if not g:
        abort(404)
    others = [x for x in ob_guides.GUIDES if x["slug"] != slug][:3]
    cmp_cards = compare_cards(get_db(), ob_guides.GUIDE_COMPARE.get(slug, ()))
    return render_template("guide.html", guide=g, others=others, cmp_cards=cmp_cards)


# ---------------------------------------------------------------- seasonal collections (2026-12-08)
def _collection_card(db_rows, coll, occ=None):
    """Index/homepage data for one collection: its items, count, up to `pics` store pictures (buyable first)."""
    items = ob_collections.resolve(coll, db_rows)
    pics = [r for r in items if r["image"]][:4]
    return {"c": coll, "items": items, "n": len(items), "pics": pics, "occ": occ}


def season_bands(db):
    """Homepage "Coming up" data: one card per in-season collection (soonest Yom Tov first); [] when none."""
    seas = ob_collections.seasonal()
    if not seas:
        return []
    rows = ob_collections.active_rows(db)
    out = []
    for coll, occ in seas:
        card = _collection_card(rows, coll, occ)
        if len(card["pics"]) >= 1:
            out.append(card)
    return out


@app.route("/collections")
def collections_index():
    """The collections are on the gift ideas page since 2026-12-26."""
    return _moved("gift_ideas", "collections")


def collection_cards(db):
    """The collections for the gift ideas page, the one whose season is coming first."""
    rows, today, cards = ob_collections.active_rows(db), ob_collections.today(), []
    for coll in ob_collections.COLLECTIONS:
        occ = ob_collections.occurrence(coll, today)
        cards.append(dict(_collection_card(rows, coll, occ), coming=bool(occ and occ["in_season"])))
    return sorted(cards, key=lambda c: (not c["coming"], c["occ"]["date"] if c["coming"] else date.max))


@app.route("/collections/<slug>")
def collection_page(slug):
    coll = ob_collections.BY_SLUG.get(slug)
    if not coll:
        abort(404)
    db = get_db()
    items = ob_collections.collection_items(db, coll)
    reg = user_registry()
    have = set()
    if reg:
        have = {r["catalog_id"] for r in db.execute(
            "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
            (reg["id"],))}
    present = {}
    for r in items:
        if r["option_group"]:
            present[r["option_group"]] = present.get(r["option_group"], 0) + 1
    groups = compare_groups(db)
    cmp_groups = [(s, n) for s, n in present.items() if n >= 2 and s in groups]
    occ = ob_collections.occurrence(coll)
    return render_template("collection.html", coll=coll, items=items, have=have, has_reg=bool(reg),
                           cmp_groups=cmp_groups, occ=occ if occ and occ["in_season"] else None)


def _collection_pre_ticked(items, have):
    """Catalog ids ticked by default on /collections/<slug>/pick. Buyable = url + price + not unavailable.
    Per option_group: ONE buyable member (the "standard" tier if there is one, else the cheapest, ties
    by id), and none when a member of that group is already on the registry. Ungrouped: every buyable
    item. Items already on the registry and unavailable ones are never ticked."""
    def buyable(r):
        return bool(r["url"]) and bool(r["price_nis"]) and (r["availability"] or "") != "unavailable"
    ticked, groups = set(), {}
    for r in items:
        if r["id"] in have:
            if r["option_group"]:
                groups.setdefault(r["option_group"], []).append(None)
            continue
        if r["option_group"]:
            groups.setdefault(r["option_group"], []).append(r if buyable(r) else None)
        elif buyable(r):
            ticked.add(r["id"])
    for members in groups.values():
        cands = [m for m in members if m is not None]
        if not cands:
            continue
        std = [m for m in cands if m["tier"] == "standard"]
        ticked.add(min(std or cands, key=lambda m: (m["price_nis"], m["id"]))["id"])
    return ticked


@app.route("/collections/<slug>/pick", methods=["GET", "POST"])
@login_required
def collection_pick(slug):
    """Add several gifts of a collection to the registry in one go (the starter picker's checklist and
    POST rules: skip what is already on the registry, qty 1..99, then back to the registry items page)."""
    coll = ob_collections.BY_SLUG.get(slug)
    if not coll:
        abort(404)
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    items = ob_collections.collection_items(db, coll)
    have = {r["catalog_id"] for r in db.execute(
        "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL", (reg["id"],))}
    if request.method == "POST":
        offered = {r["id"] for r in items}  # only this collection's gifts can be added from here
        added = 0
        with ob_db.write_txn(db):
            for key in list(request.form.keys()):
                if not key.startswith("add_"):
                    continue
                try:
                    cid = int(key[len("add_"):])
                except ValueError:
                    continue
                if cid not in offered or cid in have:
                    continue
                c = db.execute("SELECT * FROM catalog_items WHERE id=? AND active=1", (cid,)).fetchone()
                if not c:
                    continue
                try:
                    qty = max(1, min(int(request.form.get(f"qty_{cid}", 1)), 99))
                except ValueError:
                    qty = 1
                _insert_registry_item_from_catalog(db, reg["id"], c)
                if qty > 1:
                    db.execute("UPDATE registry_items SET qty_wanted=? WHERE registry_id=? AND catalog_id=?",
                              (qty, reg["id"], cid))
                have.add(cid)
                added += 1
            if added:
                _maybe_track_first_gifts(db, reg["id"], added)
        lang = current_lang()
        flash(tf("coll_pick_added", lang, n=added, coll=ob_guides.pick(coll, "title", lang)), "ok")
        return redirect(url_for("items_manage") + "#mine")
    return render_template("collection_pick.html", coll=coll, items=items, have=have,
                           ticked=_collection_pre_ticked(items, have))


def guide_cta(g):
    """(url, i18n key) for the button at the end of a guide."""
    endpoint, key, *kw = ob_guides._CTAS.get(g.get("cta", "start"), ("signup", "cta_start"))
    return url_for(endpoint, **(kw[0] if kw else {})), key


@app.route("/advertise")
def advertise():
    """Inbound ad / partnership page. Deliberately carries no audience numbers
    (nothing to cite yet) — the admin funnel has the real page-view counts."""
    return render_template("advertise.html")


@app.route("/catalog")
def catalog_page():
    """Public catalog — browse everything without an account."""
    db = get_db()
    cat = request.args.get("cat", "")
    q = (request.args.get("q") or "").strip()
    price = request.args.get("price", "")
    kind = request.args.get("kind", "")
    sort = request.args.get("sort", "")
    tier = request.args.get("tier", "")
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    # the filters other than the search words, kept apart so the fallback search below can reuse them
    fsql, fparams = "", []
    if cat in CATEGORIES:
        fsql += " AND category=?"
        fparams.append(cat)
    if price in CATALOG_PRICE_BANDS:
        lo, hi = CATALOG_PRICE_BANDS[price]
        fsql += " AND price_nis >= ?"
        fparams.append(lo)
        if hi is not None:
            fsql += " AND price_nis < ?"
            fparams.append(hi)
    else:
        price = ""
    if kind in ("product", "idea"):
        fsql += " AND kind=?"
        fparams.append(kind)
    else:
        kind = ""
    if tier in ob_db.TIERS:
        fsql += " AND tier=?"
        fparams.append(tier)
    else:
        tier = ""
    sql = "SELECT * FROM catalog_items WHERE active=1"
    params = []
    if q:
        clause, qparams = ob_search.search_clause(q)
        sql += clause
        params += qparams
    sql += fsql
    params += fparams
    order = CATALOG_SORTS.get(sort)
    if order is None:
        sort, order = "", CATALOG_SORTS[""]
    total = db.execute(f"SELECT COUNT(*) FROM ({sql})", params).fetchone()[0]
    pages = max(1, (total + CATALOG_PAGE_SIZE - 1) // CATALOG_PAGE_SIZE)
    page = min(page, pages)
    # a search in the default order puts direct name matches first ("plates" → dinnerware, then hot plates)
    rank, rank_params = ob_search.rank_expr(q) if q and not sort else ("", [])
    items = db.execute(sql + f" ORDER BY {rank + ', ' if rank else ''}{order} LIMIT ? OFFSET ?",
                       params + rank_params + [CATALOG_PAGE_SIZE, (page - 1) * CATALOG_PAGE_SIZE]).fetchall()
    # few word matches: add the paste-list matcher's results, which also know Hebrew prefixes ("והפלטה"),
    # sizes ("sheets 160x200") and transliterations ("meicham"); the other filters still apply
    if q and total < 3 and page == 1:
        pool = db.execute("SELECT * FROM catalog_items WHERE active=1" + fsql, fparams).fetchall()
        by_id = {r["id"]: r for r in pool}
        seen = {it["id"] for it in items}
        extra = [by_id[i] for i in ob_match.ranked(q, pool, limit=CATALOG_PAGE_SIZE) if i not in seen]
        if extra:
            items = list(items) + extra[:CATALOG_PAGE_SIZE - len(items)]
            total, pages = len(items), 1
    have = set()
    reg = user_registry()
    if reg:
        have = {r["catalog_id"] for r in db.execute(
            "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0"
            " AND catalog_id IS NOT NULL", (reg["id"],))}
    filters = dict(cat=cat or None, q=q or None, price=price or None, kind=kind or None,
                   sort=sort or None, tier=tier or None)
    # nothing found because of a filter on top of the search: offer the matches without it
    unfiltered = 0
    if q and not total and (cat or price or kind or tier):
        clause, qparams = ob_search.search_clause(q)
        unfiltered = db.execute("SELECT COUNT(*) FROM catalog_items WHERE active=1" + clause,
                                qparams).fetchone()[0]
    return render_template("catalog.html", items=items, cat=cat, q=q, price=price, kind=kind,
                           tier=tier, tiers=ob_db.TIERS, unfiltered=unfiltered,
                           sort=sort, page=page, pages=pages, total=total, filters=filters,
                           price_bands=CATALOG_PRICE_BANDS, have=have, has_reg=bool(reg))


# ---------------------------------------------------------------- catalog item pages
# One indexable page per active catalog item: /catalog/<slug>. slug = seed_key, or item-<id>
# for admin-added rows that have none. No other route lives under /catalog/.
ITEM_GUIDES = {  # category -> guides.py slug (skipped quietly if the guide is gone)
    "kitchen": "kosher-kitchen-basics",
    "appliances": "appliances-from-abroad-or-buy-in-israel",
    "dining": "shabbos-kitchen-equipment-buying-guide",
    "bedding": "israeli-bed-mattress-and-linen-sizes",
    "judaica": "first-yom-tov-year-in-a-new-home",
    "home": "first-apartment-checklist",
}
ITEM_DESC_MAX = 155


def catalog_slug(row):
    """URL segment of a catalog row: its seed_key, else item-<id>."""
    seed_key = row["seed_key"] if "seed_key" in row.keys() else None
    return seed_key or "item-%d" % row["id"]


def item_url(row):
    """Path of a catalog item's page, or None when `row` isn't (or can't be traced to) a catalog
    row: registry items and sample rows without a seed_key. Jinja global."""
    try:
        keys = row.keys()
        if "name" not in keys or "category" not in keys:
            return None
        seed_key = row["seed_key"] if "seed_key" in keys else None
        if not seed_key and ("registry_id" in keys or not row["id"] or row["id"] <= 0):
            return None
        return url_for("catalog_item", slug=catalog_slug(row))
    except (AttributeError, KeyError, TypeError):
        return None


def _catalog_by_slug(db, slug):
    """The active catalog row a /catalog/<slug> URL names, else None."""
    row = db.execute("SELECT * FROM catalog_items WHERE seed_key=? AND active=1", (slug,)).fetchone()
    if row:
        return row
    m = re.fullmatch(r"item-(\d{1,9})", slug)
    if m:
        return db.execute("SELECT * FROM catalog_items WHERE id=? AND active=1"
                          " AND (seed_key IS NULL OR seed_key='')", (int(m.group(1)),)).fetchone()
    return None


def _item_description(item, lang):
    """Meta description from name, brand/model, price and store, at most ITEM_DESC_MAX characters."""
    name = pick(item, "name", lang)
    detail = (pick(item, "model", lang) or item["brand"] or "").strip()
    price = ("₪{:,}".format(item["price_nis"])) if item["price_nis"] else ""
    store = (item["store"] or "").strip()
    tail = _t("item_desc_tail", lang)

    def build(detail_txt, with_tail):
        s = name + (" (%s)" % detail_txt if detail_txt else "")
        facts = " ".join(x for x in (price, tf("item_desc_at", lang, store=store) if store else "") if x)
        if facts:
            s += ": " + facts
        s += "."
        return s + (" " + tail if with_tail else "")

    out = build(detail, True)
    if len(out) > ITEM_DESC_MAX:
        out = build(detail, False)
    if len(out) > ITEM_DESC_MAX and detail:
        room = ITEM_DESC_MAX - len(build("", False)) - 3
        out = build(detail[:room].rstrip(" ,;—-") + "…", False) if room >= 12 else build("", False)
    return out[:ITEM_DESC_MAX]


_TIER_RANK = {t_: i for i, t_ in enumerate(ob_db.TIERS)}


def option_group_items(db, item):
    """Active catalog rows that are alternatives to `item` (same non-empty option_group), the item
    itself included, ordered basic -> standard -> premium, then by price. [] when there are none."""
    grp = (item["option_group"] if "option_group" in item.keys() else "") or ""
    if not grp:
        return []
    rows = db.execute("SELECT * FROM catalog_items WHERE active=1 AND option_group=?", (grp,)).fetchall()
    rows.sort(key=lambda r: (_TIER_RANK.get(r["tier"], 1), r["price_nis"] or 0, r["sort"] or 0, r["id"]))
    return rows if len(rows) > 1 and any(r["id"] == item["id"] for r in rows) else []


def option_count(item):
    """How many active catalog items are alternatives for `item` (itself included); 0 when it has
    none. Jinja global for the card line "1 of N options"; one grouped query per request."""
    try:
        grp = item["option_group"] if "option_group" in item.keys() else ""
    except (AttributeError, TypeError):
        return 0
    if not grp:
        return 0
    if not hasattr(g, "_option_counts"):
        g._option_counts = {r[0]: r[1] for r in get_db().execute(
            "SELECT option_group, COUNT(*) FROM catalog_items WHERE active=1 AND option_group != ''"
            " GROUP BY option_group")}
    n = g._option_counts.get(grp, 0)
    return n if n > 1 else 0


@app.route("/catalog/<slug>")
def catalog_item(slug):
    db = get_db()
    lang = current_lang()
    item = _catalog_by_slug(db, slug)
    if not item:
        abort(404)
    cat = item["category"] if item["category"] in CATEGORIES else "home"
    price = item["price_nis"] or 0
    band_key = _band_of(price) if price else None
    band_slug = next((s for s, k in IDEAS_BANDS.items() if k == band_key), None)
    guide_obj = ob_guides.BY_SLUG.get(ITEM_GUIDES.get(cat, ""))
    options = option_group_items(db, item)
    shown = [r["id"] for r in options] or [item["id"]]
    more = db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND category=? AND id NOT IN (%s)"
        " ORDER BY ABS(price_nis - ?), sort, id LIMIT 4" % ",".join("?" * len(shown)),
        (item["category"], *shown, price)).fetchall()
    reg = user_registry()
    have = set()
    if reg:
        have = {r["catalog_id"] for r in db.execute(
            "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
            (reg["id"],))}
    part_of = ob_collections.in_season_for_item(item)[:1]
    return render_template(
        "catalog_item.html", part_of=part_of[0] if part_of else None, item=item, slug=catalog_slug(item), cat=cat, band_key=band_key,
        band_slug=band_slug, guide_obj=guide_obj, more=more, options=options, have=have, has_reg=bool(reg),
        meta_desc=_item_description(item, lang),
        offer_ok=(item["price_status"] == "verified" and bool(item["url"]) and price > 0))


# ---------------------------------------------------------------- send one gift to one address (2026-12-05)
# Like La'Bayit's shop: no registry needed. The visitor picks a catalog item, types the family's address and a
# note, and gets the steps to order it at the STORE (go_url / affiliate) with delivery to that address. OurBayis
# takes no money and keeps nothing: the address is only echoed back (server-rendered without JS, filled in by
# app.js with it), never stored, never put in a URL.
SEND_OCCASIONS = ("bris", "girl", "bar", "wedding", "home", "chessed", "any")
SEND_CATS = {  # occasion -> categories whose gifts come first
    "bris": ("baby", "judaica"), "girl": ("baby", "judaica"), "bar": ("judaica",),
    "wedding": ("dining", "judaica", "kitchen", "appliances"), "home": ("home", "kitchen", "appliances"),
    "chessed": ("kitchen", "bedding", "home", "appliances"), "any": (), "several": ("dining", "judaica", "kitchen"),
}
SEND_GRID_MAX = 24
_MEM_HITS = {}  # (bucket, visitor or ip) -> recent request times; kept in memory so /send writes nothing to the database


def _mem_rate_limited(bucket, limit=30, per=600):
    """Per-process sliding-window limiter for the /send forms (the usual rate_events table would be a row
    written for a page that promises to store nothing). For a visitor and for the address, as in rate_limited."""
    now, limited = time.time(), False
    for who, top in ((_visitor(), limit), (request.remote_addr or "", limit * ONE_ADDRESS)):
        hits = [h for h in _MEM_HITS.get((bucket, who), ()) if now - h < per]
        limited = limited or len(hits) >= top
        if not limited:
            hits.append(now)
        _MEM_HITS[(bucket, who)] = hits
    if len(_MEM_HITS) > 4000:
        for k in [k for k, v in _MEM_HITS.items() if not v or now - v[-1] >= per]:
            _MEM_HITS.pop(k, None)
    return limited


def _send_occ(raw):
    raw = (raw or "").strip().lower()
    return raw if raw in SEND_OCCASIONS else "any"


def send_items(db, occ, low=None, high=None):
    """Up to SEND_GRID_MAX gifts a visitor can order today (active, store link, a price, not out of stock).
    Gift-sized first (GIFT_MIN-GIFT_MAX shekels, with a picture); the occasion's categories take turns so the grid
    mixes them; inside a category: featured, then standard/premium options before basic ones, then nearest to a
    typical gift price. The rest of the catalog fills any gap. (2026-12-05: was cheapest-first, which put ₪12 salad
    servers at the top of the wedding page.)"""
    cats = SEND_CATS.get(occ, ())
    rows = db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND url != '' AND price_nis > 0"
        " AND COALESCE(availability, '') != 'unavailable'").fetchall()
    tier_rank = {"premium": 0, "standard": 0, "": 1, "basic": 2}

    def key(r):
        return (not r["featured"], tier_rank.get(r["tier"] or "", 1), abs((r["price_nis"] or 0) - (130 if low else 350)), r["id"])

    if low:   # only gifts in this price range
        rows = [r for r in rows if r["image"] and low <= r["price_nis"] <= high]
    giftish = rows if low else [r for r in rows if r["image"] and SEND_GIFT_MIN <= (r["price_nis"] or 0) <= SEND_GIFT_MAX]
    buckets = [sorted((r for r in giftish if r["category"] == c), key=key) for c in cats]
    out, seen = [], set()
    while any(buckets) and len(out) < SEND_GRID_MAX:
        for bk in buckets:
            if bk and len(out) < SEND_GRID_MAX:
                r = bk.pop(0)
                out.append(r)
                seen.add(r["id"])
    for r in sorted(giftish, key=key) + sorted(rows, key=key):
        if len(out) >= SEND_GRID_MAX:
            break
        if r["id"] not in seen:
            out.append(r)
            seen.add(r["id"])
    return out


SEND_GIFT_MIN, SEND_GIFT_MAX = 80, 2500


@app.route("/send")
@app.route("/send/for/<occ>")
def send_page(occ=None):
    if occ is not None and occ not in SEND_OCCASIONS:
        abort(404)
    occ_page = occ is not None and occ != "any"  # /send/for/<occ>: its own title, description and heading
    occ = occ or _send_occ(request.args.get("for"))
    guide_obj = ob_guides.BY_SLUG.get(SEND_GUIDES.get(occ, "")) if occ_page else None
    return render_template("send.html", occ=occ, occasions=SEND_OCCASIONS, items=send_items(get_db(), occ),
                           sets=gift_sets(get_db(), occ)[:SETS_SHOWN],
                           sfx=("_" + occ) if occ_page else "", guide_obj=guide_obj)


SEND_GUIDES = {"bris": "gifts-for-a-bris-in-israel", "girl": "gifts-for-a-new-baby-girl",
               "wedding": "wedding-gifts-israel-guests-from-abroad",
               "bar": "bar-mitzvah-gifts-that-last", "chessed": "chessed-registry-helping-a-kallah-or-family",
               "home": "first-apartment-checklist"}


def _send_address(f, lang):
    """Address block lines from the cleaned form: name, street (+ apartment), city, phone."""
    street = f["street"] + (", " + f["apt"] if f["apt"] else "")
    lines = [f["recipient"], street, f["city"]]
    if f["phone"]:
        lines.append(tf("send_addr_phone", lang, phone=f["phone"]))
    return lines


@app.route("/send/<slug>", methods=["GET", "POST"])
def send_item(slug):
    db = get_db()
    lang = current_lang()
    item = _catalog_by_slug(db, slug)
    if not item or not item["url"]:
        abort(404)
    occ = _send_occ(request.form.get("occasion") if request.method == "POST" else request.args.get("for"))
    form, steps = {}, None
    if request.method == "POST":
        if _mem_rate_limited("send", limit=30, per=600):
            abort(429)
        if is_spam():
            return redirect(url_for("send_item", slug=slug))
        caps = dict(recipient=160, street=160, apt=80, city=80, phone=40, from_name=120, note=600)
        form = {k: (request.form.get(k) or "").strip()[:n] for k, n in caps.items()}
        if all(form[k] for k in ("recipient", "street", "city", "from_name")):
            lines = _send_address(form, lang)
            note = form["note"] or _t("send_note_" + occ, lang)
            if form["from_name"].lower() not in note.lower():
                note += " — " + form["from_name"]
            msg = tf("send_msg", lang, **{"from": form["from_name"], "item": pick(item, "name", lang)})
            steps = dict(lines=lines, address="\n".join(lines), note=note, msg=msg,
                         wa_url="https://wa.me/?text=" + quote(msg, safe=""))
            track("send_steps")
        else:
            flash(_t("form_error", lang), "err")
    return render_template("send_item.html", item=item, slug=catalog_slug(item), occ=occ, occasions=SEND_OCCASIONS,
                           form=form, steps=steps, meta_desc=_send_item_meta(item, lang))


def _send_item_meta(item, lang):
    store = (item["store"] or "").strip() or _t("the_store", lang)
    return tf("send_item_meta", lang, name=pick(item, "name", lang), store=store)[:200]


@app.route("/send/<slug>/shown", methods=["POST"])
def send_shown(slug):
    """app.js fills the steps in the page itself; this beacon only bumps the `send_steps` counter
    (no form data is sent)."""
    if _mem_rate_limited("send_shown", limit=60, per=600):
        abort(429)
    item = _catalog_by_slug(get_db(), slug)
    if not item or not item["url"]:
        abort(404)
    track("send_steps")
    return "", 204


# ---------------------------------------------------------------- "can't find it? ask us" (2026-12-05)
@app.route("/request-product", methods=["POST"])
def request_product():
    if rate_limited("request_product", limit=5, per=600):
        abort(429)
    back = ob_security.safe_next(request.form.get("next")) or url_for("catalog_page")
    if is_spam():
        return redirect(back)
    lang = current_lang()
    text = (request.form.get("text") or "").strip()[:500]
    if not text:
        flash(_t("form_error", lang), "err")
        return redirect(back)
    link = (request.form.get("link") or "").strip()[:2000]
    if link and not valid_http_url(link[:500]):
        link = ""
    email = (request.form.get("email") or "").strip()
    db = get_db()
    with ob_db.write_txn(db):
        db.execute("INSERT INTO product_requests (text, link, email, lang) VALUES (?,?,?,?)",
                   (text, link, email if ob_security.valid_email(email) else "", lang))
    if NOTIFY_EMAIL:
        r_text = (f"Someone asked for a product: {text}\nLink: {link or '-'}\n"
                  f"Email: {email if ob_security.valid_email(email) else '-'}, language {lang}\n\n"
                  f"Admin: {ext_url('admin_requests')}")
        send_mail(NOTIFY_EMAIL, "OurBayis product request", r_text,
                  reply_to=email if ob_security.valid_email(email) else "",
                  html=ob_mailhtml.safe_html("en", [r_text.split("\n\nAdmin:")[0]],
                                             button=(_t("mail_btn_admin", "en"), ext_url("admin_requests")),
                                             typed=(text, link, email)))
    flash(_t("req_done", lang), "ok")
    if email and not ob_security.valid_email(email):   # they're waiting for an answer that couldn't come
        flash(_t("req_email_bad", lang), "err")
    return redirect(back)


@app.route("/admin/requests")
@admin_required
def admin_requests():
    rows = get_db().execute("SELECT * FROM product_requests ORDER BY (status='new') DESC, id DESC LIMIT 300").fetchall()
    return render_template("admin_requests.html", rows=rows)


@app.route("/admin/requests/<int:req_id>/done", methods=["POST"])
@admin_required
def admin_request_done(req_id):
    db = get_db()
    with ob_db.write_txn(db):
        db.execute("UPDATE product_requests SET status=CASE status WHEN 'done' THEN 'new' ELSE 'done' END WHERE id=?",
                   (req_id,))
    return redirect(url_for("admin_requests"))


# ---------------------------------------------------------------- "we'll order it for you" (2026-12-07)
# For guests abroad whose cards and ID numbers the Israeli store checkouts turn down. This is only the REQUEST
# side: the site still takes no money and shows no card field. A guest asks; the owner emails a payment link by
# hand, then orders the gift (see SPEC_CONCIERGE.md and /admin/concierge).
CONCIERGE_STATUSES = ("new", "quoted", "paid", "ordered", "delivered", "cancelled")
CONCIERGE_CLOSED = ("delivered", "cancelled")  # the recipient's address is deleted on reaching either
CONCIERGE_CURRENCIES = ("USD", "GBP", "EUR", "ILS")
CONCIERGE_HOLD_DAYS = 30  # a registry reservation made for a request is held longer than a normal 14-day one


def concierge_fee(price_nis):
    """Service fee in whole shekels: the larger of OB_CONCIERGE_FEE_MIN and OB_CONCIERGE_FEE_PCT % of the price."""
    return max(CONCIERGE_FEE_MIN, int(round((price_nis or 0) * CONCIERGE_FEE_PCT / 100.0)))


def concierge_ok(item):
    """True when the service is on and this catalog row can be ordered for a guest: active, a store link, a price,
    not marked out of stock. Jinja global."""
    if not CONCIERGE_ON or item is None:
        return False
    try:
        return (bool(item["active"]) and bool((item["url"] or "").strip()) and (item["price_nis"] or 0) > 0
                and (item["availability"] or "") != "unavailable")
    except (KeyError, IndexError, TypeError):
        return False


def concierge_url(item, occ=None):
    """/concierge/<slug> for a catalog row that can be ordered for a guest, else "". Jinja global."""
    if not concierge_ok(item):
        return ""
    args = {"for": occ} if occ and occ in SEND_OCCASIONS and occ != "any" else {}
    return url_for("concierge_form", slug=catalog_slug(item), **args)


def concierge_reg_url(reg, ritem):
    """The same link from a registry item's gift dialog (carries the registry and item so the form asks for no
    address and the gift is reserved). Only for catalog items with a store link: never custom links, cash funds
    or chip-in gifts. Jinja global."""
    item = concierge_ritem(get_db(), ritem)
    if item is None:
        return ""
    if isinstance(item, ConciergeLinkItem):
        return url_for("concierge_link", reg=reg["slug"], ri=ritem["id"])
    return url_for("concierge_form", slug=catalog_slug(item), reg=reg["slug"], ri=ritem["id"])


def concierge_ritem(db, ritem):
    """What we would order for this registry gift, shaped like a catalog row: its catalog item, or a
    ConciergeLinkItem for the couple's own item from an Israeli store. None when we can't order it."""
    try:
        if not CONCIERGE_ON or ritem["chip_in"] or not (ritem["url"] or "").strip():
            return None
        cat = (db.execute("SELECT * FROM catalog_items WHERE id=?", (ritem["catalog_id"],)).fetchone()
               if ritem["catalog_id"] else None)
    except (KeyError, IndexError, TypeError):
        return None
    if cat is None and _ritem_link_ok(db, ritem):
        image = ritem["image"] or ""
        return ConciergeLinkItem(id=0, name=ritem["name"], name_he=ritem["name_he"] or "",
                                 store=concierge_link_store(db, ritem["url"])[0], url=ritem["url"].strip(),
                                 image=image if image.startswith("https://") else "",
                                 price_nis=int(ritem["price_nis"]), active=1, is_link=1)
    return cat if concierge_ok(cat) else None


CONCIERGE_NOTE_MAX = 1000   # as long as the message in a gift's window, which the order form carries on


def _concierge_typed():
    """The name, email and message a guest already typed in a gift's window before picking "have OurBayis order it"
    (claim_item forwards that POST here with a 307, so none of it lands in an address), else None."""
    if request.method != "POST" or request.form.get("give") != "order":
        return None
    return {k: (request.form.get(src) or "").strip()[:n] for k, src, n in (
        ("guest_name", "guest_name", 120), ("guest_email", "guest_email", 200), ("note", "message", CONCIERGE_NOTE_MAX))}


def _concierge_registry(db, item, src):
    """(registry, registry item) named by reg=/ri= when they really are this catalog item on a registry that can
    still take a reservation; otherwise (None, None) and the form simply asks for an address."""
    reg, ritem = _concierge_reg_lookup(db, src)
    if ritem is None or ritem["catalog_id"] != item["id"]:
        return None, None
    return reg, ritem


def _concierge_reg_lookup(db, src):
    """(registry, registry item) named by reg=/ri=: a store gift (not chip-in, has a link) on a registry that can
    still take a reservation, else (None, None)."""
    slug, ri = (src.get("reg") or "").strip()[:80], _row_id(src.get("ri"))
    if not slug or not ri:
        return None, None
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (current_slug(db, slug),)).fetchone()
    if not reg or reg["visibility"] == "draft" or reg["closed_at"]:
        return None, None
    ritem = db.execute(
        "SELECT * FROM registry_items WHERE id=? AND registry_id=? AND archived=0"
        " AND COALESCE(chip_in,0)=0 AND url != ''", (ri, reg["id"])).fetchone()
    return (reg, ritem) if ritem else (None, None)


# ---- any Israeli store's product (round 11, 2026-12-19)
CONCIERGE_LINK_MAX_NIS = 20000  # a typed price above this is a typo or a gift we don't order by link


class ConciergeLinkItem(dict):
    """The product of a link request, shaped like a catalog row for the concierge code (missing fields read '').
    `item_url()` gives None for it (no `category`), so nothing links to a catalog page."""

    def __missing__(self, key):
        return ""


def _catalog_store_hosts(db):
    """{bare host: store name} of every store the catalog links to, once per request."""
    cached = getattr(g, "_conc_store_hosts", None)
    if cached is None:
        cached = {}
        for r in db.execute("SELECT store, url FROM catalog_items WHERE url != '' AND store != ''"):
            host = (urlsplit(r["url"]).hostname or "").lower()
            if host:
                cached.setdefault(host[4:] if host.startswith("www.") else host, r["store"].strip())
        g._conc_store_hosts = cached
    return cached


def concierge_link_store(db, url):
    """(store name, ok) for a product link: ok for an https page of an Israeli site (.il) or of a store the
    catalog already uses (IKEA's .com, for one). The store name is the catalog's for a known host, so delivery
    rules apply, else the bare domain. The site never fetches the link; the operator opens it by hand."""
    url = (url or "").strip()
    if not url.startswith("https://") or len(url) > 500 or not valid_http_url(url):
        return "", False
    host = (urlsplit(url).hostname or "").lower()
    bare = host[4:] if host.startswith("www.") else host
    known = _catalog_store_hosts(db)
    if bare in known:
        return known[bare], True
    if bare.endswith(".il") and "." in bare[:-3]:
        return bare, True
    return "", False


_LINK_IN_TEXT = re.compile(r"https?://[^\s<>\"']+", re.I)
_BARE_HOST_LINK = re.compile(r"(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:[/?#]\S*)?", re.I)


def link_in(text):
    """The product link out of what someone pasted: a store's share text ("Look at this! https://...") gives its
    link, and an address typed without https:// ("www.ksp.co.il/...") gets it. Anything else comes back as typed,
    to be refused."""
    text = (text or "").strip()
    m = _LINK_IN_TEXT.search(text)
    if m:
        return m.group(0).rstrip(".,;:!?)]}\u05f4")
    if _BARE_HOST_LINK.fullmatch(text):
        return "https://" + text
    return text


def _ritem_link_ok(db, ritem):
    """A couple's own registry item (no catalog row) we can order by its link: a price and an Israeli store."""
    try:
        return ((ritem["price_nis"] or 0) > 0 and (ritem["price_nis"] or 0) <= CONCIERGE_LINK_MAX_NIS
                and not ritem["chip_in"] and concierge_link_store(db, ritem["url"])[1])
    except (KeyError, IndexError, TypeError):
        return False


def concierge_link_url():
    """/concierge/link when the service is on, else "". Jinja global."""
    return url_for("concierge_link") if CONCIERGE_ON else ""


def _concierge_currencies():
    return [c for c in CONCIERGE_CURRENCIES if c == "ILS" or c in ob_money.CURRENCIES]


def _concierge_default_currency():
    cur = session.get("cur") or getattr(g, "display_currency", None) or "USD"
    return cur if cur in _concierge_currencies() else "ILS"


def _concierge_estimate(total_nis, cur, lang):
    """"$59" (whole units, in `cur`) for a shekel total, or "" for ILS / a currency without a rate."""
    if cur == "ILS" or not total_nis:
        return ""
    est = ob_money.estimate(int(total_nis) * 100, cur)
    if est is None:
        return ""
    return ob_money.fmt_minor(int(round(est / 100.0)) * 100, cur, lang)


def _concierge_money(n):
    return "{:,}".format(int(n or 0))


def _concierge_item_row(db, row):
    """What a stored request is about: its catalog row (None if deleted since), or for a link request a
    ConciergeLinkItem whose price is the request's own (so no "price changed" question ever comes from it)."""
    if row["catalog_id"]:
        return db.execute("SELECT * FROM catalog_items WHERE id=?", (row["catalog_id"],)).fetchone()
    try:
        url = row["link_url"]
    except (KeyError, IndexError):
        url = ""
    if not url:
        return None
    return ConciergeLinkItem(id=0, name=row["link_name"] or url, name_he=row["link_name_he"], store=row["link_store"],
                             url=url, image=row["link_image"], price_nis=(row["item_price_nis"] or 0) // _concierge_qty(row),
                             active=1, is_link=1)


def concierge_is_link(row):
    try:
        return not row["catalog_id"] and bool(row["link_url"])
    except (KeyError, IndexError):
        return False


def _concierge_qty(row):
    return max(1, row["qty"] or 1)


def _concierge_now(row, item):
    """What the gifts of a request cost at the store now (all of them, like `item_price_nis`); 0 when we can't tell."""
    return ((item["price_nis"] or 0) if item is not None else 0) * _concierge_qty(row)


def _concierge_item_name(row, item, lang):
    """"Kettle", or "Towels ×3" when more than one is ordered."""
    name = (pick(item, "name", lang) if item is not None else "") or "?"
    return name + (" ×%d" % _concierge_qty(row) if _concierge_qty(row) > 1 else "")


def _concierge_total(row):
    """Item price + the store's delivery charge + the service fee, in whole shekels."""
    return (row["item_price_nis"] or 0) + (row["delivery_nis"] or 0) + (row["fee_nis"] or 0)


# ---- several gifts ordered from one basket (2026-12-24): one row each, tied by `together` (m63)
def concierge_together(db, row):
    """The requests sent with this one from the same basket, itself included, oldest first, without the cancelled
    ones. Just [row] for a gift asked for alone (or the only one left)."""
    if not row["together"]:
        return [row]
    rows = db.execute("SELECT * FROM concierge_requests WHERE together=? AND status != 'cancelled' ORDER BY id",
                      (row["together"],)).fetchall()
    return rows if any(r["id"] == row["id"] for r in rows) else [row]


def _concierge_rest(db, row):
    """The others sent with this one that are still on, also when this one was cancelled."""
    return db.execute("SELECT * FROM concierge_requests WHERE together=? AND together != 0 AND id != ? AND status != 'cancelled'"
                      " ORDER BY id", (row["together"], row["id"])).fetchall()


def _concierge_due(db, row):
    """The ones among them that one payment covers now: all still unpaid when this one is, else those at its stage."""
    stage = ("new", "quoted") if row["status"] in ("new", "quoted") else (row["status"],)
    return [r for r in concierge_together(db, row) if r["status"] in stage]


def _concierge_sum(rows):
    """Several requests as one, for the places that show or charge a total (one request comes back as it is)."""
    if len(rows) == 1:
        return rows[0]
    out = {k: sum(r[k] or 0 for r in rows) for k in ("item_price_nis", "delivery_nis", "fee_nis")}
    return dict(out, delivery_exact=min(r["delivery_exact"] for r in rows), currency=rows[0]["currency"])


def _concierge_name(db, rows, lang):
    """"Kettle", or "Kettle and 2 more" for several; "Kettle, to 5 homes"."""
    name = _concierge_item_name(rows[0], _concierge_item_row(db, rows[0]), lang)
    if len(rows) > 1 and rows[0]["homes"]:
        return tf("homes_name", lang, item=name, n=len(rows))
    return tf("mail_remind_more", lang, item=name, n=len(rows) - 1) if len(rows) > 1 else name


def _concierge_one_name(db, r, lang):
    """What tells one request from the others ordered with it: the gift, or the home when they all get the same."""
    if not r["homes"]:
        return _concierge_name(db, [r], lang)
    return ", ".join(x for x in (r["recipient_name"], r["city"]) if x)


def _concierge_for_home(db, rows, lang):
    """"Kettle (for Levi, Jerusalem)", or "Kettle (for 3 homes)": which home an email is about, when one gift goes to several."""
    item = _concierge_name(db, rows[:1], lang)
    if len(rows) > 1:
        return tf("homes_some", lang, item=item, n=len(rows))
    return tf("homes_one", lang, item=item, home=_concierge_one_name(db, rows[0], lang))


def _concierge_store(db, row):
    return ((_concierge_item_row(db, row) or {"store": ""})["store"] or "").strip()


def _concierge_one_cart(db, row):
    """The gifts to put in one checkout with this one: asked for together, from the same store, paid for and at the price the
    guest agreed to. Else just [row]. (Several homes are several orders.)"""
    def ready(r):
        item = _concierge_item_row(db, r)
        return (r["status"] == "paid" and not r["owed_nis"] and item is not None and _concierge_now(r, item) in (0, r["item_price_nis"])
                and not _concierge_hold_gone(db, r))
    store = _concierge_store(db, row)
    if row["homes"] or not store or not ready(row):
        return [row]
    return [r for r in concierge_together(db, row) if r["id"] == row["id"] or (ready(r) and _concierge_store(db, r) == store)]


def _concierge_same_box(db, row):
    """What the store took in one order, by its number and date: one "it's ordered" email covers it, and one "it's delivered"
    for the gifts of it that came (every home has a delivery of its own). What the guest was told about before is left out,
    unless this one was too. Else just [row]."""
    if row["status"] != "ordered" and (row["status"] != "delivered" or row["homes"]) or not row["store_order_ref"]:
        return [row]
    box = [r for r in concierge_together(db, row) if (r["status"], r["store_order_ref"], r["eta_date"]) == (
        row["status"], row["store_order_ref"], row["eta_date"]) and _concierge_store(db, r) == _concierge_store(db, row)]
    told = {r["id"] for r in box if db.execute(   # (by us, or by the registry when the couple said it arrived)
        "SELECT 1 FROM concierge_log WHERE request_id=? AND kind=? UNION SELECT 1 FROM claims WHERE id=? AND status='received'",
        (r["id"], "mail:" + row["status"], r["claim_id"] or 0)).fetchone()}
    return [r for r in box if r["id"] == row["id"] or row["id"] in told or r["id"] not in told]


def _concierge_lines(db, rows, lang):
    """The gifts and their prices, one per line, for an email about several."""
    if len(rows) > 1 and rows[0]["homes"]:
        return "• %s: ₪%s" % (_concierge_name(db, rows, lang), _concierge_money(sum(r["item_price_nis"] or 0 for r in rows)))
    return "\n".join("• %s: ₪%s" % (_concierge_name(db, [r], lang), _concierge_money(r["item_price_nis"]))
                     for r in rows)


def _concierge_a_foreign_store(db, rows):
    """A store among these that ships from abroad (its import-charges note then goes with the total), else ""."""
    stores = [(_concierge_item_row(db, r) or {"store": ""})["store"] or "" for r in rows]
    return next((s for s in stores if ob_delivery.is_foreign(s)), "")


def _concierge_share_delivery(db, rows):
    """Work out the delivery of unpaid requests ordered together again, after one of them was cancelled or got another
    price. A store whose charge the operator typed in by hand is left alone. Inside the caller's write transaction."""
    items = [_concierge_item_row(db, r) for r in rows]
    stores = [((i["store"] if i is not None else "") or "").strip() for i in items]
    typed = {s for s, r in zip(stores, rows) if db.execute(
        "SELECT 1 FROM concierge_log WHERE request_id=? AND kind='delivery' LIMIT 1", (r["id"],)).fetchone()}
    each = [(s, r["item_price_nis"], i, _concierge_qty(r)) for s, r, i in zip(stores, rows, items)]
    quotes = ob_delivery.quotes_together(each)
    if rows and rows[0]["homes"]:   # every home is a delivery of its own
        quotes = [ob_delivery.quotes_together([one])[0] for one in each]
    for s, r, (nis, exact) in zip(stores, rows, quotes):
        if s not in typed and (nis, int(exact)) != (r["delivery_nis"], r["delivery_exact"]):
            db.execute("UPDATE concierge_requests SET delivery_nis=?, delivery_exact=? WHERE id=?",
                       (nis, 1 if exact else 0, r["id"]))


def concierge_of_claim(db, claim_id):
    """The order behind a registry gift that a guest asked us to place, or None."""
    return db.execute("SELECT * FROM concierge_requests WHERE claim_id=? ORDER BY id DESC LIMIT 1", (claim_id,)).fetchone()


def couple_wants(db, row):
    """What the couple wrote under "Colour, size or model you want" on the gift a request is for, as it says now; "" for a gift
    that isn't from a registry. Whoever orders it has to see it."""
    got = db.execute("SELECT i.variant FROM registry_items i WHERE i.id = COALESCE((SELECT item_id FROM claims WHERE id=?),"
                     " (SELECT item_id FROM home_records WHERE id=?))", (row["claim_id"], row["record_id"])).fetchone()
    return ((got["variant"] if got else "") or "").strip()


def _concierge_requote(db, rows, why):
    """What a payment link was for isn't the total any more: the unpaid requests among `rows` that had one wait for a new
    quote, and the old link leaves the guest's page. Returns their ids. Inside the caller's write transaction."""
    old = [r["id"] for r in rows if r["status"] == "quoted"]
    for i in old:
        db.execute("UPDATE concierge_requests SET status='new', pay_link='', pay_by='', updated_at=datetime('now') WHERE id=?", (i,))
        _concierge_log(db, i, "requote", why + ": send a new quote")
    return old


def _concierge_new_total(db, req_id, was):
    """After a request's price or delivery changed: its payment link goes when the total it was for (`was`, of
    everything it pays for) is no longer right. Returns the ids that need a new quote."""
    due = _concierge_due(db, db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone())
    now = _concierge_total(_concierge_sum(due))
    return _concierge_requote(db, due, "The total is now ₪%s (the payment link was for ₪%s)" % (
        _concierge_money(now), _concierge_money(was))) if now != was else []


def _need_by():
    """The date in the order form by which the gift has to be there (ISO), "" for none, None for one that can't be."""
    raw = (request.form.get("need_by") or "").strip()
    if not raw:
        return ""
    try:
        d = date.fromisoformat(raw[:10])
    except ValueError:
        return None
    return d.isoformat() if 0 < (d - il_now().date()).days <= 366 else None


@app.context_processor
def _need_dates():
    today = il_now().date()
    return dict(need_min=(today + timedelta(days=1)).isoformat(), need_max=(today + timedelta(days=366)).isoformat())


def _need_line(row, lang):
    """"You need it by 12 January 2027. ..." for the guest's emails, as a paragraph of its own; "" without a date."""
    return "\n\n" + tf("conc_need_mail", lang, date=format_date(row["need_by"], lang)) if row["need_by"] else ""


# ---- the payment link right after the form (2026-12-27)
def _pay_now_ok(items, exact, total, reg=None):
    """Can an order of these be paid for as soon as it's sent, with nobody looking at it first? Only when the total is one
    we'd stand by: gifts of our catalog, in stock, at a price checked lately, with the store's own delivery charge, up to
    OB_CONCIERGE_PAY_NOW. Not for a couple that hasn't given an address, nor on Shabbos or Yom Tov."""
    today = il_now().date()
    if not (CONCIERGE_PAYPALME and items and exact and 0 < total <= CONCIERGE_PAY_NOW) or il_rest_day(today):
        return False
    if reg is not None and not reg_address(reg, "en"):
        return False
    if any(c != "ILS" and not ob_money.estimate(100, c) for c in _concierge_currencies()):
        return False   # no rate to make the link with
    since = (today - timedelta(days=PRICE_RECHECK_DAYS)).isoformat()
    return all(i is not None and not isinstance(i, ConciergeLinkItem) and i["availability"] == "in_stock"
               and i["price_status"] == "verified" and (i["price_checked_at"] or "")[:10] >= since
               and not ob_delivery.is_foreign(i["store"]) for i in items)


def _pay_now(db, row, reg):
    """Send a request that just came in its quote with the payment link, if _pay_now_ok. A date it's needed by has to be
    checked with the store first. False when it waits for the operator as usual."""
    rows = _concierge_due(db, row)
    items, whole = [_concierge_item_row(db, r) for r in rows], _concierge_sum(rows)
    if row["need_by"] or not _pay_now_ok(items, bool(whole["delivery_exact"]), _concierge_total(whole), reg):
        return False
    link = concierge_paypalme_link(whole)
    if not link:
        return False
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    where = tf("homes_where", lang, n=len(rows)) if row["homes"] else _concierge_where(db, row, lang)
    with ob_db.write_txn(db):
        _concierge_quote_out(db, row, link, "Sent by itself, with the order", where)
    return True


# ---- what the guest is asked for on the payment page (2026-12-28): $62, while everything here is in shekels
_ASKS_RE = re.compile(r"https://(?:www\.)?paypal\.me/[A-Za-z0-9]{1,40}/([0-9]{1,6}(?:\.[0-9]{1,2})?)([A-Za-z]{3})/?")


def link_asks(link):
    """(minor units, currency) a payment link opens with, when the link itself says so (PayPal.me with an amount, as
    concierge_paypalme_link makes them), else None."""
    m = _ASKS_RE.fullmatch(link or "")
    cur = m.group(2).upper() if m else ""
    return (ob_money.to_minor(m.group(1), cur), cur) if cur in CONCIERGE_CURRENCIES else None


def _asks_text(link, lang):
    """"$62", for a link that opens with an amount in another currency than ours; "" for any other."""
    asks = link_asks(link)
    return ob_money.fmt_minor(*asks, lang) if asks and asks[1] != "ILS" else ""


def _asks_or_total(due):
    """What to look for when these are paid for, in the operator's words: "$62 (₪229)", or "₪229"."""
    total, asks = "₪" + _concierge_money(_concierge_total(_concierge_sum(due))), _asks_text(due[0]["pay_link"], "en")
    return "%s (%s)" % (asks, total) if asks else total


def _note_paid(db, rows):
    """The payment for these came in: write down how much, when their link says it, so nobody has to type it for
    /admin/money. One payment for several gifts is shared out by what each comes to. What was typed in already stays.
    Inside the caller's write transaction. Returns "$62", or ""."""
    asks, total = link_asks(rows[0]["pay_link"]), sum(_concierge_total(r) for r in rows)
    if not asks or not total or any(r["paid_minor"] for r in rows):
        return ""
    (minor, cur), left = asks, asks[0]
    for r in rows:
        part = left if r is rows[-1] else minor * _concierge_total(r) // total
        left -= part
        db.execute("UPDATE concierge_requests SET paid_minor=?, paid_currency=? WHERE id=?", (part, cur, r["id"]))
        _concierge_log(db, r["id"], "money", "Money: guest paid %s, by the payment link" % ob_money.fmt_minor(part, cur, "en"))
    return ob_money.fmt_minor(minor, cur, "en")


def _share_out(amount, sizes):
    """`amount` in whole units, shared out by `sizes`, so that the parts add up to it."""
    sizes, upto, out = sizes if sum(sizes) else [1] * len(sizes), 0, []
    for size in sizes:
        upto += size
        out.append(-(-amount * upto // sum(sizes)) - sum(out))
    return out


def _concierge_quote_out(db, row, link, note="", where=""):
    """Email the quote with its payment link, and move everything it pays for to 'quoted'. Inside the caller's write
    transaction."""
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    q = _concierge_quote(db, row, pay_link=link, where=where)
    due = _concierge_due(db, row)
    _concierge_send(db, row, q["subject"], q["body"], "quote",
                    "Quote sent%s: total ₪%s, payment link on %s%s" % (
                        " for %d gifts" % len(due) if len(due) > 1 else "",
                        _concierge_money(_concierge_total(_concierge_sum(due))), urlsplit(link).hostname or link,
                        ". " + note if note else ""),
                    button=(_t("conc_pay_btn", lang), link))
    for r in due:   # asked for together: the one link pays for all of them
        db.execute("UPDATE concierge_requests SET pay_link=?, paid_said='', paid_minor=0, paid_currency='' WHERE id=?", (link, r["id"]))
        if r["id"] != row["id"]:
            _concierge_log(db, r["id"], "mail:quote", "Quote sent together with #%d" % row["id"])
        if r["status"] == "new":
            db.execute("UPDATE concierge_requests SET status='quoted', updated_at=datetime('now') WHERE id=?", (r["id"],))
            _concierge_log(db, r["id"], "status:quoted", "Status: new -> quoted")
    _concierge_quoted(db, due)


def _concierge_one_left(db, row):
    """`row` was just cancelled before it was paid for: the gifts asked for with it get their delivery worked out
    again, and, if a payment link had gone out for all of them, they wait for a new quote. Returns their ids."""
    _card_words_on(db, row)
    if not row["together"] or row["status"] not in ("new", "quoted"):
        return []
    rows = db.execute("SELECT * FROM concierge_requests WHERE together=? AND status IN ('new', 'quoted') ORDER BY id",
                      (row["together"],)).fetchall()
    _concierge_share_delivery(db, rows)
    return _concierge_requote(db, rows, "#%d was cancelled, so the total has changed" % row["id"])


# ---- an order and the reservation behind it (2026-12-24)
CONCIERGE_UNPAID = ("new", "quoted")


def paid_or_says(order):
    """Is this order paid for, or does the guest say so and nobody has looked yet? Then only we cancel it: there may be money
    to give back."""
    return order["status"] != "cancelled" and (order["status"] not in CONCIERGE_UNPAID or bool(order["paid_said"]))


def _tell_operator(subject, body, reply_to=""):
    to = CONCIERGE_TO or NOTIFY_EMAIL
    if to:
        send_mail(to, subject, body, reply_to=reply_to)


def _concierge_hold_gone(db, row):
    """Did the reservation behind an order run out, and can the couple's gift not be given any more: someone else has it
    by now, or it's off the registry? Or did the couple delete their account, and the reservation with it?"""
    c = db.execute("SELECT * FROM claims WHERE id=?", (row["claim_id"] or 0,)).fetchone()
    if c is None:
        return bool(row["claim_id"])
    if not hold_over(c):
        return False
    item = db.execute("SELECT * FROM registry_items WHERE id=?", (c["item_id"],)).fetchone()
    if item is not None and item["archived"] == 3:   # it was never on the registry: gone only if they have one by now
        return item["catalog_id"] in _else_taken(db, c["registry_id"])
    br = item_claim_breakdown(c["registry_id"]).get(c["item_id"]) or _blank_breakdown()
    return bool(item is None or item["archived"] or br["chip_count"] or item["qty_wanted"] - br["committed"] < c["qty"])


def _concierge_stuck(db, due, lang):
    """{request id: why} for those of `due` (what one payment covers) that keep the guest from paying now: "price" (the
    store's changed and they haven't answered), "gone" (_concierge_hold_gone) or "arrived" (the couple says they have it).
    The payment link is for all of them, so one is enough to take it off every page."""
    out = {}
    for r in due:
        unpaid = r["status"] in CONCIERGE_UNPAID
        if unpaid and _concierge_hold_gone(db, r):
            out[r["id"]] = "gone"
        elif unpaid and db.execute("SELECT 1 FROM claims WHERE id=? AND status='received'", (r["claim_id"] or 0,)).fetchone():
            out[r["id"]] = "arrived"
        elif _concierge_price_question(r, _concierge_item_row(db, r), lang):
            out[r["id"]] = "price"
    return out


def _concierge_hold(db, row, until, why):
    """Keep the gift behind an order reserved until `until` at least. True when it's too late for that: the reservation had
    run out and the gift is gone. Inside the caller's write transaction."""
    if _concierge_hold_gone(db, row):
        return True
    c = db.execute("SELECT * FROM claims WHERE id=? AND status IN ('reserved', 'expired')", (row["claim_id"] or 0,)).fetchone()
    if c is not None:
        db.execute("UPDATE claims SET status='reserved', expires_at=? WHERE id=?",
                   (max(c["expires_at"] or "", until), c["id"]))
        if hold_over(c):
            _log_claim_event(db, c["id"], "reserved", "owner", why)
    return False


def _concierge_hold_paid(db, row):
    """The guest paid us, so their reservation has to last until we've ordered. True when it's too late (_concierge_hold)."""
    return _concierge_hold(db, row, _utc_stamp(timedelta(days=CONCIERGE_HOLD_DAYS)), "order paid for")


# ---- until when to pay (owner's decision, 2026-12-25)
CONCIERGE_PAY_DAYS = 7    # a quote that goes out late still leaves this long to pay
CONCIERGE_PAY_GRACE = 1   # days past the date before the job cancels: a payment that evening reaches us the next morning
CONCIERGE_TALK_DAYS = 3   # nor while the guest and we wrote to each other this recently


def _concierge_pay_by(due):
    """The last day to pay for these (ISO date), in a quote that goes out today: 30 days after they were asked for, at
    least a week from now, never Shabbos or Yom Tov."""
    asked = date.fromisoformat(min(r["created_at"] for r in due)[:10])
    d = max(asked + timedelta(days=CONCIERGE_HOLD_DAYS), il_now().date() + timedelta(days=CONCIERGE_PAY_DAYS))
    while il_rest_day(d):
        d += timedelta(days=1)
    return d.isoformat()


def _concierge_pay_line(db, due, by, lang):
    """"Please pay by 23 January 2027. ..." for the quote, the reminder and the order's page; "" without a date."""
    if not by:
        return ""
    held = any(db.execute("SELECT 1 FROM claims c JOIN registry_items i ON i.id=c.item_id WHERE c.id=? AND i.archived != 3",
                          (r["claim_id"] or 0,)).fetchone() for r in due)   # (3: never on the registry, nothing is held)
    return tf("conc_pay_by_held" if held else "conc_pay_by", lang, date=format_date(by, lang))


def _concierge_quoted(db, due):
    """These have been quoted: keep the date the guest was told, and their reservations past it. Inside the caller's write
    transaction."""
    by = _concierge_pay_by(due)
    until = (date.fromisoformat(by) + timedelta(days=CONCIERGE_PAY_GRACE)).isoformat() + " 23:59:59"
    for r in due:
        db.execute("UPDATE concierge_requests SET pay_by=? WHERE id=?", (by, r["id"]))
        _concierge_hold(db, r, until, "quote sent")


def cancel_unpaid_orders(db):
    """Cancel the orders whose guest was told until when to pay and hasn't, with their reservations; tell the guest, and
    the operator in one email. Not when the delay is ours: the price changed and they haven't answered yet, we're
    writing to each other, or they say they paid and nobody has looked. `manage.py cancel-unpaid`, part of `daily`; needs a request context (mail_url). Returns how
    many orders (gifts asked for together are one)."""
    today = il_now().date()
    if il_rest_day(today):
        return 0
    last = (today - timedelta(days=CONCIERGE_PAY_GRACE)).isoformat()
    late = [r["id"] for r in db.execute("SELECT id FROM concierge_requests WHERE status='quoted' AND pay_by != '' AND pay_by < ?"
                                        " ORDER BY id", (last,))]
    lines = []
    for req_id in late:
        with ob_db.write_txn(db):   # read again: it may have been paid, or cancelled with the one before
            row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
            if row["status"] != "quoted":
                continue
            due = _concierge_due(db, row)
            lang = row["lang"] if row["lang"] in ("en", "he") else "en"
            if ("price" in _concierge_stuck(db, due, lang).values() or _concierge_talking(db, due)
                    or any(r["paid_said"] for r in due)):
                continue
            _mail_unpaid(db, row, due, lang)
            for r in due:
                _concierge_cancel_unpaid(db, r, "Not paid for by %s: cancelled" % eta_text(row["pay_by"]), whole=True)
            lines.append("#%d %s, for %s, to be paid by %s\n%s" % (
                req_id, _concierge_name(db, due, "en"), row["guest_name"], eta_text(row["pay_by"]),
                ext_url("admin_concierge_detail", req_id=req_id)))
    if lines:
        _tell_operator("Concierge: %d unpaid order%s cancelled" % (len(lines), "" if len(lines) == 1 else "s"),
                       "No payment was marked for these in time, so they're cancelled and the guests were told. Their payment"
                       " links still work: deactivate them in your payment account. If one of them did pay, write to them."
                       "\n\n" + "\n\n".join(lines))
    return len(lines)


CONCIERGE_REMIND_DAYS = 3   # after the quote, and again this long before the last day to pay


def _remind_now(db, row, today):
    """Is a payment reminder due for this order? Two at most, counting the ones the operator sent: a few days after the quote,
    and shortly before the last day."""
    at = {"quote": "", "remind": []}
    for r in db.execute("SELECT kind, created_at FROM concierge_log WHERE request_id=? AND kind IN"
                        " ('mail:quote', 'wa:quote', 'status:quoted', 'mail:remind', 'wa:remind') ORDER BY id", (row["id"],)):
        if r["kind"].endswith("remind"):
            at["remind"].append(r["created_at"])
        else:
            at.update(quote=r["created_at"], remind=[])   # a new quote starts again
    if not at["quote"] or len(at["remind"]) > 1:
        return False
    if not at["remind"]:
        return _days_since(at["quote"]) >= CONCIERGE_REMIND_DAYS
    left = (date.fromisoformat(row["pay_by"]) - today).days
    return left <= CONCIERGE_REMIND_DAYS and _days_since(at["remind"][-1]) > CONCIERGE_REMIND_DAYS


def remind_unpaid_orders(db):
    """Remind guests whose quote waits for payment (_remind_now), once for gifts asked for together. Not on Shabbos or Yom
    Tov, nor when the wait is ours: see cancel_unpaid_orders. `manage.py remind-unpaid`, part of `daily`. Returns how many."""
    today, n = il_now().date(), 0
    if il_rest_day(today):
        return 0
    for req_id in [r["id"] for r in db.execute("SELECT id FROM concierge_requests WHERE status='quoted' AND pay_link != ''"
                                               " AND pay_by >= ? ORDER BY id", (today.isoformat(),))]:
        with ob_db.write_txn(db):
            row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
            due = _concierge_due(db, row)
            if (row["status"] != "quoted" or req_id != min(r["id"] for r in due) or any(r["paid_said"] for r in due)
                    or not _remind_now(db, row, today) or _concierge_talking(db, due)):
                continue
            item = _concierge_item_row(db, row)
            upd = next((u for u in _concierge_updates(row, item, _concierge_now(row, item)) if u["key"] == "remind"), None)
            if upd is None:   # the price changed, or the gift is gone
                continue
            _concierge_remind(db, row, upd, "Payment reminder, sent by itself")
            n += 1
    return n


def _concierge_remind(db, row, upd, note):
    """Send the payment reminder, noted on every order the payment is for."""
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    _concierge_send(db, row, upd["subject"], upd["body"], "remind", note, button=(_t("conc_pay_btn", lang), row["pay_link"]))
    for r in _concierge_due(db, row):
        if r["id"] != row["id"]:
            _concierge_log(db, r["id"], "mail:remind", "Reminder sent together with #%d" % row["id"])


def _concierge_talking(db, due):
    """Has the guest of these written to us, or we to them, in the last days (or is a message still waiting)?"""
    return any(r["guest_msg_unread"] or db.execute(
        "SELECT 1 FROM concierge_log WHERE request_id=? AND kind IN (?, ?) AND created_at > ?",
        (r["id"],) + tuple(CONCIERGE_CONV_KINDS) + (_utc_stamp(-timedelta(days=CONCIERGE_TALK_DAYS)),)).fetchone() for r in due)


def _mail_unpaid(db, row, due, lang):
    """The guest's email when their unpaid order is cancelled, with the way back to the registry if it's still open."""
    reg = db.execute("SELECT * FROM registries WHERE id=? AND closed_at IS NULL AND visibility != 'draft'",
                     (row["registry_id"] or 0,)).fetchone()
    link = mail_url("registry", lang, slug=reg["slug"]) if reg is not None else ""
    again = (_t("conc_unpaid_own", lang) if row["record_id"] else tf("conc_unpaid_again", lang, link=link) if link else "")
    kw = dict(name=row["guest_name"], item=_concierge_name(db, due, lang))
    body = tf("conc_unpaid_body", lang, again="\n\n" + again if again else "", **kw)
    send_mail(row["guest_email"], tf("conc_unpaid_subj", lang, **kw), body, reply_to=CONCIERGE_TO or NOTIFY_EMAIL,
              html=mail_html(lang, body, button=(_t("mail_btn_registry", lang), link) if link else None,
                             item=_concierge_item_row(db, row), typed=(row["guest_name"],)))


def _concierge_settle(db, row, was, now):
    """The total of an order that was paid for went from `was` to `now`: what's left to collect follows it. Returns a
    sentence for the operator, "" when nobody owes anything. Inside the caller's write transaction."""
    if row["status"] != "paid" or now == was:
        return ""
    paid = was - sum(r["owed_nis"] or 0 for r in _concierge_due(db, row))   # for all the gifts of one payment
    left = (row["owed_nis"] or 0) + now - was
    db.execute("UPDATE concierge_requests SET owed_nis=? WHERE id=?", (max(left, 0), row["id"]))
    if left > 0:
        _concierge_log(db, row["id"], "owed", "₪%s more to collect (they had paid for ₪%s)" % (
            _concierge_money(left), _concierge_money(paid)))
        return "They had already paid for ₪%s: collect the difference of ₪%s before ordering." % (
            _concierge_money(paid), _concierge_money(left))
    if left < 0:
        _concierge_log(db, row["id"], "owed", "₪%s to give back (they had paid for ₪%s)" % (
            _concierge_money(-left), _concierge_money(paid)))
        return "The new total is ₪%s less than they paid: return the difference." % _concierge_money(-left)
    return ""


def _concierge_couple_off(db, claim, order, others=()):
    """The couple cancelled the reservation behind an order nobody paid for yet: the order goes with it, the guest hears
    not to pay, and so do we. `others`: gifts asked for together with it that go too, in the same emails. Inside the
    caller's write transaction."""
    gone, left = [order, *others], []
    for o in gone:
        left += _concierge_cancel_unpaid(db, o, "The couple cancelled the reservation")
    left = [i for i in left if i not in {o["id"] for o in gone}]
    rest = order["together"] and db.execute(
        "SELECT 1 FROM concierge_requests WHERE together=? AND status IN ('new', 'quoted')", (order["together"],)).fetchone()
    reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
    notify_guest(db, claim, "mail_guest_order_off" if _reg_open(reg) else "mail_guest_order_gone", more=len(others),
                 reply_to=CONCIERGE_TO or NOTIFY_EMAIL, note=lambda lang, page: _t("mail_guest_order_rest", lang) if rest else "")
    _tell_operator(
        "Concierge #%d: the couple cancelled it" % order["id"],
        "%s cancelled the reservation behind #%d (%s, for %s), so the request is cancelled and the guest was told not to"
        " pay.%s%s\n\n%s" % (
            reg["couple_names"] or reg["slug"], order["id"], _concierge_name(db, gone, "en"), order["guest_name"],
            " Their payment link still works: deactivate it in your payment account, and return the money if it came in"
            " meanwhile." if any(o["status"] == "quoted" for o in gone) else "", _requote_line(left),
            ext_url("admin_concierge_detail", req_id=order["id"])), reply_to=order["guest_email"])


def _concierge_moved(db, reg):
    """The couple saved another delivery address. What we already ordered is on its way to the old one, so we hear about
    it; an order that isn't placed yet shows the address as it is now."""
    rows = db.execute("SELECT * FROM concierge_requests WHERE registry_id=? AND status='ordered' ORDER BY id",
                      (reg["id"],)).fetchall()
    for r in rows:
        _concierge_log(db, r["id"], "address", "The couple changed their delivery address after this was ordered")
    if rows:
        _tell_operator("Concierge: %s changed their delivery address" % (reg["couple_names"] or reg["slug"]),
                       "These were already ordered to the old address. Tell the store; the new one is on each request's"
                       " page.\n\n" + "\n\n".join("#%d %s%s\n%s" % (
                           r["id"], _concierge_name(db, [r], "en"),
                           ", order " + r["store_order_ref"] if r["store_order_ref"] else "",
                           ext_url("admin_concierge_detail", req_id=r["id"])) for r in rows))


def _concierge_registry_gone(db, uid):
    """An account is about to be deleted with its registries: orders nobody paid for are cancelled (one email per guest's
    order), and we hear about those and about the paid ones (paid_or_says), which have no address any more. Inside the
    caller's write transaction, before the delete."""
    rows = db.execute("SELECT q.*, r.couple_names FROM concierge_requests q JOIN registries r ON r.id=q.registry_id"
                      " WHERE r.user_id=? AND q.status NOT IN ('delivered', 'cancelled') ORDER BY q.id", (uid,)).fetchall()
    if not rows:
        return
    off = {}
    for r in rows:
        if not paid_or_says(r):
            off.setdefault(r["together"] or -r["id"], []).append(r)
        else:
            _concierge_log(db, r["id"], "address", "The couple deleted their account: there is no address any more")
    for order in off.values():
        claim = db.execute("SELECT * FROM claims WHERE id=?", (order[0]["claim_id"] or 0,)).fetchone()
        if claim is not None:
            notify_guest(db, claim, "mail_guest_order_gone", more=len(order) - 1, reply_to=CONCIERGE_TO or NOTIFY_EMAIL)
        for r in order:
            _concierge_cancel_unpaid(db, r, "The couple deleted their account: cancelled", whole=True)
    said = {"new": "is cancelled", "quoted": "is cancelled, but its payment link still works: deactivate it",
            "paid": "is paid and not ordered yet: write to the guest", "ordered": "is ordered: ask the store where it goes",
            "said": "isn't cancelled, because the guest says they paid: see if it came in, and write to them"}
    _tell_operator("Concierge: %s deleted their account" % (rows[0]["couple_names"] or "a couple"),
                   "Their registry and address are gone.\n\n" + "\n\n".join("#%d %s, from %s, %s.\n%s" % (
                       r["id"], _concierge_name(db, [r], "en"), r["guest_name"],
                       said["said" if r["status"] in CONCIERGE_UNPAID and r["paid_said"] else r["status"]],
                       ext_url("admin_concierge_detail", req_id=r["id"])) for r in rows))


def _ask_address(reg):
    """The end of the couple's email about a gift we're to order: without a delivery address we can't, so it asks for one."""
    return {lg: "" if reg_address(reg, lg) else tf("mail_reserved_order_address", lg, link=couple_url(reg, "registry_edit", lg, _anchor="delivery"))
            for lg in ("en", "he")}


def _mail_order_reserved(db, reg, item, name, lang, qty=1, other=False):
    """The couple's email when a guest reserves a gift and asks us to order it. The guest's message comes with "it's on
    its way"."""
    notify_owner(db, reg, "mail_other_order" if other else "mail_reserved_order", lang, to_helpers=True, item=item, qty=qty, name=name,
                 note=_ask_address(reg))


def _ask_address_paid(db, rows):
    """These were just paid for, and the couple they go to still hasn't given an address: ask them once more. Inside the
    caller's write transaction. Returns whether we did."""
    row = next((r for r in rows if r["registry_id"]), None)
    reg = db.execute("SELECT * FROM registries WHERE id=?", (row["registry_id"],)).fetchone() if row is not None else None
    if reg is None or reg_address(reg, "en") or db.execute(
            "SELECT 1 FROM concierge_log WHERE request_id=? AND kind='mail:address'", (row["id"],)).fetchone():
        return False
    notify_owner(db, reg, "mail_order_paid", row["lang"], to_helpers=True, items=lambda lg: _concierge_name(db, rows, lg),
                 name=row["guest_name"], note={lg: couple_url(reg, "registry_edit", lg, _anchor="delivery") for lg in ("en", "he")})
    _concierge_log(db, row["id"], "mail:address", "Paid for, no address: asked the couple again")
    return True


def order_line(order, status, lang):
    """What the couple reads under a gift we order for a guest, until it arrives; "" when there's nothing to say."""
    if order is None or status not in ("reserved", "reported") or order["status"] == "cancelled":
        return ""
    if order["status"] in ("new", "quoted", "paid"):
        return tf("dash_order_open", lang, name=order["guest_name"])
    return _ordered_line(order, order["store"], lang)


def _ordered_line(order, store, lang, many=""):
    """"We ordered it from KSP. It should arrive by 14 January 2027."; about several with `many="_many"`."""
    line = tf("dash_order_made" + many, lang, store=store) if store else _t("dash_order_made_plain" + many, lang)
    if order["eta_date"] and not _eta_passed(order):
        line += " " + tf("dash_order_eta" + many, lang, date=format_date(order["eta_date"], lang))
    return line


def _concierge_amounts_text(row, lang, store="", key_approx="conc_mail_approx"):
    """The single place the quote figures become text, for the emails, the copy-ready quote, the thanks page and
    the admin detail: a dict of price, delivery ('₪35' / 'free' / 'about ₪40 (estimate)'), fee, total, approx
    (' (about $59 in USD)') and extra (notes that follow the sum: delivery still an estimate, import charges)."""
    total = _concierge_total(row)
    est = _concierge_estimate(total, row["currency"], lang)
    approx = _t(key_approx, lang).format(amount=est, cur=row["currency"]) if est else ""
    d = row["delivery_nis"] or 0
    exact = bool(row["delivery_exact"])
    if exact and not d:
        delivery = _t("conc_deliv_free", lang)
    elif exact:
        delivery = "₪" + _concierge_money(d)
    else:
        delivery = tf("conc_deliv_est_amt", lang, n=_concierge_money(d))
    notes = []
    if not exact:
        notes.append(_t("conc_deliv_hint", lang))
    if ob_delivery.is_foreign(store):
        notes.append(_t("conc_deliv_foreign", lang))
    return dict(price=_concierge_money(row["item_price_nis"]), delivery=delivery, fee=_concierge_money(row["fee_nis"]),
                total=_concierge_money(total), approx=approx, extra="".join("\n\n" + n for n in notes),
                delivery_free=exact and not d, delivery_exact=exact, delivery_n=_concierge_money(d))


def _concierge_where(db, row, lang):
    """One sentence on where the gift goes, for the guest's confirmation."""
    if row["registry_id"]:
        reg = db.execute("SELECT * FROM registries WHERE id=?", (row["registry_id"],)).fetchone()
        couple = (pick(reg, "couple_names", lang) if reg else "") or _t("the_couple", lang)
        return tf("conc_mail_where_reg" if reg and reg_address(reg, lang) else "conc_mail_where_none", lang, couple=couple)
    return tf("conc_mail_where_addr", lang, address=_concierge_address(row))


def _concierge_address(row):
    return ", ".join(x for x in (row["recipient_name"], row["street"] + (" " + row["apt"] if row["apt"] else ""),
                                 row["city"]) if x)


def _concierge_quote(db, row, pay_link="[PAYMENT LINK]", where=""):
    """{subject, body} of the quote email, in the request's language: pasted by the owner with the link left as a
    marked placeholder, or sent from the admin page with the real payment link. `where`: a line on where the gift goes,
    when this is the first email they get."""
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    due = _concierge_due(db, row)
    by = "\n\n" + _concierge_pay_line(db, due, _concierge_pay_by(due), lang) + ("\n\n" + where if where else "")
    asks = _asks_text(pay_link, lang)
    asks = tf("conc_mail_asks", lang, amount=asks) if asks else ""   # takes the place of "about $62"
    if len(due) > 1:   # asked for together: one total, one link
        am = _concierge_amounts_text(_concierge_sum(due), lang, _concierge_a_foreign_store(db, due))
        kw = dict(name=row["guest_name"], price=am["price"], delivery=am["delivery"], fee=am["fee"], total=am["total"],
                  approx=asks or am["approx"], extra=am["extra"], pay_link=pay_link, by=by)
        return dict(subject=tf("conc_quote_subj", lang, item=_concierge_name(db, due, lang)),
                    body=tf("conc_many_quote_body", lang, items=_concierge_lines(db, due, lang), **kw))
    cat = _concierge_item_row(db, row)
    item = _concierge_item_name(row, cat, lang)
    am = _concierge_amounts_text(row, lang, (cat["store"] if cat else "") or "")
    kw = dict(name=row["guest_name"], item=item, price=am["price"], delivery=am["delivery"], fee=am["fee"],
              total=am["total"], approx=asks or am["approx"], extra=am["extra"], pay_link=pay_link, by=by)
    return dict(subject=tf("conc_quote_subj", lang, **kw), body=tf("conc_quote_body", lang, **kw))


PAY_NOW_NOTE = "THEY HAVE THE TOTAL AND YOUR PAYMENT LINK already: when the money comes in, mark it as paid and order it.\n"


def _wants_owner(db, row):
    want = couple_wants(db, row)
    return "The couple asked for: %s\n" % want if want else ""


def _need_owner(row):
    return "NEEDED BY %s: check that the store can make it before you quote.\n" % eta_text(row["need_by"]) if row["need_by"] else ""


def _concierge_mails(db, row_id, item, reg):
    """The guest's confirmation (their language) and the owner's notification (English) for a new request."""
    row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (row_id,)).fetchone()
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    am = _concierge_amounts_text(row, lang, item["store"])
    store = (item["store"] or "").strip() or _t("the_store", lang)
    is_link = concierge_is_link(row)
    name = _concierge_item_name(row, item, lang)
    body = tf("conc_mail_guest_body", lang, name=row["guest_name"], item=name, store=store,
              where=_concierge_where(db, row, lang), price=am["price"], delivery=am["delivery"], fee=am["fee"],
              total=am["total"], approx=am["approx"],
              extra=am["extra"] + ("\n\n" + _t("conc_link_mail_note", lang) if is_link else "") + _need_line(row, lang),
              promise=_t("conc_promise", lang), nocard=_t("conc_nocard", lang))
    track_url = concierge_track_url(row_id, lang)
    body += "\n\n" + tf("conc_track_line", lang, link=track_url)
    now = _pay_now(db, row, reg)
    if not now:
        send_mail(row["guest_email"], tf("conc_mail_guest_subj", lang, item=name), body,
                  html=mail_html(lang, body, item=item, button=(_t("conc_track_btn", lang), track_url)))
    # the owner reads English
    en = _concierge_amounts_text(row, "en", item["store"])
    admin_url = ext_url("admin_concierge_detail", req_id=row_id)
    where = _concierge_where_owner(row, reg)
    n = _concierge_qty(row)
    page = row["link_url"] if is_link else ext_url("catalog_item", slug=catalog_slug(item))
    text = ((f"FROM A LINK (not in the catalog): check the price, the exact product and the delivery charge at the"
             f" store before you quote.\n" if is_link else "") + (PAY_NOW_NOTE if now else "") + _need_owner(row) +
            f"Item: {item['name']} ({item['store'] or 'store'}), {page}\n"
            + _wants_owner(db, row) + (f"How many: {n}\n" if n > 1 else "") +
            f"Item price ₪{en['price']} + delivery {en['delivery']} + fee ₪{en['fee']} = ₪{en['total']}{en['approx']}"
            f"{en['extra']}\n"
            f"Guest: {row['guest_name']} <{row['guest_email']}>, phone {row['guest_phone'] or '-'},"
            f" country {row['guest_country'] or '-'}, pays in {row['currency']}, language {row['lang']}\n"
            f"{where}\nNote: {row['note'] or '-'}\n\nAdmin: {admin_url}")
    send_mail(CONCIERGE_TO or NOTIFY_EMAIL, f"Concierge request: {item['name']}{' x%d' % n if n > 1 else ''} ({row['guest_name']})", text,
              reply_to=row["guest_email"],
              html=ob_mailhtml.safe_html(
                  "en", [text.replace(f"\n\nAdmin: {admin_url}", "")], button=("Open the request", admin_url),
                  typed=(row["guest_name"], row["guest_email"], row["note"], row["recipient_name"], row["street"],
                         row["city"], couple_wants(db, row))))


def _concierge_where_owner(row, reg):
    """Where it goes, for the owner's email (English)."""
    if reg:
        return "Registry: %s (%s)" % (reg["couple_names"] or reg["slug"], "delivery note on the admin page" if reg_address(reg, "en")
                                      else "no delivery address yet; the couple's email about this gift asks them for it")
    return ("The couple is ordering this for their own home; it is off their registry.\n" if row["record_id"] else "") + (
        "Deliver to: %s, %s %s, %s, phone %s" % (row["recipient_name"], row["street"], row["apt"], row["city"],
                                                 row["recipient_phone"] or "-"))


def _concierge_mails_many(db, first_id, reg):
    """The same two emails for several gifts asked for together: one to the guest, one to the owner."""
    row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (first_id,)).fetchone()
    rows = concierge_together(db, row)
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    total, foreign = _concierge_sum(rows), _concierge_a_foreign_store(db, rows)
    am = _concierge_amounts_text(total, lang, foreign)
    links = any(concierge_is_link(r) for r in rows)
    body = tf("conc_many_guest_body", lang, name=row["guest_name"], items=_concierge_lines(db, rows, lang),
              where=tf("conc_many_where" if reg_address(reg, lang) else "conc_many_where_none", lang, couple=pick(reg, "couple_names", lang) or _t("the_couple", lang)) if reg
              else tf("homes_where", lang, n=len(rows)) if row["homes"] else tf("conc_many_where_addr", lang, address=_concierge_address(row)),
              price=am["price"], delivery=am["delivery"], fee=am["fee"], total=am["total"], approx=am["approx"],
              extra=am["extra"] + _need_line(row, lang), promise=_t("conc_many_promise", lang), nocard=_t("conc_nocard", lang))
    track_url = concierge_track_url(first_id, lang)
    body += "\n\n" + tf("conc_track_line", lang, link=track_url)
    now = _pay_now(db, row, reg)
    if not now:
        send_mail(row["guest_email"], tf("conc_mail_guest_subj", lang, item=_concierge_name(db, rows, lang)), body,
                  html=mail_html(lang, body, button=(_t("conc_track_btn", lang), track_url), typed=(row["guest_name"],)))
    # the owner reads English
    en = _concierge_amounts_text(total, "en", foreign)
    admin_url = ext_url("admin_concierge_detail", req_id=first_id)
    lines = []
    for r in rows:
        it, want = _concierge_item_row(db, r), couple_wants(db, r)
        lines.append("• #%d %s (%s), ₪%s%s%s" % (r["id"], _concierge_item_name(r, it, "en"),
                                                 (it["store"] if it is not None else "") or "store",
                                                 _concierge_money(r["item_price_nis"]), ", they asked for: " + want if want else "",
                                                 ", " + r["link_url"] if concierge_is_link(r) else ""))
    if row["homes"]:   # the same gift to all of them
        lines = ["%s, ₪%s, to each of these homes:" % (lines[0].split(" ", 2)[2].rsplit(", ₪", 1)[0], _concierge_money(row["item_price_nis"]))] + [
            "• #%d %s, phone %s" % (r["id"], _concierge_address(r), r["recipient_phone"] or "-") for r in rows]
    text = ((("SOME ARE FROM A LINK (not in the catalog): check the price, the exact product and the delivery charge"
              " at the store before you quote.\n\n") if links else "") + (PAY_NOW_NOTE if now else "") + _need_owner(row) +
            (f"One gift to {len(rows)} homes" if row["homes"] else f"{len(rows)} gifts asked for together") +
            " (one quote, one payment link):\n" + "\n".join(lines) + "\n\n"
            f"Gifts ₪{en['price']} + delivery {en['delivery']} + fees ₪{en['fee']} = ₪{en['total']}{en['approx']}"
            f"{en['extra']}\n"
            f"Guest: {row['guest_name']} <{row['guest_email']}>, phone {row['guest_phone'] or '-'},"
            f" country {row['guest_country'] or '-'}, pays in {row['currency']}, language {row['lang']}\n"
            + ("" if row["homes"] else _concierge_where_owner(row, reg) + "\n") +
            f"Note: {row['note'] or '-'}")
    send_mail(CONCIERGE_TO or NOTIFY_EMAIL, f"Concierge request: {len(rows)} {'homes' if row['homes'] else 'gifts'} ({row['guest_name']})",
              text + f"\n\nAdmin: {admin_url}", reply_to=row["guest_email"],
              html=ob_mailhtml.safe_html("en", text.split("\n\n"), button=("Open the request", admin_url),
                                         typed=(row["guest_name"], row["guest_email"], row["note"], *(couple_wants(db, r) for r in rows))
                                         + (tuple(r[k] for r in rows for k in ("recipient_name", "street", "apt", "city")) if row["homes"] else ())))


def _concierge_asked(reg, ritem):
    """How many of a registry gift the guest wants us to order: what they picked in its window, at most what's open."""
    if ritem is None:
        return 1
    try:
        n = int(request.values.get("qty") or 1)
    except ValueError:
        n = 1
    taken = (item_claim_breakdown(reg["id"]).get(ritem["id"]) or _blank_breakdown())["committed"]
    return max(1, min(n, ritem["qty_wanted"] - taken))


def _concierge_figures(goods, one_fee=False):
    """[(price, delivery, exact, fee)] of [(item, how many)] ordered together: the price of all of them, one delivery per
    store, one fee per gift however many of it. `one_fee` (a gift set): one fee for all of it, shared out by price."""
    prices = [int(item["price_nis"]) * n for item, n in goods]
    deliv = ob_delivery.quotes_together([(item["store"], p, item, n) for (item, n), p in zip(goods, prices)])
    fees = [concierge_fee(p) for p in prices]
    if one_fee and prices:
        whole = concierge_fee(sum(prices))
        fees = [whole * p // sum(prices) for p in prices]
        fees[0] += whole - sum(fees)
    return [(p, nis, exact, fee) for p, (nis, exact), fee in zip(prices, deliv, fees)]


def _homes_fee(price, first):
    """The fee for one home of several that get the same gift: the first as usual, the others from CONCIERGE_FEE_HOME."""
    return concierge_fee(price) if first else min(concierge_fee(price), max(CONCIERGE_FEE_HOME, int(round(price * CONCIERGE_FEE_PCT / 100.0))))


def _homes_figures(item, n):
    """[(price, delivery, exact, fee)] of one gift to each of `n` homes: a delivery to every one."""
    price = int(item["price_nis"])
    nis, exact = ob_delivery.quotes_together([(item["store"], price, item, 1)])[0]
    return [(price, nis, exact, _homes_fee(price, i == 0)) for i in range(n)]


def _concierge_refee(row, price):
    """The service fee of a request at a new price. Its share of a gift set's one fee moves by the percentage alone: the
    minimum was already paid once, for the whole set."""
    if row["homes"]:
        return _homes_fee(price, row["id"] == row["together"])
    if not row["one_fee"]:
        return concierge_fee(price)
    return max(0, (row["fee_nis"] or 0) + int(round((price - (row["item_price_nis"] or 0)) * CONCIERGE_FEE_PCT / 100.0)))


def _concierge_insert(db, item, figures, qty, form, lang, reg=None, **extra):
    """The one place a request row is written, inside the caller's transaction. `item` is a catalog row or a
    ConciergeLinkItem; `form` holds the guest's details. With `reg` it goes to the couple's own address. Returns its id."""
    price, deliv, exact, fee = figures
    link = isinstance(item, ConciergeLinkItem)
    row = dict(status="new", catalog_id=None if link else item["id"], registry_id=reg["id"] if reg else None, claim_id=None,
               occasion="any", need_by=_need_by() or "", qty=qty, item_price_nis=price, fee_nis=fee, delivery_nis=deliv, delivery_exact=1 if exact else 0,
               currency=form["currency"], lang=lang, src=session.get("src") or 0)
    row.update({k: form.get(k) or "" for k in ("guest_name", "guest_email", "guest_phone", "guest_country", "note")})
    row.update({k: "" if reg else form.get(k) or "" for k in ("recipient_name", "street", "apt", "city", "recipient_phone")})
    if link:
        row.update(link_url=item["url"], link_name=item["name"], link_name_he=item["name_he"], link_store=item["store"],
                   link_image=item["image"])
    row.update(extra)
    req_id = db.execute("INSERT INTO concierge_requests (%s) VALUES (%s)" % (", ".join(row), ", ".join("?" * len(row))),
                        list(row.values())).lastrowid
    _pool_ordered(db, row, req_id)
    return req_id


@app.route("/concierge/<slug>", methods=["GET", "POST"])
def concierge_form(slug):
    if not CONCIERGE_ON:
        abort(404)
    db = get_db()
    lang = current_lang()
    item = _catalog_by_slug(db, slug)
    if not item or not concierge_ok(item):
        abort(404)
    typed = _concierge_typed()   # sent on from the gift's window, not a finished request
    posting = request.method == "POST" and typed is None
    form_key = sent_key(same=())
    was = posting and _sent_before(db, form_key)
    if was:
        return _basket_done(was, done=None)   # the same form sent twice
    src = request.form if posting else request.args
    reg, ritem = _concierge_registry(db, item, src)
    other = _else_registry(db, item, src) if reg is None else None   # a gift that isn't on their registry
    if other is not None:
        reg = other
        mine = db.execute("SELECT id FROM registry_items WHERE registry_id=? AND catalog_id=? AND archived=0",
                          (reg["id"], item["id"])).fetchone()
        if mine:   # it is on the registry after all: it's given from there
            return redirect(url_for("registry", slug=reg["slug"], _anchor="item-%d" % mine["id"]))
    occ = _send_occ(src.get("occasion") if posting else src.get("for"))
    qty = _concierge_asked(reg, ritem)
    price, deliv, deliv_exact, fee = _concierge_figures([(item, qty)])[0]  # never from the form
    currencies = _concierge_currencies()
    form = typed or _again_details(db)
    if posting:
        if rate_limited("concierge", limit=5, per=600):
            abort(429)
        if is_spam():
            return redirect(url_for("concierge_form", slug=slug))
        caps = dict(guest_name=120, guest_email=200, guest_phone=40, guest_country=80, recipient_name=160,
                    street=160, apt=80, city=80, recipient_phone=40, note=CONCIERGE_NOTE_MAX)
        form = {k: (request.form.get(k) or "").strip()[:n] for k, n in caps.items()}
        cur = (request.form.get("currency") or "").upper()
        form["currency"] = cur if cur in currencies else _concierge_default_currency()
        form["consent"] = bool(request.form.get("consent"))
        need = ["guest_name"] + ([] if reg else ["recipient_name", "street", "city"])
        if not all(form[k] for k in need):
            flash(_t("form_error", lang), "err")
        elif not ob_security.valid_email(form["guest_email"]):
            flash(_t("conc_err_email", lang), "err")
        elif _need_by() is None:
            flash(_t("conc_err_need", lang), "err")
        elif not form["consent"]:
            flash(_t("conc_err_consent", lang), "err")
        else:
            try:
                with ob_db.write_txn(db):
                    _once(db, form_key)
                    claim_id = None
                    if other is not None:
                        claim_id, ritem = _else_reserve(db, reg["id"], item, form["guest_name"], form["guest_email"], lang)
                    elif reg:
                        # the very reservation the registry's gift dialog makes, so other guests see it taken
                        claim_id, _tok = _reserve_store_item(db, reg["id"], ritem["id"], form["guest_name"],
                                                             form["guest_email"], "", lang,
                                                             days=CONCIERGE_HOLD_DAYS, qty=qty)
                    row_id = _concierge_insert(db, item, (price, deliv, deliv_exact, fee), qty, form, lang, reg=reg,
                                               claim_id=claim_id, occasion=occ, form_key=form_key)
            except _Abort:
                row_id = None  # the gift was taken meanwhile: the reservation code flashed why
            if row_id:
                if reg:
                    _mail_order_reserved(db, reg, dict(ritem), form["guest_name"], lang, qty, other is not None)
                _concierge_mails(db, row_id, item, reg)
                track("concierge_request")
                return _order_sent(row_id)
    else:
        track("view:concierge_page")
    total = price + deliv + fee
    note0 = form.get("note") if posting or form.get("note") else (_t("send_note_" + occ, lang) if occ != "any" else "")
    cur0 = form.get("currency") or _concierge_default_currency()
    ests = {c: _concierge_estimate(total, c, lang) for c in currencies}
    return render_template("concierge.html", item=item, slug=catalog_slug(item), occ=occ, reg=reg, ritem=ritem, other=other,
                           price=price, fee=fee, total=total, deliv=deliv, deliv_exact=deliv_exact, qty=qty,
                           pay_now=_pay_now_ok([item], deliv_exact, total, reg),
                           foreign=ob_delivery.is_foreign(item["store"]), currencies=currencies, cur0=cur0, ests=ests,
                           form=form, note0=note0, meta_desc=tf("conc_meta", lang, name=pick(item, "name", lang),
                                                                  store=(item["store"] or "").strip() or _t("the_store", lang))[:200])


@app.route("/concierge/link", methods=["GET", "POST"])
def concierge_link():
    """Order a product from any Israeli online store: the guest pastes its link, name and price, or comes from a
    couple's own registry item (reg=/ri=), whose link, name and price are taken from the registry, never the form.
    The site never fetches the link and takes no payment; the operator checks the store and quotes by email."""
    if not CONCIERGE_ON:
        abort(404)
    db = get_db()
    lang = current_lang()
    typed = _concierge_typed()   # sent on from the gift's window, not a finished request
    posting = request.method == "POST" and typed is None
    form_key = sent_key(same=())
    was = posting and _sent_before(db, form_key)
    if was:
        return _basket_done(was, done=None)   # the same form sent twice
    src = request.form if posting else request.args
    reg, ritem = _concierge_reg_lookup(db, src)
    if ritem is not None and (ritem["catalog_id"] or not _ritem_link_ok(db, ritem)):
        reg, ritem = None, None
    occ = _send_occ(src.get("occasion") if posting else src.get("for"))
    currencies = _concierge_currencies()
    link_store = concierge_link_store(db, ritem["url"])[0] if ritem is not None else ""
    qty, form = _concierge_asked(reg, ritem), typed or {}
    if posting:
        if rate_limited("concierge", limit=5, per=600):
            abort(429)
        if is_spam():
            return redirect(url_for("concierge_link"))
        caps = dict(guest_name=120, guest_email=200, guest_phone=40, guest_country=80, recipient_name=160,
                    street=160, apt=80, city=80, recipient_phone=40, note=CONCIERGE_NOTE_MAX, link_url=1000, link_name=160,
                    link_price=12)
        form = {k: (request.form.get(k) or "").strip()[:n] for k, n in caps.items()}
        cur = (request.form.get("currency") or "").upper()
        form["currency"] = cur if cur in currencies else _concierge_default_currency()
        form["consent"] = bool(request.form.get("consent"))
        if ritem is not None:
            url, name, name_he = ritem["url"].strip(), ritem["name"], ritem["name_he"] or ""
            price, store, url_ok, image = int(ritem["price_nis"]), link_store, True, ritem["image"] or ""
            form["link_url"], form["link_name"] = url, name
        else:
            form["link_url"] = link_in(form["link_url"])  # over 500 is refused below
            url, name, name_he, image = form["link_url"], form["link_name"], "", ""
            store, url_ok = concierge_link_store(db, url)
            price = form_price(form["link_price"])
        need = ["guest_name"] + ([] if reg else ["recipient_name", "street", "city"]) + (
            [] if ritem is not None else ["link_url", "link_name"])
        row_id = None
        if not all(form[k] for k in need):
            flash(_t("form_error", lang), "err")
        elif not url_ok:
            flash(_t("conc_link_err_url", lang), "err")
        elif not 1 <= price <= CONCIERGE_LINK_MAX_NIS:
            flash(_t("conc_link_err_price", lang), "err")
        elif not ob_security.valid_email(form["guest_email"]):
            flash(_t("conc_err_email", lang), "err")
        elif _need_by() is None:
            flash(_t("conc_err_need", lang), "err")
        elif not form["consent"]:
            flash(_t("conc_err_consent", lang), "err")
        else:
            thing = ConciergeLinkItem(id=0, name=name, name_he=name_he, store=store, url=url, price_nis=price, is_link=1,
                                      image=image if image.startswith("https://") else "")
            try:
                with ob_db.write_txn(db):
                    _once(db, form_key)
                    claim_id = None
                    if reg:
                        claim_id, _tok = _reserve_store_item(db, reg["id"], ritem["id"], form["guest_name"],
                                                             form["guest_email"], "", lang,
                                                             days=CONCIERGE_HOLD_DAYS, qty=qty)
                    # the delivery is an estimate unless we know the store
                    row_id = _concierge_insert(db, thing, _concierge_figures([(thing, qty)])[0], qty, form, lang, reg=reg,
                                               claim_id=claim_id, occasion=occ, form_key=form_key)
            except _Abort:
                row_id = None
        if row_id:
            row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (row_id,)).fetchone()
            if reg:
                _mail_order_reserved(db, reg, dict(ritem), form["guest_name"], lang, qty)
            _concierge_mails(db, row_id, _concierge_item_row(db, row), reg)
            track("concierge_link_request")
            return _order_sent(row_id)
    else:
        track("view:concierge_link")
    note0 = form.get("note") if posting or form.get("note") else (_t("send_note_" + occ, lang) if occ != "any" else "")
    if ritem is not None:   # the couple's own gift: its price is known, so the sum is too
        thing = ConciergeLinkItem(price_nis=int(ritem["price_nis"]), store=link_store)
        price, deliv, exact, fee = _concierge_figures([(thing, qty)])[0]
        money = dict(price=price, deliv=deliv, deliv_exact=exact, fee=fee, total=price + deliv + fee, qty=qty,
                     foreign=ob_delivery.is_foreign(link_store),
                     ests={c: _concierge_estimate(price + deliv + fee, c, lang) for c in currencies})
    else:
        money = dict(ests={c: "" for c in currencies})
    return render_template("concierge_link.html", reg=reg, ritem=ritem, occ=occ, link_store=link_store,
                           currencies=currencies, cur0=form.get("currency") or _concierge_default_currency(),
                           **money, form=form, note0=note0, fee_pct=CONCIERGE_FEE_PCT,
                           fee_min=CONCIERGE_FEE_MIN, max_price=CONCIERGE_LINK_MAX_NIS)


def _order_sent(row_id, **kw):
    """After a request: to the thanks page, which finds the order through the visitor's session. A browser that sent none may not
    keep this one either, and would be left in the shop without a word: it goes to the order's own page."""
    session["conc_done"] = row_id
    if app.config["SESSION_COOKIE_NAME"] not in request.cookies:
        return redirect(url_for("concierge_track", token=concierge_track_token(row_id), **kw))
    return redirect(url_for("concierge_thanks", **kw))


@app.route("/concierge/thanks")
def concierge_thanks():
    """Shown after a request: the id lives only in the visitor's session, never in a URL."""
    if not CONCIERGE_ON:
        abort(404)
    db = get_db()
    row = (db.execute("SELECT * FROM concierge_requests WHERE id=?", (session.get("conc_done"),)).fetchone()
           if session.get("conc_done") else None)
    if not row:
        return redirect(url_for("catalog_page"))
    item = _concierge_item_row(db, row)
    rows = concierge_together(db, row)
    store = _concierge_a_foreign_store(db, rows) if len(rows) > 1 else (item["store"] if item else "") or ""
    rest = session.get("conc_rest") or {}   # the gifts of the same basket they give themselves
    return render_template("concierge_thanks.html", row=row, item=item, rows=rows,
                           homes=row["homes"], names=([_concierge_name(db, rows, current_lang())] if row["homes"] else [])
                           + [_concierge_one_name(db, r, current_lang()) for r in rows],
                           foreign=ob_delivery.is_foreign(store), own=bool(row["record_id"]),
                           am=_concierge_amounts_text(_concierge_sum(rows), current_lang(), store),
                           rest_url=rest["url"] if rest.get("id") == row["id"] else "",
                           reg=(db.execute("SELECT id, slug FROM registries WHERE id=?", (row["registry_id"],)).fetchone()
                                if row["registry_id"] else None),
                           just_done=request.args.get("done") == "1", keep=_concierge_keep(db, row), token=concierge_track_token(row["id"]),
                           pay_link=row["pay_link"] if row["status"] == "quoted" and not _concierge_stuck(db, _concierge_due(db, row), current_lang()) else "",
                           pay_line=_concierge_pay_line(db, _concierge_due(db, row), row["pay_by"], current_lang()),
                           pay_asks=_asks_text(row["pay_link"], current_lang()),
                           track_url=url_for("concierge_track", token=concierge_track_token(row["id"])))


# ---- the guest's private tracking page (2026-12-16)
CONCIERGE_STEPS = ("new", "quoted", "paid", "ordered", "delivered")


def _track_signer():
    return URLSafeSerializer(app.secret_key, salt="conc-track")


def concierge_track_token(req_id):
    """The opaque, signed token in a guest's tracking link. Nothing is stored: it is the request id signed with
    the app's secret, so it can't be guessed or changed to see another request."""
    return _track_signer().dumps(int(req_id))


def concierge_track_url(req_id, lang):
    return mail_url("concierge_track", lang, token=concierge_track_token(req_id))


# ---- a guest's private page again, for someone who lost the link (2026-12-23)
def _gift_signer(kind):
    return URLSafeSerializer(app.secret_key, salt="guest-" + kind)


def gift_page_token(claim_id, group_id=None):
    """A second token for a guest's private page. The first one is only kept hashed, so an email sent later can't
    repeat it; this one is the claim's (or basket's) id signed with the app's secret. Only ever emailed to the
    address on the gift, or given to the browser that sent it (_sent_before)."""
    return _gift_signer("basket").dumps(int(group_id)) if group_id else _gift_signer("gift").dumps(int(claim_id))


def gift_page_url(claim_id, group_id, lang):
    return mail_url("guest_basket" if group_id else "guest_manage", lang, token=gift_page_token(claim_id, group_id))


def _row_by_token(db, table, kind, token):
    """The claim or basket behind a private link: the token it was made with, or a signed one. None when neither."""
    row = db.execute("SELECT * FROM %s WHERE token_hash=?" % table, (ob_security.hash_token(token),)).fetchone()
    if row:
        return row
    try:
        return db.execute("SELECT * FROM %s WHERE id=?" % table, (int(_gift_signer(kind).loads(token)),)).fetchone()
    except (BadSignature, TypeError, ValueError):
        return None


def _claim_by_token(db, token):
    return _row_by_token(db, "claims", "gift", token)


def _concierge_cancel_unpaid(db, row, why, whole=False):
    """Cancel a request nothing was paid for: forget the recipient's address, free a registry reservation, log it.
    `whole`: everything asked for with it is being cancelled too, so nothing is left to quote again."""
    db.execute("UPDATE concierge_requests SET status='cancelled', street='', apt='', city='', recipient_phone='',"
               " guest_msg_unread=0, updated_at=datetime('now') WHERE id=?", (row["id"],))
    _concierge_log(db, row["id"], "status:cancelled", why)
    if row["claim_id"]:
        c = db.execute("SELECT status FROM claims WHERE id=?", (row["claim_id"],)).fetchone()
        if c and c["status"] in ("reserved", "reported"):
            _cancel_claim_row(db, row["claim_id"], "owner")
    _own_order_back(db, row)
    return [] if whole else _concierge_one_left(db, row)


def _requote_line(ids):
    """For the operator's email: the gifts asked for with a cancelled one, whose payment link is now for too much."""
    return ("\n\nIt was part of an order of several: %s now needs a new quote (the old payment link was for all of"
            " them)." % ", ".join("#%d" % i for i in ids)) if ids else ""


def parse_eta(value):
    """A typed delivery date as 'YYYY-MM-DD' ('' when empty or not a real date within a year either way)."""
    value = (value or "").strip()[:10]
    try:
        d = datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return ""
    return value if abs((d - il_now().date()).days) <= 366 else ""


def eta_text(value):
    """'2026-12-25' -> '25.12.2026', the way dates are written in Israel (and readable in English)."""
    try:
        return datetime.strptime(value or "", "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return ""


def _eta_passed(row):
    try:
        eta = row["eta_date"] or ""
    except (KeyError, IndexError):
        return False
    return bool(eta) and eta < il_now().date().isoformat()


def _concierge_others(row):
    """What the other gifts paid for together with this one come to, so its new total is the one they'd pay."""
    return sum(_concierge_total(r) for r in _concierge_due(get_db(), row) if r["id"] != row["id"])


def _concierge_same(db, row):
    """The requests a new price is asked and agreed for at once: this one, or every home getting the same gift."""
    return [r for r in _concierge_due(db, row) if r["item_price_nis"] == row["item_price_nis"]] if row["homes"] else [row]


def _concierge_price_question(row, item, lang):
    """When the store's price differs from the quote and nothing is bought yet: the figures the guest is asked to
    agree to on the tracking page (new item price and new total), else None."""
    if item is None or row["status"] not in ("new", "quoted", "paid"):
        return None
    now, n = _concierge_now(row, item), _concierge_qty(row)
    if not now or now == (row["item_price_nis"] or 0):
        return None
    same = _concierge_same(get_db(), row)
    was = _concierge_total(row) + _concierge_others(row)
    total = was + sum(now - (r["item_price_nis"] or 0) + _concierge_refee(r, now) - (r["fee_nis"] or 0) for r in same)
    store = (item["store"] or "").strip() or _t("the_store", lang)
    return dict(new_price=now, total=total, old_total=was, store=store,
                text=tf("conc_track_price_q_many" if n > 1 else "conc_track_price_q", lang, store=store, n=n,
                        new_price=_concierge_money(now), total=_concierge_money(total)),
                yes=tf("conc_track_price_yes", lang, total=_concierge_money(total)))


@app.route("/o/<token>/answer", methods=["POST"])
def concierge_track_answer(token):
    """The guest's answer to a price change: 'yes' moves the request to the new price (the operator is told, and
    told to collect the difference if they had already paid); 'no' cancels an unpaid request, or asks the
    operator to refund a paid one."""
    try:
        req_id = int(_track_signer().loads(token))
    except (BadSignature, TypeError, ValueError):
        abort(404)
    if rate_limited("conc_answer", limit=10, per=600):
        abort(429)
    lang = current_lang()
    answer = request.form.get("answer", "")
    db = get_db()
    back = redirect(url_for("concierge_track", token=token))
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        item = _concierge_item_row(db, row)
        q = _concierge_price_question(row, item, lang)
        try:
            seen = int(request.form.get("price") or 0)
        except ValueError:
            seen = 0
        if q is None or answer not in ("yes", "no") or seen != q["new_price"]:
            flash(_t("conc_track_price_stale", lang), "err")
            return back
        admin = ext_url("admin_concierge_detail", req_id=req_id)
        if answer == "yes":
            for r in _concierge_same(db, row):
                db.execute("UPDATE concierge_requests SET item_price_nis=?, fee_nis=?, updated_at=datetime('now')"
                           " WHERE id=?", (q["new_price"], _concierge_refee(r, q["new_price"]), r["id"]))
            _concierge_log(db, req_id, "guest:price_yes", "Guest agreed to the new price: item ₪%s, total ₪%s" % (
                _concierge_money(q["new_price"]), _concierge_money(q["total"])))
            left = _concierge_new_total(db, req_id, q["old_total"])
            owed = _concierge_settle(db, row, q["old_total"], q["total"])
            extra = ("\n\n" + owed if owed else
                     "\n\nThey say they already paid ₪%s with the link they had. Look for it first: if it's there, ask only for"
                     " the difference." % _concierge_money(q["old_total"]) if left and row["paid_said"] else
                     "\n\nThe payment link you sent was for ₪%s and is off their page: send a new quote." % (
                         _concierge_money(q["old_total"])) if left else "")
            note = ("%s agreed to the new price for #%d: total ₪%s.%s\n\n%s" % (
                row["guest_name"], req_id, _concierge_money(q["total"]), extra, admin))
            if not (left and row["paid_said"]):   # (their page says what happens now)
                flash(_t("conc_track_price_yes_link" if left else "conc_track_price_yes_done", lang), "ok")
        else:
            if paid_or_says(row):
                _concierge_log(db, req_id, "guest:price_no", "Guest declined the new price: refund and cancel")
                note = ("%s declined the new price for #%d and %s, then mark the request"
                        " cancelled.\n\n%s" % (row["guest_name"], req_id, "has already paid: refund them" if row["status"] == "paid"
                                             else "says they paid: see if it came in, give it back", admin))
                flash(_t("conc_track_price_no_paid", lang), "ok")
            else:
                same = _concierge_same(db, row)
                for r in same[1:]:   # the other homes, when it's one gift to several
                    _concierge_cancel_unpaid(db, r, "Guest declined the new price: cancelled", whole=True)
                left = _concierge_cancel_unpaid(db, same[0], "Guest declined the new price: cancelled", whole=len(same) > 1)
                note = "%s declined the new price; #%d is cancelled (nothing was paid).%s\n\n%s" % (
                    row["guest_name"], req_id, _requote_line(left), admin)
                flash(_t("conc_track_price_no_done", lang), "ok")
        to = CONCIERGE_TO or NOTIFY_EMAIL
        if to:
            send_mail(to, "Concierge #%d: the guest answered the price change" % req_id, note,
                      reply_to=row["guest_email"])
    return back


def _track_req_id(token):
    try:
        return int(_track_signer().loads(token))
    except (BadSignature, TypeError, ValueError):
        abort(404)


@app.route("/o/<token>/paid", methods=["POST"])
def concierge_track_paid(token):
    """The guest says they paid (PayPal doesn't tell the site): the operator is asked to look, and the order isn't
    cancelled as unpaid while nobody has."""
    req_id, lang, db = _track_req_id(token), current_lang(), get_db()
    if rate_limited("conc_paid", limit=10, per=600):
        abort(429)
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        due = _concierge_due(db, row)
        first = row["status"] == "quoted" and not row["paid_said"]
        if first:
            for r in due:
                db.execute("UPDATE concierge_requests SET paid_said=? WHERE id=?", (_utc_stamp(), r["id"]))
                _concierge_hold(db, r, _utc_stamp(timedelta(days=CONCIERGE_PAY_DAYS)), "the guest says they paid")
            _concierge_log(db, req_id, "guest:paid", "Guest says they paid ₪%s" % _concierge_money(_concierge_total(_concierge_sum(due))))
    if first:
        _tell_operator("Concierge #%d: %s says they paid" % (req_id, row["guest_name"]),
                       "Check that %s came in for %s, then mark it as paid and order it.\n\n%s" % (
                           _asks_or_total(due), _concierge_name(db, due, "en"),
                           ext_url("admin_concierge_detail", req_id=req_id)), reply_to=row["guest_email"])
        track("concierge_guest_paid")
        flash(_t("conc_paid_done", lang), "ok")
    return redirect(url_for("concierge_track", token=token))


@app.route("/admin/concierge/<int:req_id>/not-paid", methods=["POST"])
@admin_required
def admin_concierge_not_paid(req_id):
    """The guest said they paid, and it isn't there: their page asks for the payment again."""
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        for r in _concierge_due(db, row):
            db.execute("UPDATE concierge_requests SET paid_said='' WHERE id=?", (r["id"],))
        _concierge_log(db, req_id, "note", "The payment didn't arrive")
    flash("Their page asks for the payment again. Write to them below so they know.", "ok")
    return redirect(url_for("admin_concierge_detail", req_id=req_id, _anchor="write"))


@app.route("/o/<token>/cancel", methods=["POST"])
def concierge_track_cancel(token):
    """The guest cancels their own request, only while nothing has been paid (new or quoted, and they didn't say they
    paid). After that the operator has to refund by hand, so the page offers the message box instead."""
    req_id = _track_req_id(token)
    if rate_limited("conc_cancel", limit=10, per=600):
        abort(429)
    lang = current_lang()
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        if row["status"] == "cancelled" or paid_or_says(row):
            flash(_t("conc_track_cancel_no", lang), "err")
            return redirect(url_for("concierge_track", token=token))
        left = _concierge_cancel_unpaid(db, row, "Guest cancelled from their tracking page")
        others = _concierge_rest(db, row)
    to = CONCIERGE_TO or NOTIFY_EMAIL
    if to:
        send_mail(to, "Concierge #%d: the guest cancelled" % req_id,
                  "%s cancelled request #%d from their tracking page (status was %s; nothing was paid).%s" % (
                      row["guest_name"], req_id, row["status"],
                      "\n\nIf you already sent a payment link, you can deactivate it in your payment account."
                      if row["status"] == "quoted" else "") + _requote_line(left) + "\n\n" +
                  ext_url("admin_concierge_detail", req_id=req_id), reply_to=row["guest_email"])
    track("concierge_guest_cancel")
    done = "conc_track_cancel_done" if not others else "homes_off_done" if row["homes"] else "conc_one_off_done"
    flash(_t(done, lang) + (" " + _t("conc_one_off_total", lang) if left else ""), "ok")
    return redirect(url_for("concierge_track", token=token))


@app.route("/o/<token>/message", methods=["POST"])
def concierge_track_message(token):
    """A message from the guest to the operator (a delivery change, a question). It is emailed to the operator
    with the guest as reply-to, kept in the request's history, and puts "the guest wrote" at the top of the
    to-do list until the operator answers."""
    req_id = _track_req_id(token)
    lang = current_lang()
    back = redirect(url_for("concierge_track", token=token) + "#message")
    if is_spam() or rate_limited("conc_msg", limit=5, per=3600):
        flash(_t("conc_track_msg_done", lang), "ok")
        return back
    text = (request.form.get("message") or "").strip()[:1000]
    if not text:
        flash(_t("conc_track_msg_empty", lang), "err")
        return back
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        if row["status"] == "cancelled":
            abort(404)
        db.execute("UPDATE concierge_requests SET guest_msg_unread=1 WHERE id=?", (req_id,))
        _concierge_log(db, req_id, "guest:message", "Guest wrote: " + text)
    to = CONCIERGE_TO or NOTIFY_EMAIL
    if to:
        send_mail(to, "Concierge #%d: message from %s" % (req_id, row["guest_name"]),
                  "%s wrote about request #%d (%s):\n\n%s\n\nReply to this email to answer them.\n\n%s" % (
                      row["guest_name"], req_id, row["status"], text,
                      ext_url("admin_concierge_detail", req_id=req_id)), reply_to=row["guest_email"])
    track("concierge_guest_message")
    flash(_t("conc_track_msg_done", lang), "ok")
    return back


@app.route("/concierge/find", methods=["GET", "POST"])
def concierge_find():
    """A guest who lost our emails types their address and gets one email with the tracking link of every request
    made under it. The page always says the same thing, so it doesn't reveal who has asked us for anything."""
    if not CONCIERGE_ON:
        abort(404)
    lang = current_lang()
    if request.method == "POST":
        db = get_db()
        email = (request.form.get("email") or "").strip()[:200]
        if not is_spam() and not ob_security.valid_email(email):
            flash(_t("conc_find_bad", lang), "err")
            return redirect(url_for("concierge_find"))
        if is_spam() or rate_limited("conc_find", limit=5, per=3600) or _mailed_enough(email):
            flash(_t("conc_find_done", lang), "ok")
            return redirect(url_for("concierge_find"))
        # one line for each order, however many gifts or homes are in it
        rows = db.execute(
            "SELECT * FROM concierge_requests WHERE id IN (SELECT COALESCE(MIN(CASE WHEN status != 'cancelled' THEN id END), MIN(id))"
            " FROM concierge_requests WHERE lower(guest_email)=lower(?) GROUP BY CASE WHEN together THEN together ELSE id END)"
            " ORDER BY id DESC LIMIT 20", (email,)).fetchall()
        if rows:
            lines = ["%s (%s)\n%s" % (_concierge_name(db, concierge_together(db, r), lang), r["created_at"][:10],
                                      concierge_track_url(r["id"], lang)) for r in rows]
            body = tf("conc_find_mail_body", lang, list="\n\n".join(lines))
            send_mail(email, _t("conc_find_mail_subj", lang), body, reply_to=CONCIERGE_TO or NOTIFY_EMAIL,
                      html=mail_html(lang, body))
        track("concierge_find")
        flash(_t("conc_find_done", lang), "ok")
        return redirect(url_for("concierge_find"))
    return render_template("concierge_find.html", can_email=ob_mail.configured())


@app.route("/o/<token>/feedback", methods=["POST"])
def concierge_track_feedback(token):
    """The guest's rating once the gift has arrived; one answer per request (a second one replaces the first)."""
    try:
        req_id = int(_track_signer().loads(token))
    except (BadSignature, TypeError, ValueError):
        abort(404)
    if rate_limited("conc_feedback", limit=10, per=600):
        abort(429)
    lang = current_lang()
    try:
        rating = int(request.form.get("rating") or 0)
    except ValueError:
        rating = 0
    back = redirect(url_for("concierge_track", token=token) + "#feedback")
    if not 1 <= rating <= 5:
        flash(_t("conc_fb_pick", lang), "err")
        return back
    text = " ".join((request.form.get("feedback") or "").split())[:1000]
    public = 1 if request.form.get("public") == "1" and text else 0
    db = get_db()
    with ob_db.write_txn(db):
        n = db.execute("UPDATE concierge_requests SET rating=?, feedback=?, feedback_public=?, feedback_at=datetime('now')"
                       " WHERE id=? AND status='delivered'", (rating, text, public, req_id)).rowcount
        if n:
            _concierge_log(db, req_id, "feedback", "Guest rated the service %d/5%s" % (
                rating, " (may be quoted)" if public else ""))
    if not n:
        abort(404)
    track("concierge_feedback")
    flash(_t("conc_fb_thanks", lang), "ok")
    return back


def _concierge_keep(db, row):
    """What the guest's device remembers of an order (`data-my-gift`): one line for gifts ordered together, for as
    long as one of them is still on."""
    rows, lang = concierge_together(db, row), current_lang()
    if row["status"] == "cancelled" and row["together"]:
        left = db.execute("SELECT * FROM concierge_requests WHERE together=? AND status != 'cancelled' ORDER BY id",
                          (row["together"],)).fetchall()
        row, rows = (left[0], left) if left else (row, rows)
    reg = (db.execute("SELECT * FROM registries WHERE id=?", (row["registry_id"],)).fetchone()
           if row["registry_id"] else None)
    return dict(url=url_for("concierge_track", token=concierge_track_token(row["id"])), reg=row["registry_id"] or "",
                key="o%d" % (row["together"] or row["id"]), was="g%d" % (row["claim_id"] or 0), gone=row["status"] == "cancelled",
                name=_concierge_name(db, rows, "en"), name_he=_concierge_name(db, rows, "he"),
                couple=((pick(reg, "couple_names", lang) or pick(reg, "title", lang)) if reg is not None
                        else "" if row["homes"] else row["recipient_name"] or ""))


def _concierge_again(row, item, token):
    """The order form for the same gift to someone else, with the guest's own details filled in; "" when it can't be ordered."""
    if row["status"] not in ("paid", "ordered", "delivered") or row["record_id"] or concierge_is_link(row) or not concierge_ok(item):
        return ""
    return url_for("concierge_form", slug=catalog_slug(item), again=token)


def _again_details(db):
    """Who the guest of the order named by ?again= is, for a new order's form: only in the browser that sent that order. Its page
    is made to be shared ("anyone with this link"), and shows no email or phone number; elsewhere app.js fills in the name and
    email this device remembers."""
    try:
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (int(_track_signer().loads(request.args.get("again") or "")),)).fetchone()
    except (BadSignature, TypeError, ValueError):
        return {}
    if not row:
        return {}
    own = ("guest_name", "guest_email", "guest_phone", "guest_country") if session.get("conc_done") == row["id"] else ()
    return {k: row[k] for k in own + ("currency",)}


@app.route("/o/<token>")
def concierge_track(token):
    """Where the guest's gift order stands, in their language. Shows no street address or phone number."""
    try:
        req_id = int(_track_signer().loads(token))
    except (BadSignature, TypeError, ValueError):
        abort(404)
    db = get_db()
    row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
    if not row:
        abort(404)
    lang = current_lang()
    item = _concierge_item_row(db, row)
    dates = {r["kind"].split(":", 1)[1]: r["at"] for r in db.execute(
        "SELECT kind, MAX(created_at) AS at FROM concierge_log WHERE request_id=? AND kind LIKE 'status:%'"
        " GROUP BY kind", (req_id,))}
    q = db.execute("SELECT MAX(created_at) FROM concierge_log WHERE request_id=? AND kind='mail:quote'",
                   (req_id,)).fetchone()[0]
    if q and not dates.get("quoted"):
        dates["quoted"] = q
    dates["new"] = row["created_at"]
    cancelled = row["status"] == "cancelled"
    reached = CONCIERGE_STEPS.index(row["status"]) if row["status"] in CONCIERGE_STEPS else 0
    store = ((item["store"] if item is not None else "") or "").strip() or _t("the_store", lang)
    steps = [dict(key=k, label=tf("conc_track_step_" + k, lang, store=store), date=(dates.get(k) or "")[:10],
                  done=not cancelled and i <= reached, now=not cancelled and i == reached)
             for i, k in enumerate(CONCIERGE_STEPS)]
    if row["registry_id"]:
        reg = db.execute("SELECT * FROM registries WHERE id=?", (row["registry_id"],)).fetchone()
        to = tf("conc_track_to_reg", lang, couple=(pick(reg, "couple_names", lang) if reg else "")
                or _t("the_couple", lang))
    else:
        first = (row["recipient_name"] or "").strip()
        city = (ob_packet.city_he(row["city"]) if lang == "he" else "") or row["city"]
        to = tf("conc_track_to_addr", lang, name=first, city=city) if row["city"] else tf(
            "conc_track_to_reg", lang, couple=first)
    due = _concierge_due(db, row)
    stuck = _concierge_stuck(db, due, lang)
    why = stuck.get(row["id"], "")
    claim = db.execute("SELECT thanked, thanks_note FROM claims WHERE id=?", (row["claim_id"] or 0,)).fetchone()

    def stage(r):   # said beside the others once they're on their way: until then they all move together
        it = _concierge_item_row(db, r)
        return tf("conc_track_step_" + r["status"], lang, store=((it["store"] if it is not None else "") or "").strip()
                  or _t("the_store", lang)) if r["status"] in ("ordered", "delivered") else ""

    track("view:concierge_track")
    return render_template("concierge_track.html", row=row, item=item, steps=steps, cancelled=cancelled,
                           to=to, next_key="conc_track_next_" + row["status"] if not cancelled and not stuck else "",
                           token=token, price_q=_concierge_price_question(row, item, lang) if why == "price" else None,
                           want=couple_wants(db, row),
                           said_changed=bool(row["paid_said"] and row["status"] in CONCIERGE_UNPAID and why != "price"
                                             and (row["status"] == "new" or set(stuck.values()) - {"price"})),
                           taken={"gone": "conc_track_taken", "arrived": "conc_track_taken_arrived"}.get(why, ""),
                           eta=format_date(row["eta_date"], lang) if row["status"] == "ordered" else "",
                           conv=concierge_conversation(db, req_id),
                           eta_late=row["status"] == "ordered" and _eta_passed(row),
                           pay_link=row["pay_link"] if row["status"] == "quoted" and not stuck else "",
                           pay_line=_concierge_pay_line(db, due, row["pay_by"], lang) if row["status"] == "quoted" and not stuck else "",
                           pay_asks=_asks_text(row["pay_link"], lang),
                           again=_concierge_again(row, item, token),
                           thanks_note=claim["thanks_note"] if claim is not None and claim["thanked"] else "",
                           keep=_concierge_keep(db, row),
                           others=[dict(name=_concierge_one_name(db, r, lang), stage=stage(r),
                                        note={"price": "conc_track_asking"}.get(stuck[r["id"]], "conc_track_taken_other")
                                        if r["id"] in stuck else "",
                                        url=url_for("concierge_track", token=concierge_track_token(r["id"])))
                                   for r in _concierge_rest(db, row)],
                           due_n=len(due), due_total=_concierge_money(_concierge_total(_concierge_sum(due))),
                           am=_concierge_amounts_text(row, lang, (item["store"] if item is not None else "") or ""))


# ---- admin
@app.route("/admin/concierge")
@admin_required
def admin_concierge():
    db = get_db()
    status, mine = request.args.get("status", ""), request.args.get("mine") == "1"
    sql = ("SELECT r.*, COALESCE(c.name, NULLIF(r.link_name, '')) AS item_name, c.seed_key AS item_seed,"
           " c.price_nis * r.qty AS price_now,"
           " g.slug AS reg_slug, g.couple_names AS couple, " + NO_ADDRESS + " AS no_address,"
           " julianday('now') - julianday(r.created_at) AS age_days,"
           " julianday('now') - julianday(r.updated_at) AS stage_days"
           " FROM concierge_requests r LEFT JOIN catalog_items c ON c.id=r.catalog_id"
           " LEFT JOIN registries g ON g.id=r.registry_id")
    args = ()
    todo = request.args.get("todo") == "1"
    if status in CONCIERGE_STATUSES:
        sql += " WHERE r.status=?"
        args = (status,)
    elif todo:
        sql += " WHERE r.status NOT IN ('delivered', 'cancelled')"
    q = (request.args.get("q") or "").strip()[:100]
    if q:
        like = "%" + q.replace("%", "").replace("_", "") + "%"
        sql += (" AND" if " WHERE " in sql else " WHERE") + (
            " (r.guest_name LIKE ? OR r.guest_email LIKE ? OR r.recipient_name LIKE ? OR r.store_order_ref LIKE ?"
            " OR c.name LIKE ? OR r.link_name LIKE ? OR g.couple_names LIKE ? OR CAST(r.id AS TEXT) = ?)")
        args = tuple(args) + (like,) * 7 + (q.lstrip("#"),)
    rows = [dict(r, flag=concierge_flag(r)) for r in db.execute(sql + " ORDER BY r.id DESC LIMIT 300", args)]
    if todo:
        rows = _concierge_todo(rows)
    me = current_admin()["username"]
    if mine:
        rows = [r for r in rows if r["taken_by"] == me]
    counts = {r["status"]: r["n"] for r in db.execute(
        "SELECT status, COUNT(*) AS n FROM concierge_requests GROUP BY status")}
    return render_template("admin_concierge.html", rows=rows, status=status, statuses=CONCIERGE_STATUSES,
                           counts=counts, todo=todo, todo_n=concierge_todo_count(db), q=q, mine=mine, team=admin_team(db),
                           mine_n=db.execute("SELECT COUNT(*) FROM concierge_requests WHERE taken_by=? AND status NOT IN"
                                             " ('delivered', 'cancelled')", (me,)).fetchone()[0],
                           earn=concierge_earnings(db) if admin_owner() else {}, stats=concierge_stats(db),
                           catalog_slug_of=lambda r: r["item_seed"] or "item-%d" % r["catalog_id"])


def _card_words_kept(db, row):
    """The words for the card of a gift we ordered go with the gift, as any guest's message does: on the couple's overview,
    their thank-yous, the gifts file and the keepsake. Not before it's ordered, when they're emailed to the couple too. Words that
    already came with another gift of the same guest (a basket) stay there alone."""
    words = (row["note"] or "").strip()
    if words and row["claim_id"]:
        db.execute("UPDATE claims SET message=? WHERE id=? AND COALESCE(message, '')='' AND NOT EXISTS (SELECT 1 FROM claims o"
                   " WHERE o.registry_id=claims.registry_id AND o.guest_name=claims.guest_name AND o.message=?"
                   " AND o.status IN ('reserved', 'reported', 'received'))",
                   (words, row["claim_id"], words))


def _card_words_on(db, row):
    """The words for the card are kept on the first of the gifts ordered together. When that one is cancelled they pass to the
    next that isn't ordered yet. (Each of several homes has its own.)"""
    if not row["note"] or row["homes"]:
        return
    rest = _concierge_rest(db, row)
    to = next((r["id"] for r in rest if r["status"] in ("new", "quoted", "paid")), None)
    if to and not any(r["note"] for r in rest):
        db.execute("UPDATE concierge_requests SET note=? WHERE id=?", (row["note"], to))
        db.execute("UPDATE concierge_requests SET note='' WHERE id=?", (row["id"],))


def _concierge_claims_ordered(db, ids):
    """Once registry requests are ordered (`ids`: one order at the store), their reservations become 'reported' (the gifts are
    on their way) exactly as if the guest had reported them, so the couple's dashboard is right and the hold no longer expires.
    The couple gets one email about all of them, and confirms receipt themselves, as with any gift."""
    went = []
    for req_id in ids:
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        claim = db.execute("SELECT * FROM claims WHERE id=?", ((row and row["claim_id"]) or 0,)).fetchone()
        if not claim or claim["status"] not in ("reserved", "expired"):
            continue
        db.execute("UPDATE claims SET status='reported', reported_at=?, late=0, report_note='' WHERE id=?",
                   (datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"), claim["id"]))
        _log_claim_event(db, claim["id"], "reported", "owner", "concierge order")
        _card_words_kept(db, row)
        _concierge_log(db, req_id, "registry", "Registry gift marked as on its way; the couple was emailed")
        item = db.execute("SELECT * FROM registry_items WHERE id=?", (claim["item_id"] or 0,)).fetchone()
        if item is not None:
            went.append((row, claim, item))
    if not went:
        return
    (row, claim, item), many = went[0], "_many" if len(went) > 1 else ""
    reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
    words = next((r["note"] for r, _c, _i in went if (r["note"] or "").strip()), "")
    words = "\n".join(" ".join(x.split()) for x in words.splitlines() if x.strip())[:CONCIERGE_NOTE_MAX]
    givers, store = pool_givers(db, claim["id"]), _concierge_store(db, row)
    notify_owner(db, reg, "mail_order_sent" + many, row["lang"] if row["lang"] in ("en", "he") else "en", to_helpers=True,
                 item=None if many else item, qty=claim["qty"] or 1,
                 items=lambda lg: "\n".join("• " + pick(i, "name", lg) + (" ×%d" % c["qty"] if (c["qty"] or 1) > 1 else "") for _r, c, i in went),
                 name={lg: _givers_text(givers, lg) if givers else claim["guest_name"] for lg in ("en", "he")},
                 line={lg: _ordered_line(row, store, lg, many) for lg in ("en", "he")},
                 note={lg: _t("mail_reported_note", lg).format(note=words) if words else "" for lg in ("en", "he")})


def _concierge_claim_received(db, claim_id):
    """The couple confirmed a registry gift arrived: a concierge request behind it is delivered (the guest has
    just been told by the registry's own "your gift arrived" email, so no second email)."""
    row = db.execute("SELECT * FROM concierge_requests WHERE claim_id=? AND status IN ('paid', 'ordered')",
                     (claim_id,)).fetchone()
    if not row:
        return
    _card_words_kept(db, row)   # (it may have gone from paid to here)
    db.execute("UPDATE concierge_requests SET status='delivered', street='', apt='', city='', recipient_phone='',"
               " updated_at=datetime('now') WHERE id=?", (row["id"],))
    _concierge_log(db, row["id"], "status:delivered",
                   "The couple confirmed it arrived (the guest got the registry's \"your gift arrived\" email)")


def _to_ils_minor(minor, cur):
    """An amount in `cur` minor units as shekel minor units at the site's current rate, or None without a rate."""
    if cur == "ILS":
        return minor
    per100 = ob_money.estimate(10000, cur)  # ₪100 in `cur` minor units
    if not per100:
        return None
    return int(round(minor * 10000 / per100))


def concierge_money_view(row):
    """Bookkeeping for one request: what the guest paid, what the store charged, and roughly what was kept
    (shekels, at today's rate when the guest paid in another currency). Jinja-friendly dict."""
    paid, cur = row["paid_minor"] or 0, row["paid_currency"] or ""
    paid_ils = _to_ils_minor(paid, cur) if paid and cur else None
    store = row["store_paid_nis"] or 0
    kept = (paid_ils // 100 - store) if paid_ils is not None and store else None
    return dict(paid=ob_money.fmt_minor(paid, cur, "en") if paid and cur else "", paid_ils=paid_ils,
                approx=cur not in ("", "ILS"), store=store, kept=kept, fee=row["fee_nis"] or 0,
                recorded=bool(paid and store))


def _store_charge(raw):
    """What a store charged, as typed, in whole shekels ("1,194.90" is 1195); 0 for nothing. Raises ValueError."""
    raw = (raw or "").strip()
    nis = (ob_money.to_minor(ob_money.typed_number(raw) or raw or "0") + 50) // 100
    if nis > 10 ** 7:
        raise ValueError("too much")
    return nis


@app.route("/admin/concierge/<int:req_id>/money", methods=["POST"])
@admin_required
def admin_concierge_money(req_id):
    """Record what the guest paid (in their currency) and what the store charged, for the earnings summary."""
    cur = (request.form.get("paid_currency") or "").upper()
    back = redirect(url_for("admin_concierge_detail", req_id=req_id) + "#money")
    try:
        paid = (request.form.get("paid_amount") or "").strip()
        paid = ob_money.to_minor(ob_money.typed_number(paid) or paid or "0", cur or "ILS")
        store = _store_charge(request.form.get("store_paid_nis"))
    except ValueError:
        flash("Enter the amounts as plain numbers.", "err")
        return back
    if paid and cur not in CONCIERGE_CURRENCIES:
        flash("Choose the currency the guest paid in.", "err")
        return back
    db = get_db()
    with ob_db.write_txn(db):
        n = db.execute("UPDATE concierge_requests SET paid_minor=?, paid_currency=?, store_paid_nis=?,"
                       " updated_at=datetime('now') WHERE id=?", (paid, cur if paid else "", store, req_id)).rowcount
        if n:
            _concierge_log(db, req_id, "money", "Money: guest paid %s, store charged ₪%s" % (
                ob_money.fmt_minor(paid, cur, "en") if paid else "-", _concierge_money(store)))
    if not n:
        abort(404)
    flash("Money saved.", "ok")
    return back


@app.route("/admin/concierge/<int:req_id>/owed-received", methods=["POST"])
@admin_required
def admin_concierge_owed_received(req_id):
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT owed_nis, paid_minor FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        if row["owed_nis"]:
            db.execute("UPDATE concierge_requests SET owed_nis=0, updated_at=datetime('now') WHERE id=?", (req_id,))
            _concierge_log(db, req_id, "owed", "Difference of ₪%s received" % _concierge_money(row["owed_nis"]))
    flash("Difference marked as received: ready to order.%s" % (
        " Add it to what the guest paid, under Money." if row["owed_nis"] and row["paid_minor"] else ""), "ok")
    return redirect(url_for("admin_concierge_detail", req_id=req_id) + "#packet")


def concierge_stats(db, days=90):
    """How the service is doing over the last `days`: requests, how many got to quoted/paid/ordered, cancelled,
    and the median hours from request to the first quote sent from the page."""
    rows = db.execute("SELECT id, status, created_at FROM concierge_requests"
                      " WHERE created_at >= datetime('now', ?)", ("-%d days" % days,)).fetchall()
    if not rows:
        return None
    quotes = [dict(rating=r["rating"], text=r["feedback"], name=r["guest_name"]) for r in db.execute(
        "SELECT rating, feedback, guest_name FROM concierge_requests WHERE feedback_public=1 AND feedback != ''"
        " ORDER BY feedback_at DESC LIMIT 5")]
    reached = {"quoted": 0, "paid": 0, "ordered": 0}
    order = CONCIERGE_STEPS
    for r in rows:
        if r["status"] in order:
            i = order.index(r["status"])
            for k in reached:
                reached[k] += i >= order.index(k)
    firsts = {r["request_id"]: r["at"] for r in db.execute(
        "SELECT request_id, MIN(created_at) AS at FROM concierge_log WHERE kind='mail:quote' GROUP BY request_id")}
    hours = sorted(
        (datetime.strptime(firsts[r["id"]][:19], "%Y-%m-%d %H:%M:%S")
         - datetime.strptime(r["created_at"][:19], "%Y-%m-%d %H:%M:%S")).total_seconds() / 3600
        for r in rows if r["id"] in firsts)
    median = hours[len(hours) // 2] if hours else None
    pct = lambda n: int(round(100.0 * n / len(rows)))  # noqa: E731
    rated = db.execute("SELECT COUNT(*) AS n, AVG(rating) AS avg FROM concierge_requests WHERE rating > 0").fetchone()
    return dict(days=days, n=len(rows), quoted=pct(reached["quoted"]), paid=pct(reached["paid"]),
                ordered=pct(reached["ordered"]), cancelled=sum(r["status"] == "cancelled" for r in rows),
                median_quote_h=None if median is None else round(median, 1),
                rated=rated["n"], rating=None if not rated["n"] else round(rated["avg"], 1), quotes=quotes)


def concierge_earnings(db):
    """Totals for the list page over requests that reached 'ordered' or 'delivered'."""
    rows = db.execute("SELECT * FROM concierge_requests WHERE status IN ('ordered', 'delivered')").fetchall()
    views = [concierge_money_view(r) for r in rows]
    rec = [v for v in views if v["recorded"] and v["kept"] is not None]
    return dict(n=len(rows), fees=sum(v["fee"] for v in views), recorded=len(rec),
                kept=sum(v["kept"] for v in rec), approx=any(v["approx"] for v in rec),
                missing=len(rows) - len(rec))


def money_months(db):
    """[{month, orders, kept, exact, other, total, rows}] newest first, for /admin/money. An order counts in the month it was
    ordered at the store: what's left of the guest's payment after the store's charge, or our fee until both are typed in."""
    out = {}
    def of(m):
        return out.setdefault(m, dict(month=m, orders=0, kept=0, missing=0, other=0, rows=[]))
    for r in db.execute("SELECT r.*, COALESCE((SELECT MIN(l.created_at) FROM concierge_log l WHERE l.request_id=r.id AND"
                        " l.kind='status:ordered'), r.updated_at, r.created_at) AS at FROM concierge_requests r"
                        " WHERE r.status IN ('ordered', 'delivered')"):
        m, v = of(r["at"][:7]), concierge_money_view(r)
        m["orders"] += 1
        m["kept"] += v["fee"] if v["kept"] is None else v["kept"]
        m["missing"] += v["kept"] is None
    for r in db.execute("SELECT * FROM income ORDER BY on_date DESC, id DESC"):
        m = of(r["on_date"][:7])
        m["other"] += r["amount_nis"]
        m["rows"].append(r)
    for m in out.values():
        m["total"] = m["kept"] + m["other"]
        m["name"] = date.fromisoformat(m["month"] + "-01").strftime("%B %Y")
    return sorted(out.values(), key=lambda m: m["month"], reverse=True)


@app.route("/admin/money", methods=["GET", "POST"])
@admin_required
def admin_money():
    """What the site brings in, month by month: our orders by themselves, the rest (affiliate programs, ads) typed in."""
    db = get_db()
    if request.method == "POST":
        if request.form.get("do") == "remove":
            db.execute("DELETE FROM income WHERE id=?", (_row_id(request.form.get("id")),))
            flash("Taken off.", "ok")
            return redirect(url_for("admin_money"))
        source = " ".join((request.form.get("source") or "").split())[:60]
        amount = (request.form.get("amount") or "").strip().replace(",", "")
        try:
            on = date.fromisoformat(request.form.get("on_date") or "")
            ok = bool(source) and amount.isascii() and amount.isdigit() and 0 < int(amount) < 10 ** 7 and 2020 < on.year < 2100
        except ValueError:
            ok = False
        if ok:
            db.execute("INSERT INTO income (on_date, source, amount_nis) VALUES (?,?,?)", (on.isoformat(), source, int(amount)))
        flash("Added." if ok else "Fill in the date, who paid, and a whole number of shekels.", "ok" if ok else "err")
        return redirect(url_for("admin_money"))
    today = il_now().date()
    months = money_months(db)
    waiting = db.execute("SELECT COUNT(*) AS n, COALESCE(SUM(fee_nis), 0) AS fee FROM concierge_requests WHERE status='quoted'").fetchone()
    todo = [r for r in db.execute("SELECT r.*, COALESCE(c.name, r.link_name) AS item_name FROM concierge_requests r LEFT JOIN catalog_items c"
                                  " ON c.id=r.catalog_id WHERE r.status IN ('ordered', 'delivered') ORDER BY r.id DESC")
            if concierge_money_view(r)["kept"] is None]
    clicks = db.execute("SELECT COALESCE(SUM(n), 0) FROM funnel_events WHERE name='handoff_click_tagged' AND day >= ?",
                        (today.replace(day=1).isoformat(),)).fetchone()[0]
    return render_template("admin_money.html", months=months, waiting=waiting, todo=todo, clicks=clicks, today=today.isoformat(),
                           year=today.year, year_total=sum(m["total"] for m in months if m["month"][:4] == str(today.year)))


def source_rows(db):
    """Each link still in use, with what came of it: registries opened, orders for us by those guests or for those couples,
    and our fees on the ones that were paid for."""
    return db.execute(
        "SELECT s.*, (SELECT COUNT(*) FROM registries g JOIN users u ON u.id=g.user_id WHERE u.src=s.id) AS regs,"
        " (SELECT COUNT(*) FROM concierge_requests r WHERE r.status != 'cancelled' AND (r.src=s.id OR r.registry_id IN"
        "  (SELECT g.id FROM registries g JOIN users u ON u.id=g.user_id WHERE u.src=s.id))) AS orders,"
        " (SELECT COALESCE(SUM(r.fee_nis), 0) FROM concierge_requests r WHERE r.status IN ('paid', 'ordered', 'delivered') AND (r.src=s.id"
        "  OR r.registry_id IN (SELECT g.id FROM registries g JOIN users u ON u.id=g.user_id WHERE u.src=s.id))) AS fees"
        " FROM sources s WHERE s.closed=0 ORDER BY s.id DESC").fetchall()


def source_link(row):
    return ext_url("index", **{"from": row["code"]})


@app.route("/admin/sources", methods=["GET", "POST"])
@admin_required
def admin_sources():
    """Links to give to people who send couples and guests, and what each one brought."""
    db = get_db()
    if request.method == "POST":
        if request.form.get("do") == "remove":
            db.execute("UPDATE sources SET closed=1 WHERE id=?", (_row_id(request.form.get("id")),))
            flash("The link still opens the site, but it isn't counted any more.", "ok")
            return redirect(url_for("admin_sources"))
        name = " ".join((request.form.get("name") or "").split())[:60]
        if not name:
            flash("Write who the link is for.", "err")
            return redirect(url_for("admin_sources"))
        code = slugify(name)[:30].strip("-")
        if code == "registry" or db.execute("SELECT 1 FROM sources WHERE code=?", (code,)).fetchone():   # a name in Hebrew, or taken
            code = secrets.token_hex(3)
        db.execute("INSERT INTO sources (code, name) VALUES (?,?)", (code, name))
        flash("The link for %s is ready." % name, "ok")
        return redirect(url_for("admin_sources"))
    return render_template("admin_sources.html", rows=[dict(r, link=source_link(r)) for r in source_rows(db)])


@app.route("/admin/sources/<int:source_id>/qr.svg")
@admin_required
def admin_source_qr(source_id):
    row = get_db().execute("SELECT * FROM sources WHERE id=? AND closed=0", (source_id,)).fetchone()
    if not row:
        abort(404)
    return qr_svg(source_link(row))


def qr_svg(link):
    import segno
    buf = io.BytesIO()
    segno.make(link, error="m").save(buf, kind="svg", scale=6, border=2, dark="#141414")
    resp = app.response_class(buf.getvalue(), mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = "no-store"
    return resp


def utc_to_il(naive_utc):
    """A naive UTC datetime (as SQLite's datetime('now') stores it) in Israel time, naive; UTC+2 without a tz
    database."""
    try:
        from zoneinfo import ZoneInfo
        return naive_utc.replace(tzinfo=timezone.utc).astimezone(ZoneInfo("Asia/Jerusalem")).replace(tzinfo=None)
    except Exception:  # noqa: BLE001
        return naive_utc + timedelta(hours=2)


def il_now():
    """Now in Israel (naive), for the operator's working days."""
    return utc_to_il(datetime.now(timezone.utc).replace(tzinfo=None))


def il_rest_day(d):
    """Shabbos or Yom Tov in Israel (no second day): no automatic emails to the operator, not a working day."""
    note = ob_hebcal.day_note(d)   # (Shabbos Chol Hamoed is noted as Chol Hamoed)
    return d.weekday() == 5 or bool(note) and note[0] in ("shabbos", "yomtov")


def il_rest_now(when=None):
    """Is it Shabbos or Yom Tov in Israel (now), or the eve of it from three in the afternoon? The daily task sends no emails then."""
    when = when or il_now()
    return il_rest_day(when.date()) or when.hour >= 15 and il_rest_day(when.date() + timedelta(days=1))


def il_rest_ahead():
    """How many of the next daily tasks, one after the other, will send nothing: what falls due on those days goes out today."""
    now, n = il_now(), 0
    while il_rest_now(now + timedelta(days=n + 1)):
        n += 1
    return n


def il_working_day(d):
    """Sunday to Thursday, and not Yom Tov: the "one working day" the quote promise counts in."""
    return d.weekday() in (6, 0, 1, 2, 3) and not il_rest_day(d)


def working_days_between(start, end):
    """Working days strictly after `start` and strictly before `end` (dates)."""
    n, d = 0, start + timedelta(days=1)
    while d < end and n < 60:
        n += il_working_day(d)
        d += timedelta(days=1)
    return n


def _quote_overdue(r):
    """True once a whole working day has passed after the request's day (Israel time) with no quote: a request
    on Thursday evening is due by the end of Sunday, and flagged from Monday."""
    try:
        made = utc_to_il(datetime.strptime((r["created_at"] or "")[:19], "%Y-%m-%d %H:%M:%S"))
    except (KeyError, IndexError, TypeError, ValueError):
        return (r["age_days"] or 0) >= CONCIERGE_QUOTE_DAYS
    return working_days_between(made.date(), il_now().date()) >= CONCIERGE_QUOTE_DAYS


# What a request is waiting on, most urgent first: (key, label). The guest is promised a quote within one working
# day; "ordered" with no delivery after a week is worth a look at the store's tracking.
CONCIERGE_FLAG_ORDER = ("reply", "paid", "price", "owed", "order", "ending", "quote", "late", "chase", "track")
CONCIERGE_ENDING_DAYS = 2   # the owner hears this long before the date to pay by
CONCIERGE_QUOTE_DAYS = 1
CONCIERGE_TRACK_DAYS = 7


# reg_address() in SQL, for a request r joined to its registry g: it goes to a couple that hasn't given one
NO_ADDRESS = "(g.id IS NOT NULL AND TRIM(COALESCE(g.delivery_note, '') || COALESCE(g.delivery_note_he, '')) = '')"


def concierge_flag(r):
    """(key, label) for the request's next action, or None when nothing is due. `r` needs status, price_now,
    item_price_nis, age_days, stage_days and no_address (see admin_concierge's query)."""
    flag, by = _concierge_flag(r), r["need_by"] if "need_by" in r.keys() else ""
    return (flag[0], "%s (needed by %s)" % (flag[1], eta_text(by))) if flag and by else flag


def _concierge_flag(r):
    st = r["status"]
    if st in CONCIERGE_CLOSED:
        return None
    try:
        unread = r["guest_msg_unread"]
    except (KeyError, IndexError):
        unread = 0
    if unread:
        return ("reply", "the guest wrote: answer them")
    if st in CONCIERGE_UNPAID and "paid_said" in r.keys() and r["paid_said"]:
        return ("paid", "the guest says they paid: check, then mark it paid")
    if st in ("new", "quoted", "paid") and r["price_now"] and r["price_now"] != r["item_price_nis"]:
        return ("price", "price changed: tell the guest")
    try:
        owed = r["owed_nis"] or 0
    except (KeyError, IndexError):
        owed = 0
    if st == "paid" and owed > 0:
        return ("owed", "₪%s more to collect before ordering" % _concierge_money(owed))
    try:
        no_address = r["no_address"]
    except (KeyError, IndexError):
        no_address = 0
    if st == "paid" and no_address:
        return ("order", "paid, but the couple gave no address: ask them")
    if st == "paid":
        return ("order", "paid: order it")
    if st == "new" and _quote_overdue(r):
        return ("quote", "quote overdue")
    if st == "new":
        return ("quote", "send the quote")
    try:
        by = r["pay_by"]
    except (KeyError, IndexError):
        by = ""
    if st == "quoted" and by and by <= (il_now().date() + timedelta(days=CONCIERGE_ENDING_DAYS)).isoformat():
        return ("ending", "to be paid by %s: mark it paid if the money came in, or it's cancelled" % eta_text(by))
    # with a payment link the site reminds them itself (remind_unpaid_orders), so this waits until that didn't help
    if st == "quoted" and (r["stage_days"] or 0) >= (8 if "pay_link" in r.keys() and r["pay_link"] else 3):
        return ("chase", "no payment yet: follow up?")
    if st == "ordered" and _eta_passed(r):
        return ("late", "due %s and not delivered: chase the store" % eta_text(r["eta_date"]))
    try:
        has_eta = bool(r["eta_date"])
    except (KeyError, IndexError):
        has_eta = False
    if st == "ordered" and not has_eta and (r["stage_days"] or 0) >= CONCIERGE_TRACK_DAYS:
        return ("track", "ordered a week ago: check delivery")
    return None


def _concierge_todo(rows):
    """The flagged ones among `rows`, most urgent first. Gifts asked for together have one quote and one payment, so
    sending that quote, or asking about the payment, is one line for all of them (the first gift's)."""
    rows = [r for r in rows if r["flag"]]
    shared = {}
    for r in sorted(rows, key=lambda r: r["id"]):
        if r["together"] and r["flag"][0] in (("quote", "chase", "ending", "price", "order", "paid") if r["homes"] else ("quote", "chase", "ending", "paid")):
            shared.setdefault((r["together"], r["flag"][0]), []).append(r["id"])
    out = []
    for r in rows:
        ids = shared.get((r["together"], r["flag"][0]), [r["id"]])
        if r["id"] == ids[0]:
            out.append(dict(r, flag=(r["flag"][0], "%s (%d %s)" % (r["flag"][1], len(ids), "homes" if r["homes"] else "gifts"))) if len(ids) > 1 else r)
    return sorted(out, key=lambda r: (CONCIERGE_FLAG_ORDER.index(r["flag"][0]), r["need_by"] or "9"))


def concierge_todo_rows(db):
    """Open requests that need something now, most urgent first, each with its `flag`."""
    rows = db.execute(
        "SELECT r.*, COALESCE(c.name, NULLIF(r.link_name, '')) AS item_name, c.price_nis * r.qty AS price_now,"
        " julianday('now') - julianday(r.created_at) AS age_days, " + NO_ADDRESS + " AS no_address,"
        " julianday('now') - julianday(r.updated_at) AS stage_days"
        " FROM concierge_requests r LEFT JOIN catalog_items c ON c.id=r.catalog_id LEFT JOIN registries g ON g.id=r.registry_id"
        " WHERE r.status NOT IN ('delivered', 'cancelled') ORDER BY r.id").fetchall()
    return _concierge_todo([dict(r, flag=concierge_flag(r)) for r in rows])


def send_concierge_digest(db):
    """One English email to the operator listing what needs doing today (`manage.py concierge-digest`, part of
    `daily`). Nothing is sent when nothing is due. Needs a request context with the public base URL."""
    if not CONCIERGE_ON or il_rest_day(il_now().date()):
        return 0  # nothing automatic on Shabbos or Yom Tov
    rows = concierge_todo_rows(db)
    to = CONCIERGE_TO or NOTIFY_EMAIL
    if not rows or not to:
        return 0
    lines = ["%s: #%d %s (%s)\n%s" % (r["flag"][1].capitalize(), r["id"], (r["item_name"] or "(deleted item)")
                                      + (" x%d" % r["qty"] if r["qty"] > 1 else ""),
                                      r["guest_name"], ext_url("admin_concierge_detail", req_id=r["id"]))
             for r in rows]
    body = ("%d concierge request%s need%s you today:\n\n" % (len(rows), "" if len(rows) == 1 else "s",
                                                                 "s" if len(rows) == 1 else "")
            + "\n\n".join(lines))
    todo = ext_url("admin_concierge", todo=1)
    send_mail(to, "Concierge: %d to do today" % len(rows), body,
              html=ob_mailhtml.safe_html("en", body.split("\n\n"), button=("Open the to-do list", todo),
                                         typed=tuple(r["guest_name"] for r in rows)))
    return len(rows)


def concierge_todo_count(db):
    """How many things need doing now (the admin home and the list's "To do" chip)."""
    return len(concierge_todo_rows(db))


@app.route("/admin/concierge.csv")
@admin_required
def admin_concierge_csv():
    """Every request for bookkeeping: amounts, status and dates; never the recipient's address or phone."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "created_at", "status", "item", "store", "guest_name", "guest_email", "guest_country",
                "quote_currency", "item_nis", "delivery_nis", "fee_nis", "total_nis", "guest_paid", "paid_currency",
                "store_charged_nis", "kept_nis_approx", "store_order_ref", "registry", "quantity", "needed_by"])
    for r in get_db().execute(
            "SELECT r.*, COALESCE(c.name, NULLIF(r.link_name, '')) AS item_name,"
            " COALESCE(c.store, NULLIF(r.link_store, '')) AS store, g.slug AS reg_slug FROM concierge_requests r"
            " LEFT JOIN catalog_items c ON c.id=r.catalog_id LEFT JOIN registries g ON g.id=r.registry_id"
            " ORDER BY r.id"):
        m = concierge_money_view(r)
        w.writerow([csv_safe(x) for x in (
            r["id"], r["created_at"], r["status"], r["item_name"] or "", r["store"] or "", r["guest_name"],
            r["guest_email"], r["guest_country"], r["currency"], r["item_price_nis"], r["delivery_nis"], r["fee_nis"],
            _concierge_total(r), "%.2f" % (r["paid_minor"] / 100) if r["paid_minor"] else "", r["paid_currency"],
            r["store_paid_nis"] or "", "" if m["kept"] is None else m["kept"], r["store_order_ref"],
            r["reg_slug"] or "", r["qty"], r["need_by"])])
    resp = app.response_class(buf.getvalue(), mimetype="text/csv")
    resp.headers["Content-Disposition"] = "attachment; filename=concierge-orders.csv"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/admin/concierge/<int:req_id>")
@admin_required
def admin_concierge_detail(req_id):
    db = get_db()
    row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
    if not row:
        abort(404)
    reg = (db.execute("SELECT * FROM registries WHERE id=?", (row["registry_id"],)).fetchone()
           if row["registry_id"] else None)
    claim = (db.execute("SELECT * FROM claims WHERE id=?", (row["claim_id"],)).fetchone()
             if row["claim_id"] else None)
    item = _concierge_item_row(db, row)
    off_registry = claim is not None and row["status"] in ("new", "quoted", "paid") and not claim["still_wanted"] and db.execute(
        "SELECT 1 FROM registry_items WHERE id=? AND archived=1", (claim["item_id"],)).fetchone() is not None
    return render_template("admin_concierge_detail.html", off_registry=off_registry, team=admin_team(db), me=current_admin()["username"], row=row, reg=reg, claim=claim, item=item,
                           slug=catalog_slug(item) if item and not concierge_is_link(row) else "",
                           is_link=concierge_is_link(row), link_max=CONCIERGE_LINK_MAX_NIS, statuses=CONCIERGE_STATUSES,
                           closed=CONCIERGE_CLOSED, quote=_concierge_quote(db, row), due_n=len(_concierge_due(db, row)),
                           due_total=_concierge_money(_concierge_total(_concierge_sum(_concierge_due(db, row)))),
                           due_asks=_asks_or_total(_concierge_due(db, row)),
                           hold_gone=row["status"] in ("new", "quoted", "paid") and _concierge_hold_gone(db, row),
                           homes=[r for r in concierge_together(db, row)] if row["homes"] else [],
                           together=[dict(id=r["id"], status=r["status"], name=_concierge_one_name(db, r, "en"), note=r["note"],
                                          store=(_concierge_item_row(db, r) or {"store": ""})["store"] or "")
                                     for r in concierge_together(db, row) if r["id"] != row["id"]],
                           am=_concierge_amounts_text(row, "en", (item["store"] if item else "") or ""),
                           total=_concierge_total(row), packet=_concierge_packet(db, row, item, reg),
                           money=concierge_money_view(row), currencies=CONCIERGE_CURRENCIES,
                           ppm_link=concierge_paypalme_link(_concierge_sum(_concierge_due(db, row))), wa_to=wa_number(row["guest_phone"], row["guest_country"]),
                           wa_sure=wa_sure(row["guest_phone"], row["guest_country"]),
                           guest_msg=db.execute("SELECT * FROM concierge_log WHERE request_id=? AND kind='guest:message'"
                                                " ORDER BY id DESC LIMIT 1", (req_id,)).fetchone(),
                           conv=concierge_conversation(db, req_id),
                           reading=(session.get("conc_read") if (session.get("conc_read") or {}).get("id") == req_id
                                    else None),
                           pay_by=eta_text(row["pay_by"]), need_by=eta_text(row["need_by"]),
                           eta=eta_text(row["eta_date"]), eta_late=row["status"] == "ordered" and _eta_passed(row),
                           log=db.execute("SELECT * FROM concierge_log WHERE request_id=? ORDER BY id DESC",
                                          (req_id,)).fetchall(),
                           sent={r["kind"]: r["created_at"] for r in db.execute(
                               "SELECT kind, MAX(created_at) AS created_at FROM concierge_log WHERE request_id=?"
                               " AND kind LIKE 'mail:%' GROUP BY kind", (req_id,))})


@app.route("/admin/concierge/<int:req_id>/link-price", methods=["POST"])
@admin_required
def admin_concierge_link_price(req_id):
    """A link request's price as the store really shows it (the guest typed theirs): the fee follows, and so does a
    known store's delivery charge unless the operator set it by hand. Only before payment; once quoted, send the
    quote again so the guest has the right total."""
    back = redirect(url_for("admin_concierge_detail", req_id=req_id) + "#quote")
    price = form_price(request.form.get("price"))
    if not 1 <= price <= CONCIERGE_LINK_MAX_NIS:
        flash("Enter the store's price in shekels, up to %s." % "{:,}".format(CONCIERGE_LINK_MAX_NIS), "err")
        return back
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        if not concierge_is_link(row) or row["status"] not in ("new", "quoted"):
            flash("Only a link request that isn't paid yet takes a new price here.", "err")
            return back
        # the store's delivery rule can depend on the price (free from ₪X): follow it, unless the operator has
        # already typed the delivery charge by hand (a "delivery" line in the history)
        by_hand = db.execute("SELECT 1 FROM concierge_log WHERE request_id=? AND kind='delivery' LIMIT 1",
                             (req_id,)).fetchone()
        if by_hand:
            deliv, exact = row["delivery_nis"], row["delivery_exact"]
        else:
            deliv, exact = ob_delivery.delivery_quote(row["link_store"], price * _concierge_qty(row), None)
        price *= _concierge_qty(row)   # typed for one, as the store shows it
        was = _concierge_total(_concierge_sum(_concierge_due(db, row)))
        db.execute("UPDATE concierge_requests SET item_price_nis=?, fee_nis=?, delivery_nis=?, delivery_exact=?,"
                   " updated_at=datetime('now') WHERE id=?",
                   (price, concierge_fee(price), deliv, 1 if exact else 0, req_id))
        due = _concierge_due(db, row)
        if len(due) > 1:   # ordered with other gifts: one delivery per store, by what they come to now
            _concierge_share_delivery(db, due)
            deliv, exact = db.execute("SELECT delivery_nis, delivery_exact FROM concierge_requests WHERE id=?",
                                      (req_id,)).fetchone()
        moved = deliv != row["delivery_nis"]
        _concierge_log(db, req_id, "price", "Store price set to ₪%s (was ₪%s)%s" % (
            _concierge_money(price), _concierge_money(row["item_price_nis"]),
            ", delivery ₪%s (was ₪%s)" % (_concierge_money(deliv), _concierge_money(row["delivery_nis"])) if moved else ""))
        left = _concierge_new_total(db, req_id, was)
    flash("Price set to ₪%s%s; the fee and the quote follow it.%s" % (
        _concierge_money(price), (", delivery now ₪%s%s" % (_concierge_money(deliv), "" if exact else " (an estimate)")
                                  if moved else ""),
        REQUOTE_NOTE if left else ""), "ok")
    return back


@app.route("/admin/concierge/<int:req_id>/read-link", methods=["POST"])
@admin_required
def admin_concierge_read_link(req_id):
    """Read a link request's store page once, when the operator asks (a guest's post never fetches anything): the
    name, price and stock the page shows go next to what the guest typed, so a wrong product or a changed price
    shows up before the quote. The page's picture is kept when the request has none. Nothing else changes until
    the operator uses the price. Many stores (KSP) refuse to be read; then open the link by hand."""
    back = redirect(url_for("admin_concierge_detail", req_id=req_id) + "#quote")
    db = get_db()
    row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
    if not row:
        abort(404)
    if not concierge_is_link(row) or not row["link_url"]:
        flash("Only a request from a link has a store page to read.", "err")
        return back
    info = ob_linkinfo.lookup(row["link_url"])
    got = link_prefill(row["link_url"], info)
    if got["status"] != "ok":
        session.pop("conc_read", None)
        flash("Couldn't read the store's page (%s). Open the link and check it yourself." % (
            "the store refused" if info.get("status") in (403, 429) else (info.get("error") or "no product on it")),
            "err")
        return back
    stock = info.get("stock") if info.get("stock") in ("in_stock", "out_of_stock") else ""
    price = got.get("price_nis") or 0
    with ob_db.write_txn(db):
        if got.get("image") and not row["link_image"]:
            db.execute("UPDATE concierge_requests SET link_image=? WHERE id=?", (got["image"], req_id))
        _concierge_log(db, req_id, "read", "Store page read: %s%s%s" % (
            got.get("name") or "", ", ₪%s" % _concierge_money(price) if price else ", no price on it",
            {"in_stock": ", in stock", "out_of_stock": ", out of stock"}.get(stock, "")))
    session["conc_read"] = {"id": req_id, "name": (got.get("name") or "")[:200], "price": price,
                            "converted": got.get("converted_from") or "", "stock": stock}
    flash("Read the store's page: compare it with the request below.", "ok")
    return back


@app.route("/admin/concierge/<int:req_id>/answered", methods=["POST"])
@admin_required
def admin_concierge_answered(req_id):
    """The guest's message was answered outside the site (own email, phone): take it off the to-do list."""
    db = get_db()
    with ob_db.write_txn(db):
        n = db.execute("UPDATE concierge_requests SET guest_msg_unread=0 WHERE id=? AND guest_msg_unread=1",
                       (req_id,)).rowcount
        if n:
            _concierge_log(db, req_id, "answered", "Guest's message marked as answered")
    return redirect(url_for("admin_concierge_detail", req_id=req_id))


# History kinds that are a conversation with the guest, and the prefix each keeps in front of the words.
CONCIERGE_CONV_KINDS = {"guest:message": "Guest wrote: ", "mail:note": "We wrote: "}


def concierge_conversation(db, req_id):
    """The messages between the guest and the operator, oldest first: [{who: 'you'|'us', text, at}]."""
    out = []
    for r in db.execute("SELECT kind, text, created_at FROM concierge_log WHERE request_id=? AND kind IN (?, ?)"
                        " ORDER BY id", (req_id,) + tuple(CONCIERGE_CONV_KINDS)):
        prefix = CONCIERGE_CONV_KINDS[r["kind"]]
        text = r["text"][len(prefix):] if r["text"].startswith(prefix) else r["text"]
        out.append(dict(who="you" if r["kind"] == "guest:message" else "us", text=text, at=r["created_at"][:16]))
    return out


@app.route("/admin/concierge/<int:req_id>/note", methods=["POST"])
@admin_required
def admin_concierge_note(req_id):
    """A free-written email to the guest (an answer to their message, a delay, a question). It goes through the
    outbox with the tracking link, replies come back to the operator, and it appears on the guest's tracking page."""
    text = (request.form.get("text") or "").strip()[:1000]
    back = redirect(url_for("admin_concierge_detail", req_id=req_id) + "#write")
    if not text:
        flash("Write the message first.", "err")
        return back
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        lang = row["lang"] if row["lang"] in ("en", "he") else "en"
        item = _concierge_item_row(db, row)
        name = (pick(item, "name", lang) if item is not None else "") or "#%d" % req_id
        _concierge_send(db, row, tf("conc_note_subj", lang, item=name),
                        tf("conc_note_body", lang, name=row["guest_name"], text=text), "note", "We wrote: " + text)
    flash("Sent to %s." % row["guest_email"], "ok")
    return back


def _concierge_log(db, req_id, kind, text):
    """One line of a request's history (concierge_log, m48). Never the guest's address."""
    limit = 1100 if kind in CONCIERGE_CONV_KINDS else 500  # messages keep their whole text
    who = (session.get("admin") or "") if has_request_context() else ""
    db.execute("INSERT INTO concierge_log (request_id, kind, text, who) VALUES (?,?,?,?)", (req_id, kind, text[:limit], who))


def _concierge_send(db, row, subject, body, kind, note, button=None):
    """Email the guest from the admin page through the normal outbox, replies going to the operator, and log it."""
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    track_url = concierge_track_url(row["id"], lang)
    body += "\n\n" + tf("conc_track_line", lang, link=track_url)
    buttons = [button] if button else []
    buttons.append((_t("conc_track_btn", lang), track_url))
    send_mail(row["guest_email"], subject, body, reply_to=CONCIERGE_TO or NOTIFY_EMAIL,
              html=mail_html(lang, body, button=buttons if len(buttons) > 1 else buttons[0],
                             item=_concierge_item_row(db, row)))
    _concierge_log(db, row["id"], "mail:" + kind, note)
    db.execute("UPDATE concierge_requests SET guest_msg_unread=0 WHERE id=?", (row["id"],))


@app.route("/admin/concierge/<int:req_id>/send-quote", methods=["POST"])
@admin_required
def admin_concierge_send_quote(req_id):
    """Send the quote with the operator's payment link (made in their own payment account; the site only passes
    the link on) and move a new request to 'quoted'."""
    link = (request.form.get("pay_link") or "").strip()
    back = redirect(url_for("admin_concierge_detail", req_id=req_id) + "#quote")
    if not link.startswith("https://") or not valid_http_url(link) or len(link) > 500:
        flash("Paste the payment link (it must start with https://).", "err")
        return back
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        if row["status"] not in ("new", "quoted"):
            flash("This request is already %s: no quote to send." % row["status"], "err")
            return back
        _concierge_quote_out(db, row, link)
    flash("Quote sent to %s." % row["guest_email"], "ok")
    return back


def concierge_wa_text(row, subject, body):
    """The message as sent on WhatsApp: subject, body and the tracking link (WhatsApp shows links as they are)."""
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    return "%s\n\n%s\n\n%s" % (subject, body, tf("conc_track_line", lang, link=concierge_track_url(row["id"], lang)))


@app.route("/admin/concierge/<int:req_id>/whatsapp/<key>", methods=["POST"])
@admin_required
def admin_concierge_whatsapp(req_id, key):
    """Open WhatsApp to the guest with the quote or a stage message filled in, and note it in the history. The
    operator presses send in WhatsApp themself."""
    db = get_db()
    row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
    if not row:
        abort(404)
    number = wa_number(row["guest_phone"], row["guest_country"])
    if not number:
        flash("No usable WhatsApp number on this request.", "err")
        return redirect(url_for("admin_concierge_detail", req_id=req_id))
    if not wa_sure(row["guest_phone"], row["guest_country"]) and request.form.get("number_ok") != number:
        # the text has the order and its link: only to a number the operator has looked at
        flash("Check the number first: +%s is a guess from %s. Tick that it's their number, or ask by email." % (number, row["guest_phone"]), "err")
        return redirect(url_for("admin_concierge_detail", req_id=req_id))
    if key == "quote":
        if row["status"] not in ("new", "quoted"):
            abort(400)
        link = row["pay_link"] or concierge_paypalme_link(_concierge_sum(_concierge_due(db, row))) or "[PAYMENT LINK]"
        q = _concierge_quote(db, row, pay_link=link)
        subject, body, title = q["subject"], q["body"], "quote"
    else:
        item = _concierge_item_row(db, row)
        upd = next((u for u in _concierge_updates(row, item, _concierge_now(row, item)) if u["key"] == key), None)
        if upd is None:
            abort(400)
        subject, body, title = upd["subject"], upd["body"], upd["title"]
    with ob_db.write_txn(db):
        if key == "quote":
            _concierge_quoted(db, _concierge_due(db, row))   # the date in the text they're about to get
        _concierge_log(db, req_id, "wa:" + key, "WhatsApp opened: %s" % title)
        if key == "remind":   # it's for all the gifts of one payment, as by email (_remind_now counts them)
            for r in _concierge_due(db, row):
                if r["id"] != req_id:
                    _concierge_log(db, r["id"], "wa:remind", "Reminded together with #%d" % req_id)
        db.execute("UPDATE concierge_requests SET guest_msg_unread=0 WHERE id=?", (req_id,))
    return redirect("https://wa.me/%s?text=%s" % (number, quote(concierge_wa_text(row, subject, body), safe="")))


@app.route("/admin/concierge/<int:req_id>/send/<key>", methods=["POST"])
@admin_required
def admin_concierge_send_update(req_id, key):
    """Send one of the stage emails the page offers (price changed / ordered / delivered)."""
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        item = _concierge_item_row(db, row)
        upd = next((u for u in _concierge_updates(row, item, _concierge_now(row, item)) if u["key"] == key), None)
        if upd is None:
            flash("That email doesn't apply to this request any more.", "err")
            return redirect(url_for("admin_concierge_detail", req_id=req_id) + "#packet")
        box = _concierge_same_box(db, row)
        if key == "remind":   # one reminder for gifts paid for together
            _concierge_remind(db, row, upd, "Sent: %s" % upd["title"])
        else:
            _concierge_send(db, row, upd["subject"], upd["body"], key, "Sent: %s" % upd["title"])
        if key in ("ordered", "delivered"):
            for r in box:
                if r["id"] != req_id:
                    _concierge_log(db, r["id"], "mail:" + key, "Sent together with #%d" % req_id)
    flash("Sent to %s." % row["guest_email"], "ok")
    return redirect(url_for("admin_concierge_detail", req_id=req_id) + "#update-" + key)


def _concierge_packet(db, row, item, reg):
    """The order packet (2026-12-16): what the operator needs open beside the store's checkout. The plain store
    link is the main button; an affiliate-tagged one is offered separately (and counts no click) because some
    programs don't pay, or forbid, orders the affiliate places themself."""
    url = (item["url"] or "").strip() if item is not None else ""
    if url and not valid_http_url(url):
        url = ""
    tagged = ""
    if url:
        rules = db.execute("SELECT * FROM affiliate_rules WHERE active=1").fetchall()
        if rules:
            final, rule_id = ob_affiliate.tag_url(url, rules)
            if rule_id is not None and final != url and valid_http_url(final):
                tagged = final
    note, contact = "", None
    if reg is not None:
        note = reg_address(reg, "en")
        owner = db.execute("SELECT email FROM users WHERE id=?", (reg["user_id"],)).fetchone()
        contact = dict(couple=reg["couple_names"] or reg["slug"], email=(owner["email"] if owner else "") or "",
                       city=(reg["city"] or "").strip(), city_he=ob_packet.city_he(reg["city"] or ""))
    now_price = _concierge_now(row, item)
    was = row["item_price_nis"] or 0
    closed = row["status"] in CONCIERGE_CLOSED
    cart = [dict(id=r["id"], name=_concierge_one_name(db, r, "en"), price=r["item_price_nis"] or 0, delivery=r["delivery_nis"] or 0,
                 note=r["note"], want=couple_wants(db, r), url=link if valid_http_url(link) else "")
            for r in _concierge_one_cart(db, row) if r["id"] != row["id"] for link in [(_concierge_item_row(db, r)["url"] or "").strip()]]
    want = couple_wants(db, row)
    text = "" if closed else ob_packet.packet_text(row, item, url, note, want)
    if cart:
        text += "\n\nIn the same cart:\n" + "\n".join("#%d %s, ₪%s%s\n%s" % (
            c["id"], c["name"], _concierge_money(c["price"]), "\nThe couple asked for: " + c["want"] if c["want"] else "", c["url"]) for c in cart)
    return dict(
        want=want,
        cart=cart, box=[dict(id=r["id"], name=_concierge_one_name(db, r, "en")) for r in _concierge_came_with(db, row)],   # (or homes)
        url=url, tagged=tagged, fields=[] if closed else ob_packet.fields(row, item), delivery_note=note,
        text=text,
        price_now=now_price, price_was=was, price_changed=bool(item is not None and now_price and now_price != was),
        ready=row["status"] == "paid" and not (row["owed_nis"] or 0), owed=row["owed_nis"] or 0, closed=closed, image=(item["image"] or "") if item is not None else "",
        updates=_concierge_updates(row, item, now_price), contact=contact)


def _concierge_came_with(db, row):
    """The gifts (or homes) still on their way in the same order at the store: gifts may have come in the same delivery."""
    if row["status"] != "ordered" or not row["store_order_ref"]:
        return []
    return [r for r in _concierge_rest(db, row) if (r["status"], r["store_order_ref"]) == ("ordered", row["store_order_ref"])
            and _concierge_store(db, r) == _concierge_store(db, row)]


def concierge_paypalme_link(row):
    """https://paypal.me/<name>/<amount><CUR> for the request's total in the guest's currency (rounded UP to a
    whole unit when converted, so the operator is never short), or "" without OB_CONCIERGE_PAYPALME or a rate."""
    if not CONCIERGE_PAYPALME:
        return ""
    total = _concierge_total(row)
    cur = row["currency"] if row["currency"] in CONCIERGE_CURRENCIES else "ILS"
    if cur == "ILS":
        amount = total
    else:
        est = ob_money.estimate(total * 100, cur)
        if not est:
            return ""
        amount = -(-est // 100)  # ceil to whole units
    return "https://paypal.me/%s/%d%s" % (CONCIERGE_PAYPALME, amount, cur)


def _days_since(stamp):
    try:
        return (datetime.now(timezone.utc).replace(tzinfo=None) - datetime.strptime((stamp or "")[:19], "%Y-%m-%d %H:%M:%S")).days
    except ValueError:
        return 0


REQUOTE_NOTE = " Send a new quote: the payment link the guest had was for the old total, so it's off their page."


def _concierge_updates(row, item, now_price):
    """Copy-ready emails to the guest for this stage, in their language (the quote promises a note when the price
    changes, when the gift is ordered and when it is delivered): a list of {key, title, subject, body}."""
    lang = row["lang"] if row["lang"] in ("en", "he") else "en"
    name = _concierge_item_name(row, item, lang)
    store = ((item["store"] if item is not None else "") or "").strip() or _t("the_store", lang)
    kw = dict(name=row["guest_name"], item=name, store=store)
    out = []
    was = row["item_price_nis"] or 0
    asked = _concierge_price_question(row, item, lang)
    if asked:   # the total is the one their page asks them to agree to
        total = asked["total"]
        est = _concierge_estimate(total, row["currency"], lang)
        approx = _t("conc_mail_approx", lang).format(amount=est, cur=row["currency"]) if est else ""
        k = dict(kw, new_price=_concierge_money(now_price), old_price=_concierge_money(was),
                 total=_concierge_money(total), approx=approx)
        out.append(dict(key="price", title="The price changed",
                        subject=tf("conc_upd_price_subj", lang, **k), body=tf("conc_upd_price_body", lang, **k)))
    due = _concierge_due(get_db(), row)
    if (row["status"] == "quoted" and row["pay_link"] and _days_since(row["updated_at"]) >= 2
            and not _concierge_stuck(get_db(), due, lang)):   # (nobody pays then: see there)
        by = _concierge_pay_line(get_db(), due, row["pay_by"], lang)
        k = dict(kw, item=_concierge_name(get_db(), due, lang), pay_link=row["pay_link"], by="\n\n" + by if by else "",
                 total=_concierge_money(_concierge_total(_concierge_sum(due)))
                 + (tf("conc_mail_asks", lang, amount=_asks_text(row["pay_link"], lang)) if _asks_text(row["pay_link"], lang) else ""))
        out.append(dict(key="remind", title="Payment reminder", subject=tf("conc_upd_remind_subj", lang, **k),
                        body=tf("conc_upd_remind_body", lang, **k)))
    if row["status"] in ("ordered", "delivered"):
        box, many = _concierge_same_box(get_db(), row), ""
        if row["homes"]:
            kw["item"] = _concierge_for_home(get_db(), box, lang)
        elif len(box) > 1:
            many = "_many"
            kw.update(item=_concierge_name(get_db(), box, lang), items="\n".join("• " + _concierge_one_name(get_db(), r, lang) for r in box))
        one = " (one email for %d %s)" % (len(box), "homes" if row["homes"] else "gifts") if len(box) > 1 else ""
    if row["status"] == "ordered":
        ref = tf("conc_upd_ordered_ref", lang, ref=row["store_order_ref"]) if row["store_order_ref"] else ""
        if row["eta_date"]:
            ref += tf("conc_upd_ordered_eta" + many, lang, date=format_date(row["eta_date"], lang))
        out.append(dict(key="ordered", title="It's ordered" + one, subject=tf("conc_upd_ordered%s_subj" % many, lang, **kw),
                        body=tf("conc_upd_ordered%s_body" % many, lang, ref=ref, **kw)))
    if row["status"] == "delivered":
        out.append(dict(key="delivered", title="It's delivered" + one, subject=tf("conc_upd_delivered%s_subj" % many, lang, **kw),
                        body=tf("conc_upd_delivered%s%s_body" % ("_own" if row["record_id"] else "", many), lang, **kw)))
    return out


@app.route("/admin/concierge/<int:req_id>/reprice", methods=["POST"])
@admin_required
def admin_concierge_reprice(req_id):
    """Once the guest has agreed to the store's new price: move the request to the catalog's current price and
    recompute the fee (delivery is kept), so the quote and the packet match what the store will charge."""
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        item = _concierge_item_row(db, row)
        price = _concierge_now(row, item)
        if not price or row["status"] not in ("new", "quoted", "paid"):
            flash("Nothing to update.", "err")
            return redirect(url_for("admin_concierge_detail", req_id=req_id) + "#packet")
        was = _concierge_total(_concierge_sum(_concierge_due(db, row)))
        now = was
        for r in _concierge_same(db, row):
            db.execute("UPDATE concierge_requests SET item_price_nis=?, fee_nis=?, updated_at=datetime('now') WHERE id=?",
                       (price, _concierge_refee(r, price), r["id"]))
            _concierge_log(db, r["id"], "price", "Price moved from ₪%s to ₪%s" % (_concierge_money(r["item_price_nis"]),
                                                                               _concierge_money(price)))
            now += price - (r["item_price_nis"] or 0) + _concierge_refee(r, price) - (r["fee_nis"] or 0)
        left = _concierge_new_total(db, req_id, was)
        owed = _concierge_settle(db, row, was, now)
    flash("The request now uses the new price (₪%s); the quote is updated.%s" % (
        _concierge_money(price), REQUOTE_NOTE if left else " " + owed if owed else ""), "ok")
    return redirect(url_for("admin_concierge_detail", req_id=req_id) + "#packet")


@app.route("/admin/concierge/<int:req_id>/take", methods=["POST"])
@admin_required
def admin_concierge_take(req_id):
    """"I'll handle this one", or let it go. Gifts asked for together go with it."""
    db, me = get_db(), current_admin()["username"]
    row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
    if not row:
        abort(404)
    who = "" if request.form.get("drop") else me
    db.execute("UPDATE concierge_requests SET taken_by=? WHERE id=? OR (together != 0 AND together=?)", (who, req_id, row["together"]))
    return redirect(url_for("admin_concierge_detail", req_id=req_id))


@app.route("/admin/concierge/<int:req_id>/ordered", methods=["POST"])
@admin_required
def admin_concierge_ordered(req_id):
    """The packet's last step: save the store's order number, and what it charged when that's typed in, and mark the
    request ordered, in one go, with the ones that were in the same order: `with` (gifts) or `all` (homes). They share the
    charge by what each was quoted. Later on it corrects the number and the day, for the others of that order too; what the
    store charged is then this one's own share."""
    ref = (request.form.get("store_order_ref") or "").strip()[:200]
    if not ref:
        flash("Enter the store's order number first.", "err")
        return redirect(url_for("admin_concierge_detail", req_id=req_id) + "#packet")
    try:
        cost = _store_charge(request.form.get("store_paid_nis"))
    except ValueError:
        flash("Type what the store charged as a plain number, or leave it empty.", "err")
        return redirect(url_for("admin_concierge_detail", req_id=req_id) + "#packet")
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        if row["status"] in CONCIERGE_CLOSED:
            flash("This request is already %s." % row["status"], "err")
            return redirect(url_for("admin_concierge_detail", req_id=req_id))
        eta, again = parse_eta(request.form.get("eta_date")), row["status"] == "ordered"
        waiting = [r["id"] for r in concierge_together(db, row) if r["status"] == "paid" and r["id"] != req_id] if row["homes"] else []
        picked = {_row_id(x) for x in request.form.getlist("with")}
        box = [r["id"] for r in (_concierge_came_with if again else _concierge_one_cart)(db, row) if r["id"] != req_id]
        more = (box if again else waiting) if row["homes"] and request.form.get("all") else [i for i in box if i in picked]
        ids = [req_id] + more
        quoted = {r["id"]: (r["item_price_nis"] or 0) + (r["delivery_nis"] or 0) for r in concierge_together(db, row)}
        charged = [cost] + [0] * len(more) if again else _share_out(cost, [quoted[i] for i in ids])
        for i, each in zip(ids, charged):
            db.execute("UPDATE concierge_requests SET store_order_ref=?, eta_date=?, status='ordered',"
                       " updated_at=datetime('now') WHERE id=?", (ref, eta, i))
            if each and (each != row["store_paid_nis"] or not again and more):
                db.execute("UPDATE concierge_requests SET store_paid_nis=? WHERE id=?", (each, i))
                _concierge_log(db, i, "money", "Money: store charged ₪%s" % _concierge_money(each))
            _concierge_log(db, i, "status:ordered", "Ordered at the store (order %s%s)" % (
                ref, ", expected by " + eta_text(eta) if eta else ""))
        _concierge_claims_ordered(db, ids)
        left = [r for r in _concierge_rest(db, row) if r["status"] == "paid"]
    if eta and row["need_by"] and eta > row["need_by"]:
        flash("It's needed by %s and the store says %s: write to the guest." % (eta_text(row["need_by"]), eta_text(eta)), "err")
    if again:
        flash("Saved%s (store order %s)." % (" for %d %s" % (len(ids), "homes" if row["homes"] else "gifts") if more else "", ref), "ok")
        return redirect(url_for("admin_concierge_detail", req_id=req_id))
    if len(ids) > 1 and row["homes"]:
        flash("Marked as ordered for %d homes (store order %s)." % (len(ids), ref), "ok")
        return redirect(url_for("admin_concierge_detail", req_id=req_id))
    if waiting:
        flash("#%d is ordered. This is the next home: %d to go." % (req_id, len(waiting)), "ok")
        return redirect(url_for("admin_concierge_detail", req_id=waiting[0], _anchor="packet"))
    flash("%s as ordered (store order %s).%s" % (
        "Marked %d gifts" % len(ids) if len(ids) > 1 else "Marked", ref,
        " Still to order: %s." % ", ".join("#%d %s%s" % (
            r["id"], _concierge_one_name(db, r, "en"), " at " + _concierge_store(db, r) if _concierge_store(db, r) else "") for r in left)
        if left else ""), "ok")
    return redirect(url_for("admin_concierge_detail", req_id=req_id))


@app.route("/admin/concierge/<int:req_id>/status", methods=["POST"])
@admin_required
def admin_concierge_status(req_id):
    status = request.form.get("status", "")
    db = get_db()
    if status not in CONCIERGE_STATUSES:
        abort(400)
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        with_it = [r for r in _concierge_due(db, row) if r["id"] != req_id
                   and r["status"] != status] if status in ("quoted", "paid") and row["status"] in ("new", "quoted") else []
        for r in with_it:   # asked for together: one quote, one payment
            db.execute("UPDATE concierge_requests SET status=?, updated_at=datetime('now') WHERE id=?", (status, r["id"]))
            _concierge_log(db, r["id"], "status:" + status, "Status: %s -> %s, together with #%d" % (r["status"], status, req_id))
        picked = {_row_id(x) for x in request.form.getlist("with")} if status == "delivered" else ()
        came = [r for r in _concierge_came_with(db, row) if r["id"] in picked and not r["homes"]]   # in the same delivery
        for r in came:
            db.execute("UPDATE concierge_requests SET status='delivered', updated_at=datetime('now') WHERE id=?", (r["id"],))
            _concierge_log(db, r["id"], "status:delivered", "Status: ordered -> delivered, together with #%d" % req_id)
        db.execute("UPDATE concierge_requests SET status=?, updated_at=datetime('now') WHERE id=?", (status, req_id))
        gone = [r["id"] for r in [row] + with_it if _concierge_hold_paid(db, r)] if status == "paid" else []
        asked = status == "paid" and row["status"] in CONCIERGE_UNPAID and _ask_address_paid(db, [row] + with_it)
        noted = _note_paid(db, [row] + with_it) if status == "paid" and row["status"] in CONCIERGE_UNPAID else ""
        if status == "quoted" and row["status"] in ("new", "quoted"):   # they sent the quote themselves
            _concierge_quoted(db, _concierge_due(db, row))
        if status != row["status"]:
            _concierge_log(db, req_id, "status:" + status, "Status: %s -> %s" % (row["status"], status))
            if status == "ordered":
                _concierge_claims_ordered(db, [req_id])
        for r in [row] + came if status in CONCIERGE_CLOSED else []:  # the recipient's address is not kept once it's over
            db.execute("UPDATE concierge_requests SET street='', apt='', city='', recipient_phone='' WHERE id=?",
                       (r["id"],))
        if status == "cancelled" and row["claim_id"]:
            c = db.execute("SELECT status FROM claims WHERE id=?", (row["claim_id"],)).fetchone()
            if c and c["status"] in ("reserved", "reported"):
                _cancel_claim_row(db, row["claim_id"], "owner")  # frees the registry item for other guests
        if status == "cancelled":
            _own_order_back(db, row)
        for r in [row] + came if status == "delivered" else []:
            if r["record_id"]:   # on their "Receipts and warranties" from today
                db.execute("UPDATE home_records SET got_on=? WHERE id=?", (il_now().date().isoformat(), r["record_id"]))
        left = _concierge_one_left(db, row) if status == "cancelled" else []
    flash("Status: %s.%s%s%s%s%s" % (
        status, " Also %s, %s together." % (", ".join("#%d" % r["id"] for r in with_it),
                                            "paid for" if status == "paid" else "quoted") if with_it else "",
        " Also %s." % ", ".join("#%d" % r["id"] for r in came) if came else "",
        " Written down: the guest paid %s." % noted if noted else "",
        " The reservation of %s had run out and the gift isn't free any more: write to the guest before you order." % (
            ", ".join("#%d" % i for i in gone)) if gone else "",
        " Send a new quote for %s: the old payment link was for all of them." % ", ".join("#%d" % i for i in left)
        if left else " The couple hasn't given an address, so they were asked again." if asked else ""), "ok")
    return redirect(url_for("admin_concierge_detail", req_id=req_id))


@app.route("/admin/concierge/<int:req_id>/save", methods=["POST"])
@admin_required
def admin_concierge_save(req_id):
    """The note to self, with the store's order number and the day until there's a number (from then on the packet's form has them)."""
    db, f = get_db(), request.form
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        db.execute("UPDATE concierge_requests SET admin_note=?, store_order_ref=?, eta_date=?, updated_at=datetime('now') WHERE id=?",
                   ((f.get("admin_note") or "").strip()[:2000],
                    f["store_order_ref"].strip()[:200] if "store_order_ref" in f else row["store_order_ref"],
                    parse_eta(f["eta_date"]) if "eta_date" in f else row["eta_date"], req_id))
    flash("Saved.", "ok")
    return redirect(url_for("admin_concierge_detail", req_id=req_id))


@app.route("/admin/concierge/<int:req_id>/delivery", methods=["POST"])
@admin_required
def admin_concierge_delivery(req_id):
    """The operator's correction of the delivery charge once the store has said what it charges: recomputes the
    total (it is always item + delivery + fee) and marks the amount as no longer an estimate."""
    raw = ob_money.typed_number(request.form.get("delivery_nis"))
    if not raw or Decimal(raw) > PRICE_MAX_NIS:
        flash("Enter the delivery charge in shekels (0 for free).", "err")
        return redirect(url_for("admin_concierge_detail", req_id=req_id))
    nis = form_price(raw)
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (req_id,)).fetchone()
        if not row:
            abort(404)
        was = _concierge_total(_concierge_sum(_concierge_due(db, row)))
        db.execute("UPDATE concierge_requests SET delivery_nis=?, delivery_exact=1, updated_at=datetime('now')"
                   " WHERE id=?", (nis, req_id))
        _concierge_log(db, req_id, "delivery", "Delivery charge set to ₪%s" % _concierge_money(nis))
        left = _concierge_new_total(db, req_id, was)
    flash("Delivery saved; the total and the quote are updated.%s" % (REQUOTE_NOTE if left else ""), "ok")
    return redirect(url_for("admin_concierge_detail", req_id=req_id))


def concierge_delivery(item):
    """(shekels, exact, free, foreign) for a catalog row, for the item page's box. Jinja global."""
    nis, exact = ob_delivery.delivery_quote(item["store"], item["price_nis"], item)
    return nis, exact, (exact and not nis), ob_delivery.is_foreign(item["store"])


def delivery_info(item):
    """What a guest buying this ONE item should know about the store's delivery charge (ob_delivery.guest_note),
    or None for an item without a store. Jinja global, used by the `delivery_note` card macro."""
    keys = item.keys() if hasattr(item, "keys") else ()
    store = (item["store"] if "store" in keys else "") or ""
    if not store.strip():
        return None
    return ob_delivery.guest_note(store, item["price_nis"] if "price_nis" in keys else 0, item)


app.jinja_env.globals["delivery_info"] = delivery_info


def dear_delivery(item):
    """What the store charges to bring this gift on its own, when that is out of proportion to its price; else 0."""
    return ob_delivery.dear(item["store"], item["price_nis"], item) if item["url"] else 0


app.jinja_env.globals["dear_delivery"] = dear_delivery
app.jinja_env.globals["dear_charge"] = ob_delivery.out_of_proportion

app.jinja_env.globals.update(concierge_ok=concierge_ok, concierge_delivery=concierge_delivery, concierge_fee=concierge_fee, concierge_url=concierge_url,
                             concierge_reg_url=concierge_reg_url, concierge_link_url=concierge_link_url)


def deliver_from_line(reg):
    """"Please time the delivery for 20 March 2027 or later — the couple is not in yet." while the couple's
    optional `deliver_from` date (preferences_json) is still ahead; '' for no date or one that has passed.
    Jinja global."""
    try:
        iso = ((_prefs(reg).get("deliver_from") or "")[:10])
        if date.fromisoformat(iso) <= date.today():
            return ""
    except (ValueError, TypeError, KeyError, IndexError):
        return ""
    lang = current_lang()
    shown = fmt_date(iso, lang)
    heb = ob_hebcal.format_hebrew(iso, lang)
    return tf("deliver_from_line", lang, date=shown + (" (%s)" % heb if heb else ""))



# ---------------------------------------------------------------- comparison pages
# /compare lists every option group with at least two active items; /compare/<group> lines one group's
# items up side by side (tier, then price). Nothing is stored: groups come from catalog_items.option_group.
def compare_groups(db):
    """{slug: [rows]} for every option group with >= 2 active items, rows in tier-then-price order;
    groups ordered by the category order, then slug. One query per request (cached on g)."""
    if not hasattr(g, "_compare_groups"):
        rows = db.execute("SELECT * FROM catalog_items WHERE active=1 AND option_group != ''").fetchall()
        rows.sort(key=lambda r: (_TIER_RANK.get(r["tier"], 1), r["price_nis"] or 0, r["sort"] or 0, r["id"]))
        grouped = {}
        for r in rows:
            grouped.setdefault(r["option_group"], []).append(r)
        cats = list(CATEGORIES)
        grouped = {k: v for k, v in grouped.items() if len(v) > 1}
        order = sorted(grouped, key=lambda k: (cats.index(grouped[k][0]["category"])
                                               if grouped[k][0]["category"] in cats else 99, k))
        g._compare_groups = {k: grouped[k] for k in order}
    return g._compare_groups


def compare_name(slug, lang=None):
    """Display name of an option group: the cmp_name_<slug> string, else the slug title-cased."""
    lang = lang or current_lang()
    key = "cmp_name_" + slug
    name = _t(key, lang)
    return name if name != key else slug.replace("-", " ").replace("_", " ").title()


def compare_intro(slug, lang=None):
    lang = lang or current_lang()
    key = "cmp_intro_" + slug
    txt = _t(key, lang)
    return txt if txt != key else _t("cmp_intro_generic", lang)


def compare_cat(rows):
    """The category a group belongs to: its most common item category."""
    counts = {}
    for r in rows:
        counts[r["category"]] = counts.get(r["category"], 0) + 1
    best = max(counts, key=lambda c: counts[c])
    return best if best in CATEGORIES else "home"


def compare_url(slug):
    return url_for("compare_group", slug=slug)


def _compare_meta(slug, rows, lang):
    prices = [r["price_nis"] for r in rows if r["price_nis"]]
    kw = dict(name=compare_name(slug, lang), n=len(rows))
    if prices and min(prices) != max(prices):
        out = tf("cmp_meta", lang, lo="{:,}".format(min(prices)), hi="{:,}".format(max(prices)), **kw)
    else:
        out = tf("cmp_meta_flat", lang, lo="{:,}".format(prices[0] if prices else 0), **kw)
    return out if len(out) <= 155 else out[:154].rstrip(" ,;:") + "…"


def compare_cards(db, slugs=None, lang=None):
    """Index cards (name, count, price range, cheapest row, category) for option groups `slugs`, in that
    order (default: every group); unknown or single-item groups are skipped."""
    groups = compare_groups(db)
    lang = lang or current_lang()
    cards = []
    for slug in (groups if slugs is None else slugs):
        rows = groups.get(slug)
        if not rows:
            continue
        prices = [r["price_nis"] for r in rows if r["price_nis"]]
        cards.append({"slug": slug, "name": compare_name(slug, lang), "n": len(rows),
                      "lo": min(prices) if prices else 0, "hi": max(prices) if prices else 0,
                      "cheapest": min(rows, key=lambda r: (r["price_nis"] or 10 ** 9, r["id"])),
                      "cat": compare_cat(rows)})
    return cards


@app.route("/compare")
def compare_index():
    """/compare: every group, in sections by category (catalog order), A-Z by name inside a section."""
    lang = current_lang()
    cards = compare_cards(get_db(), lang=lang)
    order = {c: i for i, c in enumerate(CATEGORIES)}
    cards.sort(key=lambda c: (order.get(c["cat"], len(order)), c["name"].casefold()))
    sections = []
    for c in cards:
        if not sections or sections[-1]["cat"] != c["cat"]:
            sections.append({"cat": c["cat"], "label": cat_label(c["cat"], lang), "cards": []})
        sections[-1]["cards"].append(c)
    return render_template("compare_index.html", cards=cards, sections=sections,
                           pic_items=[c["cheapest"] for c in cards])


@app.route("/compare/<slug>")
def compare_group(slug):
    db = get_db()
    lang = current_lang()
    rows = compare_groups(db).get(slug)
    if not rows:
        abort(404)
    cat = compare_cat(rows)
    reg = user_registry()
    have = set()
    if reg:
        have = {r["catalog_id"] for r in db.execute(
            "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
            (reg["id"],))}
    return render_template(
        "compare_group.html", slug=slug, items=rows, name=compare_name(slug, lang), intro=compare_intro(slug, lang),
        cat=cat, guide_obj=ob_guides.BY_SLUG.get(ITEM_GUIDES.get(cat, "")), have=have, has_reg=bool(reg),
        meta_desc=_compare_meta(slug, rows, lang))


# Picture hosts: product pictures are hot-linked, so a page that shows some can open the connection
# early. Images are not CORS fetches, hence plain preconnect with no crossorigin attribute.
PRECONNECT_MAX = 4
_PIC_HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$")


def picture_hosts(*groups, limit=PRECONNECT_MAX):
    """https hosts of the pictures among the rows in `groups` (rows, or nested lists / (key, rows) pairs),
    most frequent first, at most `limit`."""
    counts = {}

    def walk(x):
        if x is None or isinstance(x, (str, bytes)):
            return
        if hasattr(x, "keys"):
            try:
                img = x["image"] if "image" in x.keys() else ""
            except (KeyError, TypeError):
                img = ""
            if img and isinstance(img, str) and img.startswith("https://"):
                host = (urlsplit(img).hostname or "").lower()
                if host and _PIC_HOST_RE.match(host):
                    counts[host] = counts.get(host, 0) + 1
            return
        try:
            for y in x:
                walk(y)
        except TypeError:
            pass

    for grp in groups:
        walk(grp)
    return sorted(counts, key=lambda h: -counts[h])[:limit]  # sorted() is stable: ties keep first-seen order


def preconnect_links(*groups):
    """<link rel="preconnect"> tags for the picture hosts among the rows in `groups` (Jinja global)."""
    return Markup("".join('<link rel="preconnect" href="https://%s">\n' % escape(h) for h in picture_hosts(*groups)))


# Public catalog browsing controls (all server-side, URL-addressable so the
# browser back button and the pending-add-through-signup redirect keep state).
CATALOG_PAGE_SIZE = 24
ITEMS_ADD_PAGE_SIZE = 36   # catalog cards per page on the couple's add-gifts page
MINE_FIND_MIN = 12         # from this many gifts the add-gifts page offers a find box over the couple's own
REG_FIND_MIN = 12          # ...and the registry page offers guests one over its gifts
app.jinja_env.globals["find_synonyms"] = ob_search.page_find_map()   # other spellings for both find boxes (app.js)
CATALOG_PRICE_BANDS = {  # key -> (min inclusive, max exclusive) in NIS
    "under200": (0, 200),
    "200_500": (200, 500),
    "500_1500": (500, 1500),
    "1500plus": (1500, None),
}
CATALOG_SORTS = {
    "": "COALESCE(availability, '') = 'unavailable', category, image = '', sort",   # what no store can sell now comes last
    "price_asc": "price_nis, sort",
    "price_desc": "price_nis DESC, sort",
    "name": "name COLLATE NOCASE",
    "newest": "id DESC",  # 2026-12-07: seed merges append, so the newest items have the highest ids
}


def _affiliate_destination(db, url, owner_uid=None):
    """Tag `url` with the first matching active affiliate rule. When a rule
    applied (and this is a real visitor) count the click on the rule and fire
    `handoff_click_tagged`. A tagged URL that no longer validates falls back
    to the untagged one. The stored URL is never modified."""
    rules = db.execute("SELECT * FROM affiliate_rules WHERE active=1").fetchall()
    if not rules:
        return url
    final, rule_id = ob_affiliate.tag_url(url, rules)
    if rule_id is None or not valid_http_url(final):
        return url
    if not is_bot():
        db.execute("UPDATE affiliate_rules SET clicks = clicks + 1 WHERE id=?", (rule_id,))
    track("handoff_click_tagged", owner_uid=owner_uid)
    return final


@app.route("/go/c/<int:catalog_id>")
def go_catalog(catalog_id):
    """Click-through to a catalog item's store link. The destination is
    always read from the DB, never from the query string (no open redirect),
    and is re-validated even though it was validated on save."""
    db = get_db()
    row = db.execute("SELECT * FROM catalog_items WHERE id=?", (catalog_id,)).fetchone()
    if not row or not valid_http_url(row["url"]):
        abort(404)
    if not is_bot():
        db.execute("UPDATE catalog_items SET clicks = clicks + 1 WHERE id=?", (catalog_id,))
    track("handoff_click")
    return redirect(_affiliate_destination(db, row["url"]), code=302)


@app.route("/go/i/<int:item_id>")
def go_item(item_id):
    db = get_db()
    row = db.execute("SELECT * FROM registry_items WHERE id=?", (item_id,)).fetchone()
    if not row or not valid_http_url(row["url"]):
        abort(404)
    if not is_bot():
        db.execute("UPDATE registry_items SET clicks = clicks + 1 WHERE id=?", (item_id,))
    reg = db.execute("SELECT user_id FROM registries WHERE id=?", (row["registry_id"],)).fetchone()
    owner_uid = reg["user_id"] if reg else None
    track("handoff_click", owner_uid=owner_uid)
    return redirect(_affiliate_destination(db, row["url"], owner_uid=owner_uid), code=302)


@app.route("/go/transfer/<provider>")
def go_transfer(provider):
    """"Sending from abroad?" buttons: a transfer service's home page, tagged by an admin affiliate rule once one
    exists. The destination comes from TRANSFER_SERVICES only, never from the query string."""
    dest = TRANSFER_SERVICES.get(provider)
    if not dest:
        abort(404)
    if not is_bot():
        track("transfer_click")
        if request.args.get("for") == "couple":   # moving their own dollars to Israel
            track("transfer_click_couple")
    return redirect(_affiliate_destination(get_db(), dest), code=302)


# A "direct" affiliate link goes straight to the store (no /go/ redirect), so app.js beacons one of
# these on click instead. Same counting as the GET routes; the CSRF token rides in the beacon body.
@app.route("/go/c/<int:catalog_id>/ping", methods=["POST"])
def go_catalog_ping(catalog_id):
    if rate_limited("go_ping", limit=60, per=600):
        abort(429)
    db = get_db()
    row = db.execute("SELECT * FROM catalog_items WHERE id=?", (catalog_id,)).fetchone()
    if not row or not valid_http_url(row["url"]):
        abort(404)
    if not is_bot():
        db.execute("UPDATE catalog_items SET clicks = clicks + 1 WHERE id=?", (catalog_id,))
    track("handoff_click")
    _affiliate_destination(db, row["url"])
    return "", 204


@app.route("/go/i/<int:item_id>/ping", methods=["POST"])
def go_item_ping(item_id):
    if rate_limited("go_ping", limit=60, per=600):
        abort(429)
    db = get_db()
    row = db.execute("SELECT * FROM registry_items WHERE id=?", (item_id,)).fetchone()
    if not row or not valid_http_url(row["url"]):
        abort(404)
    if not is_bot():
        db.execute("UPDATE registry_items SET clicks = clicks + 1 WHERE id=?", (item_id,))
    reg = db.execute("SELECT user_id FROM registries WHERE id=?", (row["registry_id"],)).fetchone()
    owner_uid = reg["user_id"] if reg else None
    track("handoff_click", owner_uid=owner_uid)
    _affiliate_destination(db, row["url"], owner_uid=owner_uid)
    return "", 204


_FIND_SKIP_WORDS = {"and", "the", "family", "wedding", "registry", "mr", "mrs", "ms", "את", "של", "חתונה"}
_HE_LETTER = re.compile(r"[א-ת]")
# English spellings of the same Jewish name vary (Cohen / Kohen / Kahn, Levi / Levy, Chaya / Haya,
# Dovid / David, Yossi / Yosi): `name_sound` reduces a Latin word to its consonants after folding the
# usual alternatives, so those meet. Used only when the exact search finds nothing.
_SOUND_FOLDS = (("sch", "sh"), ("tz", "z"), ("ts", "z"), ("ch", "h"), ("kh", "h"), ("ck", "k"),
                ("ph", "f"), ("c", "k"), ("q", "k"), ("w", "v"), ("j", "y"))


def name_sound(word):
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return ""
    for a, b in _SOUND_FOLDS:
        w = w.replace(a, b)
    w = re.sub(r"(?<=[aeiouy])h$", "", w)      # Sarah = Sara, Rivkah = Rivka
    w = re.sub(r"y$", "i", w)                     # Levy = Levi, Gurary = Gurari
    skeleton = w[0] + re.sub(r"[aeiou]", "", w[1:])
    return re.sub(r"(.)\1+", r"\1", skeleton)  # Yossi = Yosi, Mendl = Mendel


def _find_by_sound(words):
    """Public registries whose names contain, for every Latin word typed, a word that sounds the same
    (same `name_sound`, at least two letters). Hebrew words still have to appear as typed."""
    wanted = [(w, name_sound(w)) for w in words]
    if not any(_HE_LETTER.search(w) is None and len(s) >= 2 for w, s in wanted):
        return []
    found = []
    for r in get_db().execute("SELECT * FROM registries WHERE visibility='public' ORDER BY " + _FIND_ORDER,
                              {"today": _today().isoformat()}):
        text = " ".join(filter(None, (r["couple_names"], r["couple_names_he"], r["title"], r["title_he"])))
        sounds = {name_sound(t) for t in re.split(r"[\s,&+/.'-]+", text) if t}
        ok = True
        for w, s in wanted:
            if _HE_LETTER.search(w):
                ok = w in text or (w[0] == "ו" and w[1:] in text)
            else:
                ok = len(s) >= 2 and s in sounds  # whole names only: Moshe must not find Mushka
            if not ok:
                break
        if ok:
            found.append(r)
            if len(found) >= 40:
                break
    return found


# Find results: open registries first, the simcha nearest today (either side) at the top, so a guest who types
# "Levi" a week before the wedding sees that couple before last year's. Then open ones without a date (newest
# first), then closed registries. `:today` is the ISO date.
_FIND_ORDER = ("(closed_at IS NOT NULL AND closed_at != ''), "
               "(julianday(event_date) IS NULL), "
               "abs(julianday(event_date) - julianday(:today)), created_at DESC")


def find_registries(q):
    """(public registries for a couple's name, found only by sound, too short to search)."""
    results, close = None, False
    if q:
        # every name typed must appear, in any order: "Sarah Dovid" finds "Sarah & Dovid",
        # "Dovid and Sarah" too, and "שרה ודוד" finds "שרה ודוד" or "שרה & דוד"
        words = [w for w in re.split(r"[\s,&+/]+", q) if w.lower() not in _FIND_SKIP_WORDS and len(w) > 1]
        if not words and len(q) < 2:
            # one letter matched nearly every public registry: ask for a little more instead
            return None, False, True
        sql, params = "SELECT * FROM registries WHERE visibility='public'", {"today": _today().isoformat()}
        for w in (words or [q])[:6]:
            alts = [w] + ([w[1:]] if len(w) > 2 and w[0] == "ו" and _HE_LETTER.match(w[1]) else [])
            ors = []
            for a in alts:
                key = f"w{len(params)}"
                params[key] = "%" + a.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
                for f in ("couple_names", "couple_names_he", "title", "title_he"):
                    ors.append(f"{f} LIKE :{key} ESCAPE '\\'")
            sql += " AND (" + " OR ".join(ors) + ")"
        results = get_db().execute(sql + " ORDER BY " + _FIND_ORDER + " LIMIT 40", params).fetchall()
        if not results and words:
            results = _find_by_sound(words[:6])
            close = bool(results)
    return results, close, False


@app.route("/find")
def find():
    q = (request.args.get("q") or "").strip()
    results, close, too_short = find_registries(q)
    return render_template("find.html", q=q, results=results, close=close, too_short=too_short, typed={},
                           can_email=ob_mail.configured())


LOOKING_DAYS = 30      # an unanswered "someone's looking for you" goes after this
LOOKING_MAX = 4        # names that fit more couples than this are too common to pass on


def _couples_by_name(db, q):
    """Unlisted, open registries whose couple the guest named: two names at least, each of them (or one that sounds the
    same) a whole word of the couple's names, the title or the account's name. [] when it could be too many."""
    words = [w for w in re.split(r"[\s,&+/.'-]+", q) if len(w) > 1 and w.lower() not in _FIND_SKIP_WORDS][:6]
    words = [w[1:] if len(w) > 3 and w[0] == "ו" else w for w in words]
    if len(set(w.lower() for w in words)) < 2:
        return []
    found = []
    for r in db.execute("SELECT r.*, u.name AS account_name FROM registries r JOIN users u ON u.id = r.user_id"
                        " WHERE r.visibility='unlisted' AND r.closed_at IS NULL"):
        text = " ".join(filter(None, (r["couple_names"], r["couple_names_he"], r["title"], r["title_he"], r["account_name"])))
        has = {t.lower() for t in re.split(r"[\s,&+/.'-]+", text) if t}
        has |= {t[1:] for t in has if len(t) > 3 and t[0] == "ו"}
        sounds = {name_sound(t) for t in has if not _HE_LETTER.search(t)}
        if all(w.lower() in has or (not _HE_LETTER.search(w) and len(name_sound(w)) >= 2 and name_sound(w) in sounds)
               for w in words):
            found.append(r)
    return found if len(found) <= LOOKING_MAX else []


@app.route("/find/ask", methods=["POST"])
def find_ask():
    """"Ask the couple for their link": their registry isn't listed, so the guest's name and address go to any couple it
    may be, who can send the link or not. The answer is the same whether or not there is one, so nobody learns from it
    that a couple has a registry."""
    if not ob_mail.configured():
        abort(404)
    db, lang, f = get_db(), current_lang(), request.form
    q = " ".join((f.get("q") or "").split())[:120]
    name = " ".join((f.get("guest_name") or "").split())[:120]
    email = (f.get("guest_email") or "").strip()[:200]
    if is_spam():
        return redirect(url_for("find"))
    two = len([w for w in re.split(r"[\s,&+/]+", q) if len(w) > 1 and w.lower() not in _FIND_SKIP_WORDS]) >= 2
    bad = ("form_error" if not name or not q else "look_two_names" if not two
           else "remind_bad_email" if not ob_security.valid_email(email) else "")
    if bad:
        flash(_t(bad, lang), "err")
        return render_template("find.html", q=q, results=[], close=False, too_short=False, typed=f, can_email=True), 400
    if rate_limited("find_ask", limit=4, per=3600):
        abort(429)
    db.execute("DELETE FROM link_asks WHERE created_at < datetime('now', ?)", ("-%d days" % LOOKING_DAYS,))
    for reg in _couples_by_name(db, q):
        if ob_security.rate_limited(db, "find_ask_reg", str(reg["id"]), 6, 3600):
            continue
        new = db.execute("INSERT OR IGNORE INTO link_asks (registry_id, guest_name, guest_email, lang) VALUES (?,?,?,?)",
                         (reg["id"], name, email.lower(), lang)).rowcount
        if new:   # asking twice writes to them once
            notify_owner(db, reg, "mail_looking", lang, name=name, email=email)
            track("link_ask", owner_uid=reg["user_id"])
    flash(_t("look_done", lang), "ok")
    return redirect(url_for("find"))


@app.route("/registry/looking", methods=["POST"])
@login_required
def link_answer():
    """The couple's answer to a guest looking for them: send the link by email, or leave it."""
    reg = user_registry()
    db, lang = get_db(), current_lang()
    ask = db.execute("SELECT * FROM link_asks WHERE id=? AND registry_id=?",
                     (_row_id(request.form.get("id")), reg["id"] if reg else -1)).fetchone()
    if ask is None:   # answered from another tab, or by a helper
        return redirect(url_for("dashboard"))
    send = request.form.get("do") == "send"
    if send and not (ob_mail.configured() and _mail_host_trusted()):
        flash(_t("look_no_mail", lang), "err")
        return redirect(url_for("dashboard"))
    if db.execute("DELETE FROM link_asks WHERE id=?", (ask["id"],)).rowcount and send:
        link = mail_url("registry", ask["lang"], slug=reg["slug"])
        body = tf("mail_here_body", ask["lang"], link=link)
        send_mail(ask["guest_email"], _t("mail_here_subj", ask["lang"]), body,
                  html=mail_html(ask["lang"], body, button=(_t("mail_here_btn", ask["lang"]), link)))
        flash(tf("look_sent", lang, name=ask["guest_name"]), "ok")
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------- one search for the whole site (2026-12-24)
SEARCH_MAX = 80        # characters of a search that are used
SEARCH_GIFTS = 12      # gift cards on /search ("all" opens the catalog)


def _gift_matches(db, q, limit):
    """(catalog rows, how many match) for the site search: the catalog page's own matching and order."""
    clause, params = ob_search.search_clause(q)
    base = "FROM catalog_items WHERE active=1" + clause
    total = db.execute("SELECT COUNT(*) " + base, params).fetchone()[0]
    rank, rank_params = ob_search.rank_expr(q)
    rows = db.execute("SELECT * " + base + f" ORDER BY {rank + ', ' if rank else ''}{CATALOG_SORTS['']} LIMIT ?",
                      params + rank_params + [limit]).fetchall()
    if total < 3:
        pool = db.execute("SELECT * FROM catalog_items WHERE active=1").fetchall()
        by_id, seen = {r["id"]: r for r in pool}, {r["id"] for r in rows}
        extra = [by_id[i] for i in ob_match.ranked(q, pool, limit=limit) if i not in seen]
        rows = (list(rows) + extra)[:limit]
        total = max(total, len(rows))
    return rows, total


def _text_matcher(q):
    """A test for guides and comparisons: every word of `q` starts a word of the text, in some spelling."""
    words = [[re.compile(r"(?<!\w)" + re.escape(v.lower())) for v in ob_search.word_variants(w)]
             for w in ob_search.terms(q)]
    return lambda text: bool(words) and all(any(v.search(text) for v in vs) for vs in words)


def site_search(q, gifts=SEARCH_GIFTS, couples=4, compares=6, guides=4):
    """Everything on the site for `q`: gifts, public registries, comparisons and guides."""
    db, lang = get_db(), current_lang()
    out = dict(gifts=[], total=0, couples=[], compares=[], guides=[])
    if len(q) < 2 or not re.search(r"\w", q):   # commas alone matched the whole catalog
        return out
    out["gifts"], out["total"] = _gift_matches(db, q, gifts)
    found, by_sound, _short = find_registries(q)
    if found and not (by_sound and out["gifts"]):   # a name that only sounds alike is noise beside real gifts
        out["couples"] = found[:couples]
    hit = _text_matcher(q)
    out["compares"] = [c for c in compare_cards(db, lang=lang)
                       if hit((c["name"] + " " + compare_name(c["slug"], "en")).lower())][:compares]
    out["guides"] = [x for x in ob_guides.GUIDES
                     if hit((x["title"] + " " + x.get("title_he", "") + " " + ob_guides.pick(x, "summary", lang)).lower())][:guides]
    return out


@app.route("/search")
def search_page():
    q = (request.args.get("q") or "").strip()[:SEARCH_MAX]
    found = site_search(q)
    reg = user_registry()
    have = {r["catalog_id"] for r in get_db().execute(
        "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
        (reg["id"],))} if reg else set()
    return render_template("search.html", q=q, found=found, have=have, has_reg=bool(reg),
                           popular=ob_search.POPULAR[current_lang()])


@app.route("/search/suggest")
def search_suggest():
    """What the search box shows while someone types (app.js). Nothing typed is stored."""
    q, lang = (request.args.get("q") or "").strip()[:SEARCH_MAX], current_lang()
    found = site_search(q, gifts=5, couples=3, compares=2, guides=1)
    rows = [dict(kind="couple", label=pick(r, "couple_names", lang) or r["couple_names"], note=_t("find_title", lang),
                 url=url_for("registry", slug=r["slug"])) for r in found["couples"]]
    rows += [dict(kind="gift", label=pick(r, "name", lang), url=item_url(r),
                  note="₪{:,}".format(r["price_nis"]) if r["price_nis"] else "",
                  img=r["image"] if (r["image"] or "").startswith("https://") else "") for r in found["gifts"]]
    rows += [dict(kind="compare", label=c["name"], note=tf("cmp_count", lang, n=c["n"]),
                  url=url_for("compare_group", slug=c["slug"])) for c in found["compares"]]
    rows += [dict(kind="guide", label=ob_guides.pick(x, "title", lang), note=_t("search_guide", lang),
                  url=url_for("guide", slug=x["slug"])) for x in found["guides"]]
    resp = jsonify(q=q, rows=rows, all=tf("search_all", lang, q=q) if rows else _t("search_none", lang),
                   url=url_for("search_page", q=q))
    resp.headers["Cache-Control"] = "private, max-age=120"
    return resp


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        if rate_limited("contact", limit=5, per=600):
            abort(429)
        if is_spam():
            return redirect(url_for("contact"))
        body = (request.form.get("body") or "").strip()
        c_email = (request.form.get("email") or "").strip()[:200]
        bad = "contact_empty" if not body else "contact_email_bad" if c_email and not ob_security.valid_email(c_email) else ""
        if bad:   # the page comes back with what they typed
            flash(_t(bad, current_lang()), "err")
        else:
            c_name = " ".join((request.form.get("name") or "").split())[:120]
            c_topic = " ".join((request.form.get("topic") or "general").split())[:40]
            get_db().execute(
                "INSERT INTO messages (name, email, topic, body) VALUES (?,?,?,?)",
                (c_name, c_email, c_topic, body[:4000]))
            c_from = f"From: {c_name} <{c_email}>"
            send_mail(
                NOTIFY_EMAIL,
                f"OurBayis contact: {c_topic}",
                f"{c_from}\n\n"
                f"{body[:4000]}\n\nAdmin: {ext_url('admin_home')}",
                reply_to=c_email,
                html=ob_mailhtml.safe_html(
                    "en", [c_from, body[:4000]], button=(_t("mail_btn_admin", "en"), ext_url("admin_home")),
                    typed=(c_name, c_email, body[:4000])))
            flash(_t("contact_done" if c_email else "contact_done_noemail", current_lang()), "ok")
            return redirect(url_for("contact"))
    return render_template("contact.html")


# ---------------------------------------------------------------- registry (guest view)
@app.route("/r/<slug>")
def registry(slug):
    db = get_db()
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
    if not reg:
        abort(404)
    is_owner = can_manage(reg)  # the owner or someone helping them
    g.registry_owner_uid = session.get("uid") if is_owner else reg["user_id"]  # don't count their own views
    if reg["display_currency"] in ob_money.CURRENCIES and reg["display_currency"] != "ILS":
        g.display_currency = reg["display_currency"]  # couple's suggested guest currency
    if reg["visibility"] == "draft" and not is_owner and not admin_owner():
        resp = app.make_response(
            render_template("error.html", code=404, draft_not_published=True))
        resp.status_code = 404
        return resp
    if not is_owner and _is_a_visit():
        db.execute("UPDATE registries SET views = views + 1 WHERE id=?", (reg["id"],))
    is_preview = is_owner and request.args.get("preview") == "1"
    if is_preview:
        prefs = _prefs(reg)
        if not prefs.get("previewed_at"):
            prefs["previewed_at"] = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
            db.execute("UPDATE registries SET preferences_json=? WHERE id=?",
                      (json.dumps(prefs), reg["id"]))
    days_to_go = after_days = None
    try:
        days_to_go = (date.fromisoformat(reg["event_date"]) - date.today()).days
        if days_to_go < 0:
            after_days = -days_to_go
        if days_to_go <= 0:
            days_to_go = None
    except (ValueError, TypeError):
        pass
    items = db.execute(
        "SELECT * FROM registry_items WHERE registry_id=? AND archived=0" + item_order(reg),
        (reg["id"],)).fetchall()
    items, any_drop = _with_price_drops(db, items)
    breakdown = item_claim_breakdown(reg["id"])
    claimed = {k: v["committed"] for k, v in breakdown.items()}
    # what a guest can still give comes first; within each half the couple's order stands
    items = sorted(items, key=lambda i: claimed.get(i["id"], 0) >= i["qty_wanted"])
    total = sum(i["qty_wanted"] for i in items)
    done = sum(min(claimed.get(i["id"], 0), i["qty_wanted"]) for i in items)
    bought_item = None
    if request.args.get("bought"):
        bought_item = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=?",
                                 (_row_id(request.args["bought"]), reg["id"])).fetchone()
    remind = None   # "remind me before the simcha": only an open, non-draft registry with a date 3+ days away
    if reg["visibility"] != "draft" and not reg["closed_at"]:
        today, ev = _today(), _event_day(reg["event_date"])
        send_on = reminder_send_on(ev, today) if ev else None
        if send_on:
            remind = dict(event=ev.isoformat(), soon=(ev - today).days < 9, set_for=None)
            tok = (session.get("remind_tokens") or {}).get(slug)
            if tok:   # this browser already set one: say when, and offer the cancel link
                mine = db.execute("SELECT send_on FROM guest_reminders WHERE registry_id=? AND token_hash=?",
                                  (reg["id"], ob_security.hash_token(tok))).fetchone()
                if mine:
                    remind.update(set_for=mine["send_on"], token=tok)
    return render_template("registry.html", reg=reg, items=items, claimed=claimed, remind=remind,
                           can_email=ob_mail.configured(),
                           breakdown=breakdown, is_sample=False, any_drop=any_drop,
                           total=total, done=done, bought_item=bought_item,
                           pay_links=reg_pay_links(reg), days_to_go=days_to_go, after_days=after_days,
                           bank=reg_bank(reg), us=reg_us(reg), cash_ok=reg_cash_ok(reg),
                           is_owner=is_owner, is_preview=is_preview,
                           bracha_sent=request.args.get("bracha") == "sent",
                           price_bands=CATALOG_PRICE_BANDS, room_fills=room_fills_for(items, claimed),
                           asked=shown_questions(db, reg), fit_rate=display_rate(),
                           collecting=set() if is_owner else pools_collecting(db, reg["id"]),
                           reg_find_min=REG_FIND_MIN, noindex=(reg["visibility"] != "public"),
                           cal=simcha_cal(reg, current_lang()) if remind else None)


# ---------------------------------------------------------------- a gift that isn't on the registry (2026-12-25)
ELSE_MAX = 24


def else_ok(reg):
    """May a guest pick something for this couple that isn't on their registry? We order it, so the couple's address is
    never shown. Off when the couple said "only gifts from our registry". Jinja global."""
    return bool(CONCIERGE_ON and reg["visibility"] != "draft" and not reg["closed_at"] and not _prefs(reg).get("no_else"))


def _else_taken(db, reg_id):
    """Catalog ids not to offer: what's on the registry, given or not, and what other guests already picked this way."""
    given = item_claim_breakdown(reg_id)
    return {r["catalog_id"] for r in db.execute(
        "SELECT id, catalog_id, archived FROM registry_items WHERE registry_id=? AND archived IN (0, 3)"
        " AND catalog_id IS NOT NULL", (reg_id,))
        if r["archived"] == 0 or (given.get(r["id"]) or _blank_breakdown())["committed"]}


@app.route("/r/<slug>/something-else")
def gift_else(slug):
    """Gifts from the catalog for a couple, for a guest who found nothing on the registry. Each opens the order form."""
    db = get_db()
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
    if not reg or reg["visibility"] == "draft":
        abort(404)
    if not else_ok(reg):
        return redirect(url_for("registry", slug=slug))
    if reg["display_currency"] in ob_money.CURRENCIES and reg["display_currency"] != "ILS":
        g.display_currency = reg["display_currency"]
    q = " ".join((request.args.get("q") or "").split())[:SEARCH_MAX]
    off = _else_taken(db, reg["id"])
    rows = _gift_matches(db, q, ELSE_MAX * 3)[0] if len(q) > 1 else send_items(
        db, "wedding" if reg["event_type"] in ("wedding", "engagement") else "home")
    items = [r for r in rows if concierge_ok(r) and r["id"] not in off][:ELSE_MAX]
    track("view:something_else")
    sets = [] if q else gift_sets(db, off=off)[:SETS_SHOWN]
    return render_template("gift_else.html", reg=reg, items=items, q=q, sets=sets)


def _else_registry(db, item, src):
    """The registry named by to= when this catalog item may be sent there as something else, else None."""
    slug = (src.get("to") or "").strip()[:80]
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (current_slug(db, slug),)).fetchone() if slug else None
    return reg if reg and else_ok(reg) else None


def _else_reserve(db, reg_id, item, name, email, lang):
    """Inside the order's transaction: the gift as a row of the registry that never shows on it (archived=3), taken by this
    guest, so the couple's gifts, thank-yous and our order treat it like any other. Returns (claim id, the row)."""
    reg = db.execute("SELECT * FROM registries WHERE id=?", (reg_id,)).fetchone()
    if not else_ok(reg) or item["id"] in _else_taken(db, reg_id):
        flash(_t("else_gone", lang), "err")
        raise _Abort()
    rid = _copy_catalog_item(db, reg_id, item)
    db.execute("UPDATE registry_items SET archived=3 WHERE id=?", (rid,))
    ritem = db.execute("SELECT * FROM registry_items WHERE id=?", (rid,)).fetchone()
    claim_id, _tok = _insert_claim(db, reg_id, rid, name, email, "", 1, "item", None, None, int(item["price_nis"]) * 100,
                                   None, lang, CONCIERGE_HOLD_DAYS)
    return claim_id, ritem


# ---------------------------------------------------------------- gift sets (2026-12-25)
SETS_SHOWN = 3   # beside other gifts; /sets has them all


def gift_sets(db, occ=None, off=()):
    """The sets a guest can order today: [{slug, name, line, goods, price, pics}]. `off`: catalog ids to leave out (what the
    couple already has). A set is shown while it has ob_sets.MIN_GOODS gifts."""
    if not CONCIERGE_ON:
        return []
    lang, out = current_lang(), []
    sets = ob_sets.for_occasion(occ)
    keys = [k for s in sets for k in s["keys"]]
    rows = {r["seed_key"]: r for r in db.execute(
        "SELECT * FROM catalog_items WHERE seed_key IN (%s)" % ",".join("?" * len(keys)), keys)} if keys else {}
    for s in sets:
        goods = [rows[k] for k in s["keys"] if k in rows and concierge_ok(rows[k]) and rows[k]["id"] not in off]
        if len(goods) >= ob_sets.MIN_GOODS:
            whole = len(goods) == len(s["keys"])   # the line names what's in it, so not when something is missing
            out.append(dict(slug=s["slug"], name=pick(s, "name", lang), line=pick(s, "line", lang) if whole else "", goods=goods,
                            price=sum(r["price_nis"] for r in goods), pics=[r for r in goods if r["image"]][:4]))
    return out


def _set_for(db, slug, src):
    """(the set, the registry it is for or None) of a set's pages. 404 without such a set today; for a couple that already
    has most of it, a redirect to the gifts that are left."""
    if slug not in ob_sets.BY_SLUG:
        abort(404)
    wanted = (src.get("to") or "").strip()[:80]
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (current_slug(db, wanted),)).fetchone() if wanted else None
    reg = reg if reg and else_ok(reg) else None
    s = next((x for x in gift_sets(db, off=_else_taken(db, reg["id"]) if reg else ()) if x["slug"] == slug), None)
    if s is None:
        if reg:
            abort(redirect(url_for("gift_else", slug=reg["slug"])))
        abort(404)
    return s, reg


@app.route("/sets")
def sets_index():
    """Every gift set."""
    if not CONCIERGE_ON:
        abort(404)
    return render_template("sets.html", sets=gift_sets(get_db()))


@app.route("/sets/<slug>")
def gift_set(slug):
    """One set: its gifts, each of which can be left out, and the button to have us order it. ?to= is a couple's registry."""
    db, lang = get_db(), current_lang()
    s, reg = _set_for(db, slug, request.args)
    picked = _set_picked(s, request.args)
    more = [x for x in gift_sets(db, off=_else_taken(db, reg["id"]) if reg else ()) if x["slug"] != slug]
    return render_template("gift_set.html", s=s, reg=reg, picked={r["id"] for r in picked}, more=more[:SETS_SHOWN],
                           noindex=bool(reg), meta_desc=s["line"] or _t("sets_meta", lang))


def _set_picked(s, src):
    """The gifts of a set that were left ticked; all of them when the form says nothing."""
    ids = {_row_id(v) for v in src.getlist("item")}
    return [r for r in s["goods"] if r["id"] in ids] if ids or src.get("pick") else s["goods"]


@app.route("/sets/<slug>/order", methods=["GET", "POST"])
def set_order(slug):
    """The full price of a set and who it's from and for, as for a basket we order. One request row per gift, one fee."""
    db, lang = get_db(), current_lang()
    s, reg = _set_for(db, slug, request.values)
    typed = _concierge_typed()   # sent on from the page of friends giving it together, not a finished request
    posting = request.method == "POST" and typed is None
    form_key = sent_key()
    was = _sent_before(db, form_key)
    if was:
        return _basket_done(was)   # the same form sent twice
    goods = _set_picked(s, request.values)
    gone = len(goods) < len({v for v in request.values.getlist("item") if v})
    here = dict(slug=slug, to=reg["slug"] if reg else None)
    if not goods:
        flash(_t("left_order_gone" if gone else "left_order_pick", lang), "err")
        return redirect(url_for("gift_set", **here))
    caps = dict(guest_name=120, guest_email=200, guest_phone=40, guest_country=80, recipient_name=160, street=160, apt=80,
                city=80, recipient_phone=40, note=CONCIERGE_NOTE_MAX)
    form = dict({k: (request.form.get(k) or "").strip()[:n] for k, n in caps.items()}, **(typed or {}))

    def page(status=200):
        return render_template("basket_order.html", reg=reg, gset=s, here=here, lines=[], rest_names=[], form=form,
                               note0=form["note"], consent=bool(request.form.get("consent")), noindex=True,
                               **_concierge_sum_page([dict(item=r, order=r, qty=1) for r in goods], one_fee=True, reg=reg)), status

    if gone:
        flash(_t("left_order_gone", lang), "err")
    if not posting or gone:
        return page(409 if posting else 200)
    if is_spam():
        return redirect(url_for("gift_set", **here))
    if rate_limited("concierge", limit=5, per=600):
        abort(429)
    need = ["guest_name"] + ([] if reg else ["recipient_name", "street", "city"])
    bad = ("form_error" if not all(form[k] for k in need) else
           "conc_err_email" if not ob_security.valid_email(form["guest_email"]) else
           "conc_err_need" if _need_by() is None else "conc_err_consent" if not request.form.get("consent") else None)
    if bad:
        flash(_t(bad, lang), "err")
        return page(400)
    form["currency"] = _concierge_currency()
    made, rows = [], []
    try:
        with ob_db.write_txn(db):
            _once(db, form_key)
            for r, figures in zip(goods, _concierge_figures([(r, 1) for r in goods], one_fee=True)):
                claim_id = None
                if reg:
                    claim_id, ritem = _else_reserve(db, reg["id"], r, form["guest_name"], form["guest_email"], lang)
                    rows.append(dict(claim=db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone(), item=ritem))
                made.append(_concierge_insert(db, r, figures, 1, dict(form, note="" if made else form["note"]), lang, reg=reg,
                                              claim_id=claim_id, one_fee=1, together=made[0] if made else 0, form_key=form_key))
            if len(made) > 1:
                db.execute("UPDATE concierge_requests SET together=? WHERE id=?", (made[0], made[0]))
    except _Abort:   # someone was quicker with one of them; the message is flashed
        return redirect(url_for("gift_set", **here))
    if reg:
        _mail_set_reserved(db, reg, rows, form["guest_name"], lang)
    if len(made) > 1:
        _concierge_mails_many(db, made[0], reg)
    else:
        _concierge_mails(db, made[0], goods[0], reg)
    for _ in made:
        track("concierge_request")
    track("concierge_set")
    session.pop("conc_rest", None)
    return _order_sent(made[0])


def _mail_set_reserved(db, reg, rows, name, lang):
    """The couple's one email about a set a guest gave them, as _mail_order_reserved for a single gift."""
    if len(rows) == 1:
        return _mail_order_reserved(db, reg, rows[0]["item"], name, lang, other=True)
    notify_owner(db, reg, "mail_other_set", lang, to_helpers=True, items=lambda lg: _basket_list(rows, lg), n=len(rows),
                 name=name, note=_ask_address(reg))


# ---------------------------------------------------------------- one gift to several homes (2026-12-26)
HOMES_NIS = (40, 400)   # what's shown first: a gift people send to a whole list


def _homes_typed(drop=""):
    """The homes in the form: its rows, without the one whose "Remove" was pressed, then a pasted list."""
    cols = {k: request.form.getlist("h_" + k)[:ob_homes.MAX * 2] for k in ob_homes.FIELDS}
    rows = [ob_homes.clean({k: v[i] if i < len(v) else "" for k, v in cols.items()}) for i in range(len(cols["name"])) if str(i) != drop]
    return ob_homes.tidy(rows + ob_homes.parse(ob_match.chat_text(request.form.get("paste"))))


@app.route("/send/several")
def homes_page():
    """Pick what everyone gets."""
    if not CONCIERGE_ON:
        abort(404)
    low, high = HOMES_NIS
    goods = [r for r in send_items(get_db(), "several", low, high) if concierge_ok(r)]
    track("view:homes")
    return render_template("homes.html", items=goods, max=ob_homes.MAX)


@app.route("/send/several/<slug>", methods=["GET", "POST"])
def homes_form(slug):
    """The homes, then the total and who it's from. One order row for each home, paid for together."""
    if not CONCIERGE_ON:
        abort(404)
    db, lang = get_db(), current_lang()
    item = _catalog_by_slug(db, slug)
    if not item or not concierge_ok(item):
        abort(404)
    do = request.form.get("do") if request.method == "POST" else ""
    form_key = sent_key()
    was = do == "send" and _sent_before(db, form_key)
    if was:
        return _basket_done(was)   # the same form sent twice
    do, _, drop = (do or "").partition("-")   # "drop-2": take the third row off
    homes = ob_homes.tidy(ob_homes.unpack(request.form.get("list"))) if do in ("send", "edit") else _homes_typed(drop)
    caps = dict(guest_name=120, guest_email=200, guest_phone=40, guest_country=80, note=CONCIERGE_NOTE_MAX)
    form = {k: (request.form.get(k) or "").strip()[:n] for k, n in caps.items()}

    def page(step, bad=(), status=200):
        kw = dict(item=item, slug=catalog_slug(item), step=step, homes=homes, bad=bad, max=ob_homes.MAX, packed=ob_homes.pack(homes),
                  empty=max(1 if do == "more" else 0, 2 - len(homes)), form=form, note0=form["note"], noindex=True,
                  consent=bool(request.form.get("consent")), form_key=(request.form.get("form_key") or "")[:80] or ob_security.new_token())
        if step == 2:
            money = _homes_figures(item, len(homes))
            price, deliv, fee = (sum(m[i] for m in money) for i in (0, 1, 3))
            total, cur = price + deliv + fee, _concierge_currencies()
            kw.update(price=price, deliv=deliv, fee=fee, total=total, deliv_exact=money[0][2], currencies=cur,
                      cur0=_concierge_currency(), foreign=ob_delivery.is_foreign(item["store"]),
                      pay_now=_pay_now_ok([item], money[0][2], total),
                      ests={c: _concierge_estimate(total, c, lang) for c in cur})
        return render_template("homes_form.html", **kw), status

    if not do or do in ("more", "edit", "drop"):
        return page(1)
    bad = [i for i, r in enumerate(homes) if ob_homes.missing(r)]
    why = ("homes_err_none" if len(homes) < 2 else "homes_err_many" if len(homes) > ob_homes.MAX else "homes_err_missing" if bad else "")
    if why:
        flash(tf(why, lang, n=ob_homes.MAX), "err")
        homes.sort(key=lambda r: not ob_homes.missing(r))   # the ones to finish first, at the top
        return page(1, range(len(bad)), 400)
    if do != "send":
        return page(2)
    if is_spam():
        return redirect(url_for("homes_form", slug=slug))
    if rate_limited("concierge", limit=5, per=600):
        abort(429)
    why = ("form_error" if not form["guest_name"] else "conc_err_email" if not ob_security.valid_email(form["guest_email"]) else
           "conc_err_need" if _need_by() is None else "conc_err_consent" if not request.form.get("consent") else "")
    if why:
        flash(_t(why, lang), "err")
        return page(2, status=400)
    form["currency"] = _concierge_currency()
    made = []
    with ob_db.write_txn(db):
        _once(db, form_key)
        for r, figures in zip(homes, _homes_figures(item, len(homes))):
            made.append(_concierge_insert(db, item, figures, 1, dict(form, recipient_name=r["name"], street=r["street"], apt=r["apt"],
                                                                    city=r["city"], recipient_phone=r["phone"]), lang, homes=1,
                                          together=made[0] if made else 0, form_key=form_key))
        db.execute("UPDATE concierge_requests SET together=? WHERE id=?", (made[0], made[0]))
    _concierge_mails_many(db, made[0], None)
    track("concierge_request")
    track("concierge_homes")
    session.pop("conc_rest", None)
    return _order_sent(made[0])


# ---------------------------------------------------------------- remember a simcha (2026-12-26)
# Someone tells us a date they don't want to miss, and gets one email about it three weeks before, every year for a birthday or
# an anniversary (by the Hebrew date). Anyone can type anyone's address, so nothing is sent until the person presses "yes" on
# the page the first email links to, and that email repeats nothing that was typed.
DATE_KINDS = {"birthday": "any", "anniversary": "any", "wedding": "wedding", "bar": "bar", "baby": "any", "home": "home", "other": "any"}   # -> /send/for/<occ>
DATE_YEARLY = ("birthday", "anniversary")
DATE_BEFORE = 21        # days: time to choose, order and deliver
DATE_LEAST = 5          # nearer than this there's nothing left to remind of
DATE_MAX = 40           # dates for one address
DATE_UNCONFIRMED = 7    # days until one nobody said yes to is deleted


def _date_next(on, yearly, after):
    """The first time from `after` on that this date comes round: every Hebrew year, or once. None when it's over."""
    if not yearly:
        return on if on >= after else None
    y, m, d = ob_hebcal.to_hebrew(on)
    choice, year = ob_hebcal.month_choice(y, m), ob_hebcal.to_hebrew(after)[0]
    for yr in (year, year + 1):
        month = ob_hebcal.resolve_month(choice, yr)
        day = ob_hebcal.from_hebrew(yr, month, min(d, ob_hebcal.month_days(month, yr)))
        if day >= after:
            return day


def _date_send_on(day, today):
    return max(day - timedelta(days=DATE_BEFORE), today + timedelta(days=1))


def _dates_token(email):
    return _gift_signer("dates").dumps(email)


def _date_from_hebrew(day, choice, today):
    """(a day this Hebrew day and month fell on, "") or (None, what's wrong). No year is asked: the latest one that had that very day,
    so a 30th or an Adar I keeps coming round as it should."""
    if not (day and choice):
        return None, "dates_err_hd"
    if not day.isdecimal() or choice not in ob_hebcal.MONTH_CHOICES or not 1 <= int(day) <= 30:
        return None, "dates_err_fill"
    this = ob_hebcal.to_hebrew(today)[0]
    for year in range(this, this - 20, -1):
        month = ob_hebcal.resolve_month(choice, year)
        if int(day) <= ob_hebcal.month_days(month, year) and (choice != "adar1" or ob_hebcal.is_leap(year)):
            return ob_hebcal.from_hebrew(year, month, int(day)), ""
    return None, "dates_err_hd_day"


def _date_from_form():
    """({who, kind, on_date, yearly, next_on, send_on}, "") or (None, what's wrong)."""
    who = " ".join((request.form.get("who") or "").split())[:80]
    kind = request.form.get("kind")
    kind = kind if kind in DATE_KINDS else "other"
    on, today, yearly = _event_day(request.form.get("on_date")), _today(), kind in DATE_YEARLY
    hebrew = [(request.form.get(k) or "").strip() for k in ("hd_day", "hd_month")]
    if any(hebrew):   # it goes before the other date
        on, why = _date_from_hebrew(*hebrew, today)
        if why:
            return None, why
        on = on if yearly else _date_next(on, 1, today)   # once: the next time it comes round
    if not who or not on:
        return None, "dates_err_fill"
    nxt = _date_next(on, yearly, today + timedelta(days=DATE_LEAST))
    if nxt is None:
        return None, "dates_err_past" if on < today else "dates_err_soon"
    if (nxt - today).days > 1100:
        return None, "dates_err_far"
    return dict(who=who, kind=kind, on_date=on.isoformat(), yearly=int(yearly), next_on=nxt.isoformat(),
                send_on=_date_send_on(nxt, today).isoformat()), ""


def _date_there(db, email, row):
    return db.execute("SELECT 1 FROM simcha_dates WHERE email=? AND who=? AND kind=? AND on_date=?",
                      (email, row["who"], row["kind"], row["on_date"])).fetchone() is not None


def _dates_forget(db, email):
    """Nothing is kept for this address any more: our emails about its dates leave the outbox's records too, a waiting one with them."""
    if not db.execute("SELECT 1 FROM simcha_dates WHERE email=?", (email,)).fetchone():
        db.execute("DELETE FROM mail_outbox WHERE to_addr=? AND body LIKE '%/remember/%'", (email,))


def _date_add(db, email, lang, row, confirmed):
    """False when the address has all the dates it can have. The same date twice is one."""
    with ob_db.write_txn(db):
        if _date_there(db, email, row):
            return True
        if db.execute("SELECT COUNT(*) FROM simcha_dates WHERE email=?", (email,)).fetchone()[0] >= DATE_MAX:
            return False
        vals = dict(row, email=email, lang=lang, confirmed=confirmed)
        db.execute("INSERT INTO simcha_dates (%s) VALUES (%s)" % (", ".join(vals), ", ".join("?" * len(vals))), list(vals.values()))
    return True


@app.route("/remember", methods=["GET", "POST"])
def remember():
    lang, form = current_lang(), {}
    if request.method == "POST":
        form = request.form
        if is_spam():
            return redirect(url_for("remember"))
        db, email = get_db(), (request.form.get("email") or "").strip().lower()[:200]
        row, why = _date_from_form()
        if not why and not ob_security.valid_email(email):
            why = "conc_err_email"
        if why:
            flash(tf(why, lang, n=DATE_LEAST), "err")
        else:
            # One email is enough for all the dates of a family: its page has them all. The same date again means it didn't come.
            ask = _date_there(db, email, row) or not db.execute(
                "SELECT 1 FROM simcha_dates WHERE email=? AND confirmed=0 AND created_at >= datetime('now', '-1 hour')", (email,)).fetchone()
            if ask and (rate_limited("dates", limit=12, per=3600) or ob_security.rate_limited(db, "dates_to", email, 6, 3600)):
                abort(429)
            if not _date_add(db, email, lang, row, 0):
                abort(429)
            session["dates_to"] = email   # typed once, for the next date
            track("simcha_date")
            if not ask:
                return redirect(url_for("remember", sent=1))
            link = mail_url("remember_mine", lang, token=_dates_token(email))
            body = tf("mail_dates_ask_body", lang, link=link)
            send_mail(email, _t("mail_dates_ask_subj", lang), body, html=mail_html(lang, body, button=(_t("mail_dates_ask_btn", lang), link)))
            return redirect(url_for("remember", sent=1))
    return render_template("remember.html", form=form, kinds=DATE_KINDS, sent=request.args.get("sent") == "1", token="",
                           email=session.get("dates_to", ""),
                           kind=form.get("kind") or request.args.get("for") or "birthday", yearly=DATE_YEARLY), 400 if form else 200


@app.route("/remember/<token>", methods=["GET", "POST"])
def remember_mine(token):
    """Someone's own dates: say yes to the new ones, add, take off. The link is only ever emailed to the address itself."""
    try:
        email = str(_gift_signer("dates").loads(token))
    except (BadSignature, TypeError, ValueError):
        abort(404)
    db, lang, form = get_db(), current_lang(), {}
    here = redirect(url_for("remember_mine", token=token))
    if request.method == "POST":
        do = request.form.get("do")
        if do == "yes":
            db.execute("UPDATE simcha_dates SET confirmed=1 WHERE email=?", (email,))
            flash(_t("dates_yes_done", lang), "ok")
            return here
        if do in ("off", "all"):
            db.execute("DELETE FROM simcha_dates WHERE email=?" + (" AND id=?" if do == "off" else ""),
                       (email, _row_id(request.form.get("id"))) if do == "off" else (email,))
            _dates_forget(db, email)
            flash(_t("dates_off_done" if do == "off" else "dates_all_done", lang), "ok")
            return here
        form = request.form
        row, why = _date_from_form()
        if why or not _date_add(db, email, lang, row, 1):
            flash(tf(why or "dates_err_full", lang, n=DATE_LEAST if why else DATE_MAX), "err")
        else:
            flash(tf("dates_added", lang, date=format_date(row["send_on"], lang)), "ok")
            return here
    rows = [dict(r, day=format_date(r["next_on"], lang), heb=ob_hebcal.format_hebrew(r["next_on"], lang), send=format_date(r["send_on"], lang))
            for r in db.execute("SELECT * FROM simcha_dates WHERE email=? ORDER BY next_on, id", (email,))]
    return render_template("remember.html", token=token, email=email, new=[r for r in rows if not r["confirmed"]],
                           rows=[r for r in rows if r["confirmed"]], form=form, kinds=DATE_KINDS, sent=False,
                           kind=form.get("kind") or "birthday", yearly=DATE_YEARLY, noindex=True), 400 if form else 200


def send_simcha_dates(db, today=None):
    """Queue the emails for dates that are three weeks away (`manage.py remind-dates`, part of `daily`), move a yearly one on to next
    year and delete the others. Nothing on Shabbos or Yom Tov. Needs a request context (mail_url). Returns how many."""
    today = today or _today()
    old = "confirmed=0 AND created_at < datetime('now', '-%d days')" % DATE_UNCONFIRMED
    gone = [r["email"] for r in db.execute("SELECT DISTINCT email FROM simcha_dates WHERE " + old)]
    db.execute("DELETE FROM simcha_dates WHERE " + old)
    for email in gone:
        _dates_forget(db, email)
    if il_rest_day(today):
        return 0
    sent = 0
    for r in db.execute("SELECT * FROM simcha_dates WHERE confirmed=1 AND send_on <= ? ORDER BY send_on, id LIMIT ?",
                        (today.isoformat(), REMIND_SEND_LIMIT)).fetchall():
        lang, day = r["lang"] if r["lang"] in ("en", "he") else "en", _event_day(r["next_on"])
        nxt = _date_next(_event_day(r["on_date"]), 1, day + timedelta(days=30)) if r["yearly"] else None
        with ob_db.write_txn(db):   # moved on and queued together, so it never goes out twice
            if nxt:
                db.execute("UPDATE simcha_dates SET next_on=?, send_on=? WHERE id=?",
                           (nxt.isoformat(), _date_send_on(nxt, today).isoformat(), r["id"]))
            else:
                db.execute("DELETE FROM simcha_dates WHERE id=?", (r["id"],))
            if day < today:   # the daily task didn't run for weeks
                continue
            occ = DATE_KINDS.get(r["kind"], "any")
            gifts = mail_url("send_page", lang, **({"occ": occ} if occ != "any" else {}))
            what = _t("dates_k_" + (r["kind"] if r["kind"] in DATE_KINDS else "other"), lang)
            body = tf("mail_dates_body", lang, who=r["who"], what=what, date=format_date(r["next_on"], lang),
                      heb=ob_hebcal.format_hebrew(r["next_on"], lang), gifts=gifts,
                      mine=mail_url("remember_mine", lang, token=_dates_token(r["email"])))
            ob_mail.enqueue(db, r["email"], tf("mail_dates_subj", lang, who=r["who"], what=what), body,
                            html=mail_html(lang, body, button=(_t("mail_dates_btn", lang), gifts), typed=(r["who"],)))
        sent += 1
    return sent


# ---------------------------------------------------------------- friends give one gift together (2026-12-26)
# One of them starts a page for a gift or a set and sends friends its link. Each says how much they're in for and pays that
# person directly, as friends do; when there's enough, that person has us order it. No money for it ever comes to us.
POOL_DAYS, POOL_PEOPLE_MAX, POOL_MAX, POOL_WORDS_MAX = 180, 60, 100000, 200


def _pool_what(db, src):
    """What a page is started for: dict(goods, s, reg, ritem), or None when we can't order it. `set` + `item` ids is a set,
    otherwise `gift` is a catalog slug. `to` is the couple it's for; `reg` + `ri` a gift on their registry."""
    if src.get("set"):
        s, reg = _set_for(db, src.get("set")[:80], src)
        goods = _set_picked(s, src)
        return dict(goods=goods, s=s, reg=reg, ritem=None) if goods else None
    item = _catalog_by_slug(db, (src.get("gift") or "")[:120])
    if item is None or not concierge_ok(item):
        return None
    reg, ritem = _concierge_registry(db, item, src)
    if reg is not None and item_claim_breakdown(reg["id"]).get(ritem["id"], _blank_breakdown())["committed"] >= ritem["qty_wanted"]:
        return None
    return dict(goods=[item], s=None, reg=reg or _else_registry(db, item, src), ritem=ritem)


def _pool_goal(goods, cur):
    """What it all comes to, delivery and our fee included, in minor units of `cur`, rounded up to a whole one."""
    ils = sum(price + deliv + fee for price, deliv, _exact, fee in _concierge_figures([(r, 1) for r in goods], one_fee=True)) * 100
    return -(-(ob_money.estimate(ils, cur) or ils) // 100) * 100


def _pool_token(pool_id, mine=False):
    return _gift_signer("pool-mine" if mine else "pool").dumps(int(pool_id))


def _pool_order_url(pool, goods, reg):
    to = dict(to=reg["slug"]) if reg else {}
    if pool["set_slug"]:
        return url_for("set_order", slug=pool["set_slug"], pick=1, item=[r["id"] for r in goods], **to)
    if pool["ritem_id"] and reg:
        to = dict(reg=reg["slug"], ri=pool["ritem_id"])
    return url_for("concierge_form", slug=catalog_slug(goods[0]), **to)


def _pool_orders(db, pool):
    """The orders of the gift on a page, without cancelled ones: one row, or one for each gift of a set."""
    if not pool["req_id"]:
        return []
    return db.execute("SELECT * FROM concierge_requests WHERE (id=? OR (together=? AND ?)) AND status != 'cancelled' ORDER BY id",
                      (pool["req_id"], pool["req_id"], pool["set_slug"] != "")).fetchall()


def _pool_view(db, pool):
    """Everything a page about giving together shows, for friends and for the person who started it."""
    lang, cur = current_lang(), pool["currency"]
    ids = [int(x) for x in pool["goods"].split(",")]
    goods = db.execute("SELECT * FROM catalog_items WHERE id IN (%s)" % ",".join("?" * len(ids)), ids).fetchall()
    goods.sort(key=lambda r: ids.index(r["id"]))
    reg = db.execute("SELECT * FROM registries WHERE id=?", (pool["registry_id"],)).fetchone() if pool["registry_id"] else None
    people = db.execute("SELECT * FROM pool_people WHERE pool_id=? ORDER BY id", (pool["id"],)).fetchall()
    reqs = _pool_orders(db, pool)
    on_way = [r for r in reqs if r["status"] != "delivered"]
    state = "open"
    if reqs:   # "asked": we have the request, and nothing is ordered before it's paid for
        state = "delivered" if not on_way else "ordered" if any(r["status"] in ("ordered", "delivered") for r in reqs) else "asked"
    elif len(goods) < len(ids) or not all(concierge_ok(r) for r in goods) or (
            pool["set_slug"] and pool["set_slug"] not in {s["slug"] for s in gift_sets(db)}):
        state = "gone"
    elif pool["registry_id"] and (reg is None or reg["closed_at"] or reg["visibility"] == "draft"):
        state = "gone"
    elif pool["ritem_id"]:
        row = db.execute("SELECT * FROM registry_items WHERE id=? AND archived=0", (pool["ritem_id"],)).fetchone()
        if row is None or (item_claim_breakdown(reg["id"]).get(row["id"]) or _blank_breakdown())["committed"] >= row["qty_wanted"]:
            state = "taken"
    goal, got = _pool_goal(goods, cur) if goods else 0, sum(p["amount_minor"] for p in people)
    money = lambda minor: ob_money.fmt_minor(minor, cur, lang)  # noqa: E731
    left = goal - got if goal - got >= 100 else 0   # (less than the smallest amount anyone can give is nothing)
    return dict(pool=pool, goods=goods, reg=reg, people=people, reqs=reqs, state=state, cur=cur, money=money, goal=goal, got=got,
                eta=max(r["eta_date"] for r in on_way) if on_way and all(r["eta_date"] and not _eta_passed(r) for r in on_way) else "",
                left=left, pct=min(100, got * 100 // goal) if goal else 0,
                came=sum(p["amount_minor"] for p in people if p["paid"]), quick=_pool_quick(left, cur),
                couple=(pick(reg, "couple_names", lang) or pick(reg, "title", lang)) if reg else "",
                names={x: pick(ob_sets.BY_SLUG[pool["set_slug"]], "name", x) if pool["set_slug"] in ob_sets.BY_SLUG else
                       pick(goods[0], "name", x) if goods else "" for x in ("en", "he")},
                pic=next((r["image"] for r in goods if (r["image"] or "").startswith("https://")), ""),
                what=pick(ob_sets.BY_SLUG[pool["set_slug"]], "name", lang) if pool["set_slug"] in ob_sets.BY_SLUG else pick(goods[0], "name", lang) if goods else "",
                symbol=ob_money.CURRENCY_SYMBOLS.get(cur, cur), noindex=True)


def _pool_quick(left, cur):
    """Amounts to tap: [(what goes in the box, minor units)], round ones first and then all that's left."""
    out = [(str(x), x * 100) for x in ((50, 100, 180, 360) if cur == "ILS" else (18, 36, 54, 100)) if x * 100 < left]
    return out + [("%d.%02d" % divmod(left, 100) if left % 100 else str(left // 100), left)] if left else []


def _pool_by_date(raw):
    """The day they'd like to order, as an ISO date: "" when left empty, None when it isn't a day we can keep the page for."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        day = date.fromisoformat(raw)
    except ValueError:
        return None
    return day.isoformat() if 0 <= (day - _today()).days <= POOL_DAYS - 10 else None


def _pool_pay(raw):
    """A typed payment link as we keep it ("" for none). Raises ValueError with the message's key."""
    raw = (raw or "").strip()
    return ob_security.classify_pay_url(raw, friends=True)[1] if raw else ""


def _pool_how(raw):
    """How else friends can pay them ("Zelle 555-0100"), "" for nothing, None when it holds a link: those go in the box for one,
    which takes only payment services we know."""
    raw = " ".join((raw or "").split())[:120]
    return None if "/" in raw or "www." in raw.lower() else raw


def pools_collecting(db, reg_id):
    """The gifts on a registry friends are collecting for right now (their ids), so other guests can pick something else. It's only
    said, never held: a page nobody joined stops counting after three days, any page after a month or once its day has passed."""
    return {r[0] for r in db.execute(
        "SELECT p.ritem_id FROM pools p WHERE p.registry_id=? AND p.ritem_id IS NOT NULL AND p.created_at >= datetime('now', '-30 days')"
        " AND (p.by_date='' OR p.by_date >= ?) AND (p.created_at >= datetime('now', '-3 days')"
        "  OR (SELECT COUNT(*) FROM pool_people WHERE pool_id=p.id) > 1)"
        " AND NOT EXISTS (SELECT 1 FROM concierge_requests q WHERE q.id=p.req_id AND q.status != 'cancelled')",
        (reg_id, (_today() - timedelta(days=2)).isoformat()))}


def _pool_instead(db, v):
    """Up to four other gifts for a page whose gift can't be given any more, nearest in price first: [dict(item, ri)]. What's still
    open on the couple's registry, otherwise the same kind of gift from the catalog."""
    if v["state"] not in ("taken", "gone") or not v["goods"]:
        return []
    reg, was, price = v["reg"], {r["id"] for r in v["goods"]}, sum(r["price_nis"] or 0 for r in v["goods"])
    near, out = (lambda o: abs((o["item"]["price_nis"] or 0) - price)), []
    if reg is not None and not reg["closed_at"] and reg["visibility"] != "draft":
        held, given = pools_collecting(db, reg["id"]), item_claim_breakdown(reg["id"])
        for r in db.execute("SELECT * FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL"
                            " AND COALESCE(chip_in,0)=0", (reg["id"],)).fetchall():
            item = db.execute("SELECT * FROM catalog_items WHERE id=?", (r["catalog_id"],)).fetchone()
            if (item is not None and item["id"] not in was and r["id"] not in held and concierge_ok(item)
                    and (given.get(r["id"]) or _blank_breakdown())["committed"] < r["qty_wanted"]):
                out.append(dict(item=item, ri=r["id"]))
    if not out and (reg is None or else_ok(reg)):
        off = _else_taken(db, reg["id"]) if reg is not None else set()
        out = [dict(item=r, ri=0) for r in db.execute(
            "SELECT * FROM catalog_items WHERE active=1 AND category=? AND image != ''", (v["goods"][0]["category"],)).fetchall()
            if r["id"] not in was | off and concierge_ok(r)]
    return sorted(out, key=near)[:4]


def _join_names(names, lang):
    """"A, B and C"; commas alone in Hebrew, where the "and" would be glued to a name that may be in English."""
    return ", ".join(names) if lang == "he" or len(names) < 2 else ", ".join(names[:-1]) + " and " + names[-1]


def _pool_amount(raw):
    """A typed amount in minor units, or None. Whole or with cents, more than nothing."""
    try:
        minor = ob_money.to_minor(ob_money.typed_number(raw))
    except ValueError:
        return None
    return minor if 100 <= minor <= POOL_MAX * 100 else None


def _pool_mail(db, pool, key):
    """One email to the person who started it: the page is theirs, or there's enough. Nothing anyone typed is in it."""
    lang = pool["lang"]
    link = mail_url("together_mine", lang, token=_pool_token(pool["id"], mine=True))
    body = tf("mail_%s_body" % key, lang, link=link, days=POOL_DAYS)
    send_mail(pool["email"], _t("mail_%s_subj" % key, lang), body,
              html=mail_html(lang, body, button=(_t("mail_pool_btn", lang), link)))


def _pool_changed(db, pool):
    """Something changed on the page: said once a day (pool_mails), or right away when there's enough for the gift."""
    if not _pool_view(db, pool)["left"] and db.execute("UPDATE pools SET told=1, news=0 WHERE id=? AND told=0", (pool["id"],)).rowcount:
        _pool_mail(db, pool, "pool_full")
    else:
        db.execute("UPDATE pools SET news=1 WHERE id=?", (pool["id"],))


def pool_mails(db):
    """One email at most a day to whoever started a page for friends: the gift can't be given any more; it's time to order (the day
    before the day they chose, or a week without one); or friends joined, sent their part or left, also once it's ordered. The
    first two once each. Not on Shabbos or Yom Tov. `manage.py pool-mails`, part of `daily`. Returns how many."""
    if il_rest_day(il_now().date()):
        return 0
    today, n = _today(), 0
    for pool in db.execute("SELECT * FROM pools WHERE created_at >= datetime('now', ?) ORDER BY id", ("-%d days" % POOL_DAYS,)).fetchall():
        v = _pool_view(db, pool)
        had, key = pool["mailed"].split(), ""
        if v["state"] in ("taken", "gone"):
            key = "" if "over" in had else "over"
        elif v["state"] == "open":
            by = _event_day(pool["by_date"])
            due = 0 <= (today - by).days + 1 <= 4 if by else 7 <= _days_since(pool["created_at"]) <= 21 and len(v["people"]) > 1
            key = "by" if due and "by" not in had else "news" if pool["news"] else ""
        elif pool["news"]:   # on its way: they pay for everyone and may still be waiting for some of it
            key = "news"
        if not key:
            continue
        with ob_db.write_txn(db):
            db.execute("UPDATE pools SET news=0, mailed=? WHERE id=?",
                       (" ".join(had + [key]) if key != "news" else pool["mailed"], pool["id"]))
            _pool_mail(db, pool, "pool_" + key)
        n += 1
    return n


def _pool_ordered(db, row, req_id):
    """The person who pressed "have us order it" on their page has now sent the order: friends see it there. Not when they
    ordered the same thing for someone else in between."""
    pool = db.execute("SELECT * FROM pools WHERE id=?", (session.get("pool"),)).fetchone() if session.get("pool") else None
    if (pool and str(row["catalog_id"]) in pool["goods"].split(",") and not row.get("homes")
            and (pool["registry_id"] or None) == (row.get("registry_id") or None)):
        db.execute("UPDATE pools SET req_id=?, news=0 WHERE id=?", (req_id, pool["id"]))
        session.pop("pool")


def _pool_words(raw):
    return " ".join((raw or "").split())[:POOL_WORDS_MAX]


def _pool_card(v, names, lang):
    """What goes on the card: each friend's words with their name, then everyone's names. (text, whether some didn't fit)."""
    end, out, left_out = tf("tog_signed", lang, names=_join_names(names, lang)), [], False
    end = end[:CONCIERGE_NOTE_MAX]
    room = CONCIERGE_NOTE_MAX - len(end)
    for p in v["people"]:
        line = "%s — %s\n" % (p["words"], p["name"]) if p["words"] else ""
        if len(line) + 1 > room:   # (+1: the empty line before the names)
            left_out = True
            continue
        out.append(line)
        room -= len(line)
    words = "".join(out)
    return words + ("\n" if words else "") + end, left_out


_POOL_ORDERS = (" FROM concierge_requests q JOIN pools p ON p.req_id != 0"
                " AND (p.req_id=q.id OR (p.req_id=q.together AND p.set_slug != ''))")


def registry_givers(db, reg_id):
    """{claim id: names} for the gifts on a registry that friends gave together, for the couple's own pages."""
    return {r["claim_id"]: pool_givers(db, r["claim_id"]) for r in db.execute(
        "SELECT q.claim_id" + _POOL_ORDERS + " WHERE q.claim_id IN (SELECT id FROM claims WHERE registry_id=?)", (reg_id,)).fetchall()}


def pool_givers(db, claim_id):
    """Who gave a gift friends ordered together, as names to write to: [names], or [] for any other gift. Every gift of a set
    they gave is from all of them."""
    pool = db.execute("SELECT p.*" + _POOL_ORDERS + " WHERE q.claim_id=?", (claim_id or 0,)).fetchone()
    names = [r["name"] for r in db.execute("SELECT name FROM pool_people WHERE pool_id=? ORDER BY id", (pool["id"],))] if pool else []
    return names if not pool or pool["name"] in names else [pool["name"]] + names


def _givers_text(names, lang):
    return _join_names(names, lang) if len(names) <= 5 else tf("tog_and_friends", lang, name=names[0])


def _pool_add(db, pool, name, amount, paid=0, words=""):
    """Puts someone on a page and returns their row id, None when it's full."""
    with ob_db.write_txn(db):
        if db.execute("SELECT COUNT(*) FROM pool_people WHERE pool_id=?", (pool["id"],)).fetchone()[0] >= POOL_PEOPLE_MAX:
            return None
        return db.execute("INSERT INTO pool_people (pool_id, name, amount_minor, paid, words) VALUES (?,?,?,?,?)",
                          (pool["id"], name, amount, paid, words)).lastrowid


TOGETHER_PRICES, TOGETHER_MAX = (250, 4000), 60   # shekels; how many gifts the page has to choose from


def together_gifts(db, cur):
    """[(gift, all of it in `cur`)] worth giving with friends, dearest first: gifts of every kind, no more than three of one."""
    rows = [r for r in db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND image != '' AND price_nis BETWEEN ? AND ?"
        " ORDER BY featured DESC, clicks DESC, id", TOGETHER_PRICES).fetchall() if concierge_ok(r)]
    kinds, turns = {}, []
    for r in rows:
        kind = (r["category"], ob_types.type_of(r))
        kinds[kind] = kinds.get(kind, 0) + 1
        if kinds[kind] <= 3:
            turns.append((kinds[kind], len(turns), r))
    picked = [r for _turn, _n, r in sorted(turns, key=lambda x: x[:2])[:TOGETHER_MAX]]
    return sorted(((r, _pool_goal([r], cur)) for r in picked), key=lambda x: -x[1])


@app.route("/together")
def together_index():
    """Gifts that suit a few friends, by how many they are and about how much each gives. The script does it as they type."""
    if not CONCIERGE_ON:   # (a guide links here)
        return redirect(url_for("send_page"))
    db, cur = get_db(), _concierge_default_currency()
    n = min(max(_row_id(request.args.get("n")) or 6, 2), POOL_PEOPLE_MAX)
    each = min(max(_row_id(request.args.get("each")) or (180 if cur == "ILS" else 54), 5), 5000)
    gifts = [dict(item=r, goal=goal, each=ob_money.fmt_minor(-(-goal // (n * 100)) * 100, cur, current_lang()), fits=goal <= n * each * 100)
             for r, goal in together_gifts(db, cur)]
    return render_template("together_index.html", gifts=gifts, n=n, each=each, cur=cur, symbol=ob_money.CURRENCY_SYMBOLS.get(cur, cur),
                           some=any(x["fits"] for x in gifts), people_max=POOL_PEOPLE_MAX)


@app.route("/together/new", methods=["GET", "POST"])
def together_new():
    """Start a page for giving a gift or a set together."""
    if not CONCIERGE_ON:
        abort(404)
    db, lang, f = get_db(), current_lang(), request.values
    if not f.get("gift") and not f.get("set"):   # no gift yet
        return redirect(url_for("together_index"))
    what = _pool_what(db, f)
    if what is None:
        flash(_t("tog_gone", lang), "err")
        return redirect(url_for("together_index"))
    form_key = sent_key()
    was = form_key and db.execute("SELECT id FROM pools WHERE form_key=? ORDER BY id DESC", (form_key,)).fetchone()
    if was:
        return redirect(url_for("together_mine", token=_pool_token(was["id"], mine=True)))   # the same form sent twice
    cur, status = _concierge_currency(), 200
    if request.method == "POST":
        if is_spam():
            return redirect(url_for("index"))
        name = " ".join((f.get("name") or "").split())[:60]
        email = (f.get("email") or "").strip()[:200]
        pay, bad, by, how = "", "", _pool_by_date(f.get("by_date")), _pool_how(f.get("how"))
        mine, goal = _pool_amount(f.get("mine")) if (f.get("mine") or "").strip() else 0, _pool_goal(what["goods"], cur)
        if not name:
            bad = "form_error"
        elif not ob_security.valid_email(email):
            bad = "conc_err_email"
        elif mine is None:
            bad = "tog_err_amount"
        elif mine > goal:
            bad = "tog_err_over"
        elif by is None:
            bad = "tog_err_by"
        elif how is None:
            bad = "tog_err_how"
        else:
            try:
                pay = _pool_pay(f.get("pay"))
            except ValueError as e:
                bad = str(e)
        if not bad:
            if rate_limited("together_new", limit=6, per=3600):   # (a mistake in the form doesn't count)
                abort(429)
            forget_old(db)
            with ob_db.write_txn(db):   # (asked again: two of the same form can come at once, as in _once)
                was = form_key and db.execute("SELECT id FROM pools WHERE form_key=?", (form_key,)).fetchone()
                if was:
                    return redirect(url_for("together_mine", token=_pool_token(was["id"], mine=True)))
                pool_id = db.execute(
                    "INSERT INTO pools (name, email, pay, how, currency, by_date, goods, set_slug, registry_id, ritem_id, lang, form_key)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (name, email, pay, how, cur, by, ",".join(str(r["id"]) for r in what["goods"]), what["s"]["slug"] if what["s"] else "",
                     what["reg"]["id"] if what["reg"] else None, what["ritem"]["id"] if what["ritem"] else None, lang, form_key)).lastrowid
                pool = db.execute("SELECT * FROM pools WHERE id=?", (pool_id,)).fetchone()
                if mine:
                    _pool_add(db, pool, name, mine, paid=1)
                _pool_mail(db, pool, "pool_new")
            track("pool_new")
            return redirect(url_for("together_mine", token=_pool_token(pool_id, mine=True)))
        flash(tf(bad, lang, left=ob_money.fmt_minor(goal, cur, lang)), "err")
        status = 400
    reg = what["reg"]
    return render_template("together_new.html", what=what, reg=reg, typed=request.form, cur=cur, noindex=True,
                           by_min=_today().isoformat(), by_max=(_today() + timedelta(days=POOL_DAYS - 10)).isoformat(),
                           currencies=_concierge_currencies(), goals={c: ob_money.fmt_minor(_pool_goal(what["goods"], c), c, lang)
                                                                      for c in _concierge_currencies()},
                           couple=(pick(reg, "couple_names", lang) or pick(reg, "title", lang)) if reg else "",
                           name=what["s"]["name"] if what["s"] else pick(what["goods"][0], "name", lang)), status


def _pool_by_token(db, token, mine=False):
    try:
        pool_id = int(_gift_signer("pool-mine" if mine else "pool").loads(token))
    except (BadSignature, TypeError, ValueError):
        abort(404)
    row = db.execute("SELECT * FROM pools WHERE id=? AND created_at >= datetime('now', ?)",
                     (pool_id, "-%d days" % POOL_DAYS)).fetchone()
    return row or abort(404)


def _pool_join(pool_id, row_id):
    """This browser is that person on that page, until it's closed."""
    ins = session.get("pool_in") or {}   # {page id: this visitor's row on it}
    ins.pop(str(pool_id), None)
    session["pool_in"] = dict(list(ins.items())[-9:], **{str(pool_id): row_id})


@app.route("/together/in/<token>")
def together_in(token):
    """A friend's own way back to their part. The cookie that knows them goes when they close the browser, so app.js keeps this
    link on their device (with their other gifts) and follows it when they open the page again. They end up on the address
    everybody has, so passing it on gives nothing away. It says ?in=1, or 0 when they're no longer on the page."""
    try:
        pool_id, row_id = (int(x) for x in _gift_signer("pool-in").loads(token))
    except (BadSignature, TypeError, ValueError):
        abort(404)
    page = _pool_token(pool_id)
    _pool_by_token(get_db(), page)   # a page that's gone is a 404 here, at the address app.js then forgets
    there = get_db().execute("SELECT 1 FROM pool_people WHERE id=? AND pool_id=?", (row_id, pool_id)).fetchone()
    if there:
        _pool_join(pool_id, row_id)
    return redirect(url_for("together_page", token=page, **{"in": 1 if there else 0}))


@app.route("/together/<token>", methods=["GET", "POST"])
def together_page(token):
    """The page friends open: what the gift is, how far it is, and "I'm in"."""
    db, lang = get_db(), current_lang()
    pool = _pool_by_token(db, token)
    ins = session.get("pool_in") or {}
    mine = db.execute("SELECT * FROM pool_people WHERE id=? AND pool_id=?", (ins.get(str(pool["id"])), pool["id"])).fetchone()
    here = redirect(url_for("together_page", token=token))
    if request.method == "POST":
        if is_spam():
            return here
        if rate_limited("together_join", limit=40, per=600):   # (a whole yeshiva can be behind one address)
            abort(429)
        do = request.form.get("do")
        v = _pool_view(db, pool)
        if do == "words":   # for the card: until it's ordered
            if mine and v["state"] == "open":
                db.execute("UPDATE pool_people SET words=? WHERE id=?", (_pool_words(request.form.get("words")), mine["id"]))
                flash(_t("tog_words_saved", lang), "ok")
            return here
        if do in ("leave", "sent", "unsent", "change"):   # their own part, until the organizer has it
            if not mine or mine["paid"]:
                return here
            if do == "leave":
                db.execute("DELETE FROM pool_people WHERE id=?", (mine["id"],))
                db.execute("UPDATE pools SET news=1 WHERE id=?", (pool["id"],))
            elif do == "change":
                amount, most = _pool_amount(request.form.get("amount")), v["left"] + mine["amount_minor"]
                if v["state"] != "open" or mine["said"]:
                    return here
                if amount is None or amount > most:
                    flash(tf("tog_err_over", lang, left=v["money"](most)) if amount else _t("tog_err_amount", lang), "err")
                    return here
                db.execute("UPDATE pool_people SET amount_minor=? WHERE id=?", (amount, mine["id"]))
                _pool_changed(db, pool)
            elif do == "unsent" or v["state"] not in ("taken", "gone"):
                db.execute("UPDATE pool_people SET said=CASE WHEN ? THEN datetime('now') ELSE '' END WHERE id=?", (do == "sent", mine["id"]))
                if do == "sent":
                    db.execute("UPDATE pools SET news=1 WHERE id=?", (pool["id"],))
            return here
        name = " ".join((request.form.get("name") or "").split())[:60]
        amount = _pool_amount(request.form.get("amount"))
        if mine or v["state"] != "open" or not v["left"]:
            return here   # sent twice, or it's over: the page says so
        with ob_db.write_txn(db):   # two friends may press at the same moment: what's left is read with the lock held
            v = _pool_view(db, pool)
            bad = ("form_error" if not name else "tog_err_amount" if amount is None else "tog_err_over" if amount > v["left"] else
                   "tog_err_name" if name.casefold() in {p["name"].casefold() for p in v["people"]} else "")
            row_id = None if bad else _pool_add(db, pool, name, amount, words=_pool_words(request.form.get("words")))
        if bad and v["left"]:
            flash(tf(bad, lang, left=v["money"](v["left"]), name=name, org=pool["name"]), "err")
            return render_template("together.html", token=token, mine=None, typed=request.form, **v), 400
        if row_id is None:
            if not bad:
                flash(_t("tog_err_many", lang), "err")
            return here
        _pool_join(pool["id"], row_id)
        _pool_changed(db, pool)
        track("pool_join")
        return here
    v = _pool_view(db, pool)
    notes = [r["thanks_note"] for q in v["reqs"] if mine for r in db.execute(
        "SELECT thanks_note FROM claims WHERE id=? AND thanked=1 AND thanks_note != ''", (q["claim_id"] or 0,))]
    return render_template("together.html", token=token, mine=mine, typed={}, thanks_notes=list(dict.fromkeys(notes)),
                           own=url_for("together_in", token=_gift_signer("pool-in").dumps([pool["id"], mine["id"]])) if mine else "",
                           pay=pay_url(pool["pay"], mine["amount_minor"], pool["currency"])
                           if mine and pool["pay"] and v["state"] not in ("taken", "gone") else "", **v)


@app.route("/together/mine/<token>", methods=["GET", "POST"])
def together_mine(token):
    """The page of whoever started it: the link for friends, who's in and who paid, and having us order the gift."""
    db, lang = get_db(), current_lang()
    pool = _pool_by_token(db, token, mine=True)
    if request.method == "POST":
        do, who = request.form.get("do"), _row_id(request.form.get("who"))
        if do in ("paid", "unpaid"):   # (each says which: the page may be open on their phone too, or be pressed twice)
            db.execute("UPDATE pool_people SET paid=? WHERE id=? AND pool_id=?", (do == "paid", who, pool["id"]))
        elif do == "remove":
            db.execute("DELETE FROM pool_people WHERE id=? AND pool_id=?", (who, pool["id"]))
        elif do == "add":   # someone who told them, or paid them, without the page
            v = _pool_view(db, pool)
            name, amount = " ".join((request.form.get("name") or "").split())[:60], _pool_amount(request.form.get("amount"))
            bad = "form_error" if not name else "tog_err_amount" if amount is None else "tog_err_over" if amount > v["left"] else ""
            if v["state"] == "open" and bad:
                flash(tf(bad, lang, left=v["money"](v["left"])), "err")
            elif v["state"] == "open" and _pool_add(db, pool, name, amount, paid=1 if request.form.get("paid") else 0) is None:
                flash(_t("tog_err_many", lang), "err")
            return redirect(url_for("together_mine", token=token, _anchor="who"))
        elif do == "edit":
            by, how = _pool_by_date(request.form.get("by_date")), _pool_how(request.form.get("how"))
            try:
                pay = _pool_pay(request.form.get("pay"))
                if how is None:
                    raise ValueError("tog_err_how")
                if by is None and (request.form.get("by_date") or "") != pool["by_date"]:   # (their old day may have passed)
                    raise ValueError("tog_err_by")
            except ValueError as e:
                flash(_t(str(e), lang), "err")
                return redirect(url_for("together_mine", token=token))
            if by is not None and by != pool["by_date"]:   # another day: remind them of that one
                db.execute("UPDATE pools SET by_date=?, mailed=? WHERE id=?",
                           (by, " ".join(x for x in pool["mailed"].split() if x != "by"), pool["id"]))
            db.execute("UPDATE pools SET pay=?, how=? WHERE id=?", (pay, how, pool["id"]))
            flash(_t("tog_saved", lang), "ok")
        elif do == "instead":   # the same friends, another gift
            pick_ = (_row_id(request.form.get("gift")), _row_id(request.form.get("ri")))
            with ob_db.write_txn(db):
                new = next((o for o in _pool_instead(db, _pool_view(db, pool)) if (o["item"]["id"], o["ri"]) == pick_), None)
                if new:
                    db.execute("UPDATE pools SET goods=?, set_slug='', ritem_id=?, told=0, mailed='' WHERE id=?",
                               (str(new["item"]["id"]), new["ri"] or None, pool["id"]))
            if new:
                flash(_t("tog_instead_done", lang), "ok")
        elif do == "close":
            db.execute("DELETE FROM pools WHERE id=?", (pool["id"],))
            flash(_t("tog_closed", lang), "ok")
            return redirect(url_for("index"))
        elif request.form.get("give") == "order":   # on to the order form, with their name and everyone's names filled in
            v = _pool_view(db, pool)
            if v["state"] == "open":
                session["pool"] = pool["id"]
                return redirect(_pool_order_url(pool, v["goods"], v["reg"]), code=307)
        return redirect(url_for("together_mine", token=token, _anchor="who" if who else None))
    v = _pool_view(db, pool)
    link = mail_url("together_page", pool["lang"], token=_pool_token(pool["id"]))
    names = [p["name"] for p in v["people"]]
    if pool["name"] not in names and (v["left"] or not names):   # whoever orders it now pays the rest: it's from them too
        names.insert(0, pool["name"])
    signed, left_out = _pool_card(v, names, lang)
    news = "ordered" if v["state"] == "ordered" else "arrived" if v["state"] == "delivered" else ""   # for the friends' group
    said = _said_name(v["what"])
    msg = tf("tog_msg" if v["couple"] else "tog_msg_any", lang, couple=v["couple"], item=said, link=link)
    again = tf("tog_remind_msg" if v["couple"] else "tog_remind_msg_any", lang, couple=v["couple"], item=said, link=link)
    return render_template("together_mine.html", token=token, link=link, wa="https://wa.me/?text=" + quote(msg), signed=signed,
                           wa_again="https://wa.me/?text=" + quote(again) if any(not p["paid"] and not p["said"] for p in v["people"]) else "", left_out=left_out,
                           wa_news="https://wa.me/?text=" + quote(tf("tog_msg_%s%s" % (news, "" if v["couple"] else "_any"), lang,
                                                                     couple=v["couple"], item=said, link=link)) if news else "",
                           instead=_pool_instead(db, v),
                           by_min=min(_today().isoformat(), pool["by_date"] or "9999"),   # (a day that passed may stay)
                           by_max=(_today() + timedelta(days=POOL_DAYS - 10)).isoformat(),
                           mailed=ob_mail.configured(), own=mail_url("together_mine", lang, token=token),
                           track_url=url_for("concierge_track", token=concierge_track_token(v["reqs"][0]["id"])) if v["reqs"] else "", **v)


# ---------------------------------------------------------------- a guest asks the couple (2026-12-24)
ASK_MAX = 600


app.jinja_env.globals["else_ok"] = else_ok


def display_rate():
    """(currency, shekels in one of it) for the currency this visitor reads prices in; None in shekels or with no rate."""
    cur = session.get("cur") or getattr(g, "display_currency", None) or "USD"
    rate = ob_money.RATES.get(cur) if cur != "ILS" else None
    return (cur, float(rate)) if rate else None


def shown_questions(db, reg):
    """{item id or None: [rows]}: the questions the couple chose to answer for everyone."""
    out = {}
    for q in db.execute("SELECT item_id, body, answer FROM questions WHERE registry_id=? AND shown=1 AND answer != ''"
                        " ORDER BY id", (reg["id"],)):
        out.setdefault(q["item_id"], []).append(q)
    return out


def _question_item(db, reg, raw):
    if not re.fullmatch(r"[0-9]{1,12}", raw or ""):
        return None
    return db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=? AND archived=0",
                      (int(raw), reg["id"])).fetchone()


@app.route("/r/<slug>/ask", methods=["GET", "POST"])
def ask_couple(slug):
    """A question before giving: a colour, milchig or fleishig, is it still needed. The answer comes to the guest's own
    page (/q/<token>), and by email when they left one."""
    db = get_db()
    lang = current_lang()
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
    if not reg or reg["visibility"] == "draft":
        abort(404)
    if reg["closed_at"]:
        flash(_t("ask_closed", lang), "err")
        return redirect(url_for("registry", slug=slug))
    f = request.form if request.method == "POST" else request.args
    item = _question_item(db, reg, f.get("item"))
    if request.method == "POST":
        if is_spam():
            return redirect(url_for("registry", slug=slug))
        if rate_limited("ask", limit=6, per=600) or ob_security.rate_limited(db, "ask_reg", str(reg["id"]), 30, 3600):
            abort(429)
        name = " ".join((f.get("guest_name") or "").split())[:120]
        email = (f.get("guest_email") or "").strip()[:200]
        body = (f.get("body") or "").strip()[:ASK_MAX]
        bad = "form_error" if not name or not body else "remind_bad_email" if email and not ob_security.valid_email(email) else ""
        if bad:   # the page comes back with what they typed
            flash(_t(bad, lang), "err")
        else:
            token, form_key = ob_security.new_token(), sent_key(same=("guest_email",)) or None
            try:
                qid = db.execute(
                    "INSERT INTO questions (registry_id, item_id, guest_name, guest_email, body, lang, token_hash, form_key)"
                    " VALUES (?,?,?,?,?,?,?,?)",
                    (reg["id"], item["id"] if item else None, name, email, body, lang, ob_security.hash_token(token),
                     form_key)).lastrowid
            except sqlite3.IntegrityError:   # the same form sent twice: their question is already there
                qid = db.execute("SELECT id FROM questions WHERE form_key=?", (form_key,)).fetchone()["id"]
                return redirect(url_for("question_page", token=_gift_signer("question").dumps(qid)))
            notify_owner(db, reg, "mail_ask_item" if item else "mail_ask", lang, item=item, to_helpers=True, name=name,
                         message=body, note={x: couple_url(reg, "registry_questions", x) for x in ("en", "he")})
            track("question", owner_uid=reg["user_id"])
            return redirect(url_for("question_page", token=token))
    return render_template("ask.html", reg=reg, item=item, typed=f, ask_max=ASK_MAX, can_email=ob_mail.configured())


@app.route("/q/<token>")
def question_page(token):
    """The guest's own page for a question: the answer appears here."""
    db = get_db()
    q = _row_by_token(db, "questions", "question", token)
    if not q:
        abort(404)
    reg = db.execute("SELECT * FROM registries WHERE id=?", (q["registry_id"],)).fetchone()
    item = db.execute("SELECT * FROM registry_items WHERE id=?", (q["item_id"],)).fetchone() if q["item_id"] else None
    return render_template("question.html", q=q, reg=reg, item=item, token=token, can_email=ob_mail.configured())


@app.route("/registry/questions", methods=["GET", "POST"])
@login_required
def registry_questions():
    """The couple's side: answer, change an answer, show it to everyone, or delete the question."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    lang = current_lang()
    if request.method == "POST":
        f = request.form
        qid = int(f["id"]) if re.fullmatch(r"[0-9]{1,12}", f.get("id") or "") else 0
        answer = (f.get("answer") or "").strip()[:1000]
        with ob_db.write_txn(db):
            q = db.execute("SELECT * FROM questions WHERE id=? AND registry_id=?", (qid, reg["id"])).fetchone()
            if not q:
                abort(404)
            if f.get("remove"):
                db.execute("DELETE FROM questions WHERE id=?", (qid,))
            elif answer:
                db.execute("UPDATE questions SET answer=?, shown=?, answered_at=datetime('now') WHERE id=?",
                           (answer, 1 if f.get("shown") else 0, qid))
        if f.get("remove"):
            flash(_t("ask_removed", lang), "ok")
            return redirect(url_for("registry_questions"))
        if not answer:
            flash(_t("form_error", lang), "err")
        else:
            mailed = answer != q["answer"] and _mail_answered(db, reg, q)
            flash(tf("ask_answered_mailed" if mailed else "ask_answered", lang, name=q["guest_name"]), "ok")
        return redirect(url_for("registry_questions", _anchor=f"q{qid}"))
    rows = db.execute("SELECT q.*, ri.name AS item_name, ri.name_he AS item_name_he, ri.archived AS item_gone FROM questions q"
                      " LEFT JOIN registry_items ri ON ri.id = q.item_id WHERE q.registry_id=?"
                      " ORDER BY q.answer != '', q.id DESC", (reg["id"],)).fetchall()
    return render_template("questions.html", reg=reg, rows=rows, can_email=ob_mail.configured())


def _mail_answered(db, reg, q):
    """"They answered your question", with the link. The answer itself is only on the page: an email that carried text
    the couple typed could be used to send anything to anyone. At most 3 an hour for one question."""
    if (not q["guest_email"] or not ob_mail.configured()
            or ob_security.rate_limited(db, "ask_mail", str(q["id"]), 3, 3600)):
        return False
    lang = q["lang"] if q["lang"] in ("en", "he") else "en"
    couple = pick(reg, "couple_names", lang) or _t("the_couple", lang)
    link = mail_url("question_page", lang, token=_gift_signer("question").dumps(q["id"]))
    body = tf("mail_answered_body", lang, couple=couple, link=link)
    send_mail(q["guest_email"], tf("mail_answered_subj", lang, couple=couple), body,
              html=mail_html(lang, body, button=(_t("mail_btn_answer", lang), link), typed=(couple,)))
    return True


@app.route("/r/<slug>/remind", methods=["POST"])
def remind_guest(slug):
    """"Remind me before the simcha": stores one row (email, language, send date, hash of a cancel token) that
    `manage.py remind-guests` turns into ONE email and deletes. The same address twice keeps one row and shows the
    same message, so the form never tells anyone whether an address was already there."""
    if rate_limited("remind", limit=10, per=600):
        abort(429)
    db = get_db()
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
    if not reg or reg["visibility"] == "draft":
        abort(404)
    if ob_security.rate_limited(db, "remind_reg", str(reg["id"]), 40, 3600):
        abort(429)
    back = redirect(url_for("registry", slug=slug, _anchor="remind"))
    if is_spam():
        return back
    lang = current_lang()
    ev = _event_day(reg["event_date"])
    send_on = reminder_send_on(ev, _today()) if ev and not reg["closed_at"] else None
    if not send_on:
        flash(_t("remind_unavailable", lang), "err")
        return back
    email = (request.form.get("email") or "").strip().lower()[:200]
    if not ob_security.valid_email(email):
        flash(_t("remind_bad_email", lang), "err")
        return back
    token = ob_security.new_token()
    with ob_db.write_txn(db):
        row = db.execute("SELECT send_on FROM guest_reminders WHERE registry_id=? AND email=?",
                         (reg["id"], email)).fetchone()
        if row:
            shown, token = row["send_on"], None
        else:
            db.execute("INSERT INTO guest_reminders (registry_id, email, lang, send_on, token_hash)"
                       " VALUES (?,?,?,?,?)",
                       (reg["id"], email, lang if lang in ("en", "he") else "en", send_on.isoformat(),
                        ob_security.hash_token(token)))
            shown = send_on.isoformat()
    if token:   # the raw cancel token lives only in this guest's session; the database keeps its hash
        tokens = session.get("remind_tokens") or {}
        tokens[slug] = token
        if len(tokens) > 10:
            for k in list(tokens)[:len(tokens) - 10]:
                del tokens[k]
        session["remind_tokens"] = tokens
    flash(tf("remind_done", lang, date=format_date(shown, lang)), "ok")
    return back


@app.route("/reminders/<token>/off", methods=["GET", "POST"])
def reminder_off(token):
    """Cancel a reminder. GET only shows a button (mail scanners and prefetching open links); the POST
    (CSRF-checked) deletes the row."""
    db = get_db()
    row = db.execute("SELECT g.id, r.slug FROM guest_reminders g JOIN registries r ON r.id = g.registry_id"
                     " WHERE g.token_hash=?", (ob_security.hash_token(token),)).fetchone()
    if request.method == "POST" and row:
        with ob_db.write_txn(db):
            db.execute("DELETE FROM guest_reminders WHERE id=?", (row["id"],))
        flash(_t("remind_off_done", current_lang()), "ok")
        return redirect(url_for("registry", slug=row["slug"]))
    return render_template("reminder_off.html", found=bool(row))


def _move_reminders(db, reg_id, event_date):
    """The simcha has a new date: guests who asked for a reminder get it before that date, not the old one: the day before
    when it's too close for the usual day. Inside the caller's write transaction."""
    event, today = _event_day(event_date), _today()
    if not event or event <= today:
        return
    send_on = reminder_send_on(event, today) or event - timedelta(days=1)
    db.execute("UPDATE guest_reminders SET send_on=? WHERE registry_id=?", (send_on.isoformat(), reg_id))


REMIND_SEND_LIMIT = 500   # per run, so a backlog never floods the outbox


def send_guest_reminders(db, today=None):
    """Queue the one "remind me" email for every reminder due today or earlier (or on Shabbos or Yom Tov, when today is the
    last day before it), then delete the row. A row whose
    registry is a draft, closed, or past its date is deleted without sending. Needs a request context (ext_url).
    Returns (sent, dropped)."""
    today = today or _today()
    rows = db.execute(
        "SELECT g.id AS gid, g.email, g.lang AS glang, r.id AS rid, r.slug, r.couple_names, r.couple_names_he,"
        " r.event_type, r.event_date, r.visibility, r.closed_at FROM guest_reminders g"
        " JOIN registries r ON r.id = g.registry_id WHERE g.send_on <= ? ORDER BY g.send_on, g.id LIMIT ?",
        ((today + timedelta(days=il_rest_ahead())).isoformat(), REMIND_SEND_LIMIT)).fetchall()
    sent = dropped = 0
    for r in rows:
        ev = _event_day(r["event_date"])
        if r["visibility"] == "draft" or r["closed_at"] or not ev or ev < today:
            with ob_db.write_txn(db):
                db.execute("DELETE FROM guest_reminders WHERE id=?", (r["gid"],))
            dropped += 1
            continue
        lang = r["glang"] if r["glang"] in ("en", "he") else "en"
        couple = pick(r, "couple_names", lang) or _t("the_couple", lang)
        word = _t({"wedding": "remind_ev_wedding", "bar": "remind_ev_bar"}.get(r["event_type"], "remind_ev_other"), lang)
        date_txt = format_date(ev.isoformat(), lang)
        heb = ob_hebcal.format_hebrew(ev, lang)
        bd = item_claim_breakdown(r["rid"])
        left = sum(gift_status(i, bd)["left"] for i in db.execute(
            "SELECT * FROM registry_items WHERE registry_id=? AND archived=0", (r["rid"],)))
        link = ext_url("registry", slug=r["slug"], **({"lang": "he"} if lang == "he" else {}))
        subject = _t("remind_mail_subj", lang).format(couple=couple, event=word, date=date_txt)
        body = _t("remind_mail_body", lang).format(
            couple=couple, event=word, date=date_txt + (f" ({heb})" if heb else ""),
            open=(t_count("remind_open", left, lang).format(n=left) if left else _t("remind_open_none", lang)),
            link=link)
        html = mail_html(lang, body, button=(_t("mail_btn_registry", lang), link), typed=(couple,))
        with ob_db.write_txn(db):   # delete and queue together: nothing is kept, and it never goes out twice
            db.execute("DELETE FROM guest_reminders WHERE id=?", (r["gid"],))
            ob_mail.enqueue(db, r["email"], subject, body, html=html, about="simcha:%d:%s" % (r["rid"], ev.isoformat()))
        sent += 1
    return sent, dropped


@app.route("/r/<slug>/claim/<int:item_id>", methods=["POST"])
def claim_item(slug, item_id):
    if rate_limited("claim", limit=15, per=600):
        abort(429)
    if is_spam():
        return redirect(url_for("registry", slug=slug))
    lang = current_lang()
    form_key = sent_key()
    db = get_db()
    name = (request.form.get("guest_name") or "").strip()[:120]
    if not name:
        flash(_t("claim_name_required", lang), "err")
        return redirect(url_for("registry", slug=slug) + f"#item-{item_id}")
    if request.form.get("give") == "order":
        # "Have OurBayis order it": nothing is reserved yet, the order form does that when the request is sent
        reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
        item = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=? AND archived=0",
                          (item_id, reg["id"] if reg else -1)).fetchone()
        if not item or (reg["visibility"] == "draft" and not can_manage(reg)):
            abort(404)
        br = item_claim_breakdown(reg["id"]).get(item_id) or _blank_breakdown()
        taken, to = br["committed"] >= item["qty_wanted"], concierge_reg_url(reg, item)
        if reg["closed_at"] or taken or not to:
            flash(_t("reg_closed_flash" if reg["closed_at"] else "gifted" if taken else "claim_order_no", lang), "err")
            return redirect(url_for("registry", slug=slug) + f"#item-{item_id}")
        return redirect(to, code=307)

    result = {}
    try:
        with ob_db.write_txn(db):
            was = _sent_before(db, form_key)
            if was:   # the same form sent twice
                raise _Abort(_basket_done(was, done=None))
            reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
            item = db.execute(
                "SELECT * FROM registry_items WHERE id=? AND registry_id=? AND archived=0",
                (item_id, reg["id"] if reg else -1)).fetchone()
            if not reg or not item:
                abort(404)
            if reg["visibility"] == "draft" and not can_manage(reg):
                abort(404)  # an unpublished registry takes no reservations from strangers who guessed its link
            if reg["closed_at"]:
                flash(_t("reg_closed_flash", lang), "err")
                raise _Abort()
            br = item_claim_breakdown(reg["id"]).get(item_id) or _blank_breakdown()
            committed = br["committed"]
            left = max(item["qty_wanted"] - committed, 0)
            if left <= 0:
                flash(_t("gifted", lang), "err")
                raise _Abort()
            pay_links = reg_pay_links(reg)
            chip_minor = None
            # the chip dialog also offers "I'll buy the whole gift at the store" while nobody has chipped in
            whole_instead = (request.form.get("chip_preset") == "store"
                             and not (request.form.get("chip_amount") or "").strip())
            if request.form.get("give") == "chip" and not whole_instead:
                chip_minor = _chip_amount_minor(item, br, reg_cash_ok(reg), lang)  # flashes + raises _Abort when refused
            elif br["chip_count"]:
                # guests are already chipping in: the only way forward is to chip in too
                flash(_t("chip_only", lang), "err")
                raise _Abort()
            try:
                qty = int(request.form.get("qty", 1))
            except ValueError:
                qty = 1
            qty = 0 if chip_minor else max(1, min(qty, left))
            routes = item_routes(item, reg_cash_ok(reg))
            if not routes["store"] and not routes["cash"]:
                # an "idea" with nowhere to buy and no payment link — never reservable
                flash(_t("claim_no_route", lang), "err")
                raise _Abort()
            # server-side card rules: the only valid routes are the ones the item has
            give_cash = (request.form.get("give") == "cash" and routes["cash"]) or not routes["store"]
            price_minor = int(item["price_nis"]) * 100
            if chip_minor:
                give_cash, amount_minor, currency = False, chip_minor, "ILS"
            else:
                amount_minor = (price_minor * qty or None) if give_cash else None  # no price: the guest decides
                currency = "ILS" if give_cash else None
            claim_id, token = _insert_claim(
                db, reg["id"], item_id, name, _guest_email(), (request.form.get("message") or "").strip()[:1000],
                qty, "chip" if chip_minor else "cash" if give_cash else "item", amount_minor, currency,
                price_minor, form_key, lang)
            result.update(claim_id=claim_id, reg=dict(reg), item=dict(item), token=token, qty=qty,
                          give_cash=give_cash, name=name, chip_minor=chip_minor)
    except _Abort as ab:
        if request.form.get("give") == "chip":  # back to the item the guest was chipping in on
            return ab.response or redirect(url_for("registry", slug=slug) + f"#item-{item_id}")
        return ab.response or redirect(url_for("registry", slug=slug))

    return _claim_made(db, result["reg"], result["item"], result["claim_id"], result["token"], result["qty"],
                       result["give_cash"], result["chip_minor"], form_key, lang)


def _claim_made(db, reg, item, claim_id, token, qty, give_cash, chip_minor, form_key, lang):
    """After one gift is reserved (its own form, or a basket holding a single gift): tell the couple, send the
    guest their link, and go to the private page. The guest's name, email and message come from the form."""
    _remember_claim_token(form_key, token)
    extra = {}
    if chip_minor:
        owner = db.execute("SELECT lang FROM users WHERE id=?", (reg["user_id"],)).fetchone()
        extra["amount"] = ob_money.fmt_minor(chip_minor, "ILS",
                                             owner["lang"] if owner and owner["lang"] in ("en", "he") else lang)
    notify_owner(db, reg, "mail_reserved_chip" if chip_minor
                 else "mail_reserved_cash" if give_cash else "mail_reserved_item", lang, to_helpers=True,
                 item=item, qty=max(qty, 1), name=(request.form.get("guest_name") or "").strip()[:120],
                 guest_message=(request.form.get("message") or "").strip()[:1000], **extra)
    if _guest_email():
        send_guest_link(db, claim_id, token, _guest_email(), lang)
    elif (request.form.get("guest_email") or "").strip():
        flash(_t("guest_email_unusable", lang), "err")  # typed, but not one valid address: say so
    track("reservation", owner_uid=reg["user_id"])
    return redirect(url_for("guest_manage", token=token))


CHIP_SUGGEST_FROM = 1500  # shekels: the list check suggests chip-in for an open gift priced at least this
CHIP_MIN = 20  # shekels: the smallest chip-in (or whatever is left, when less)


def _chip_amount_minor(item, br, cash_ok, lang):
    """Validate a guest's chip-in against the item and what's already given (`br` is the item's
    item_claim_breakdown row, read inside the caller's write transaction so two guests can't
    over-fund). Returns the amount in agorot; otherwise flashes why and raises _Abort."""
    price = int(item["price_nis"] or 0)
    if (not item["chip_in"] or not cash_ok or item["qty_wanted"] != 1 or price <= 0
            or (br["committed"] and not br.get("chip_full"))):
        flash(_t("chip_closed", lang), "err")
        raise _Abort()
    remaining = price - br["chip_minor"] // 100
    if remaining <= 0:
        flash(_t("gifted", lang), "err")
        raise _Abort()
    raw = (request.form.get("chip_amount") or "").strip()
    if not raw:
        preset = (request.form.get("chip_preset") or "").strip()
        raw = str(remaining) if preset == "rest" else preset
    if not re.fullmatch(r"[0-9]{1,7}", raw) or int(raw) <= 0:
        flash(_t("chip_bad_amount", lang), "err")
        raise _Abort()
    amount = int(raw)
    if amount > remaining:
        flash(tf("chip_over", lang, amount=ob_money.fmt_minor(remaining * 100, "ILS", lang)), "err")
        raise _Abort()
    if amount < min(CHIP_MIN, remaining):
        flash(tf("chip_under", lang, amount=ob_money.fmt_minor(min(CHIP_MIN, remaining) * 100, "ILS", lang)), "err")
        raise _Abort()
    return amount * 100


def _guest_email():
    """The optional guest email from a reserve/cash form, or "" when it isn't one valid address."""
    email = (request.form.get("guest_email") or "").strip()
    return email if ob_security.valid_email(email) else ""


HOLD_DAYS = 14  # how long a reservation is kept (the texts and the terms say 14 days)


def _insert_claim(db, reg_id, item_id, name, email, message, qty, kind, amount_minor, currency, price_minor,
                  form_key, lang, days=HOLD_DAYS, group_id=None, by="guest"):
    """The one place a guest reservation row is written (claim_item and the concierge form both use it): a
    'reserved' claim held for `days` (None: until someone says otherwise), a fresh recovery token (only its hash is stored) and the audit event.
    Runs inside the caller's write transaction, after _sent_before(db, form_key). Returns (claim_id, raw token)."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    token = ob_security.new_token()
    cur = db.execute(
        "INSERT INTO claims (registry_id, item_id, guest_name, guest_email, message,"
        " qty, kind, status, amount_minor, currency, price_snapshot_minor,"
        " price_snapshot_currency, token_hash, token_created_at, idempotency_key,"
        " expires_at, lang, group_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (reg_id, item_id, name, email, message, qty, kind, "reserved", amount_minor, currency,
         price_minor, "ILS", ob_security.hash_token(token), now.strftime("%Y-%m-%d %H:%M:%S"),
         form_key or None, (now + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S") if days else None, lang, group_id))
    _log_claim_event(db, cur.lastrowid, "reserved", by)
    return cur.lastrowid, token


def _reserve_store_item(db, reg_id, item_id, name, email, message, lang, days=HOLD_DAYS, qty=1):
    """Reserve `qty` of a registry item for a guest who will get it from the store, with claim_item's
    checks (registry open, enough of them left, nobody chipping in) and its claim row. Call inside write_txn; on a
    refusal it flashes why and raises _Abort. Returns (claim_id, token)."""
    reg = db.execute("SELECT * FROM registries WHERE id=?", (reg_id,)).fetchone()
    item = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=? AND archived=0",
                      (item_id, reg_id)).fetchone()
    if not reg or not item:
        abort(404)
    if reg["closed_at"]:
        flash(_t("reg_closed_flash", lang), "err")
        raise _Abort()
    br = item_claim_breakdown(reg_id).get(item_id) or _blank_breakdown()
    if item["qty_wanted"] - br["committed"] < max(1, qty):
        flash(_t("gifted", lang), "err")
        raise _Abort()
    if br["chip_count"]:
        flash(_t("chip_only", lang), "err")
        raise _Abort()
    return _insert_claim(db, reg_id, item_id, name, email, message, qty, "item", None, None,
                         int(item["price_nis"]) * 100, None, lang, days)


def _cancel_claim_row(db, claim_id, by):
    """Mark a claim cancelled by 'guest' or 'owner' and log it (inside the caller's write transaction)."""
    db.execute("UPDATE claims SET status='cancelled', cancelled_by=?, cancelled_at=? WHERE id=?",
               (by, datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"), claim_id))
    _log_claim_event(db, claim_id, "cancelled", by)
    _keep_group_message(db, claim_id)


_MESSAGE_RANK = {"received": 0, "reported": 0, "reserved": 1}


def _keep_group_message(db, claim_id):
    """Several gifts given together carry the guest's message once. When the gift holding it is cancelled, or another
    one is on its way while this one isn't, move the message there, so the couple never loses it with a gift.
    Inside the caller's write transaction."""
    rows = db.execute(
        "SELECT id, status, message FROM claims WHERE group_id IS NOT NULL AND group_id="
        "(SELECT group_id FROM claims WHERE id=?) ORDER BY id", (claim_id,)).fetchall()
    holder = next((r for r in rows if r["message"]), None)
    if not holder:
        return
    best = min(rows, key=lambda r: _MESSAGE_RANK.get(r["status"], 9))  # the first of the best-placed ones
    if _MESSAGE_RANK.get(best["status"], 9) < _MESSAGE_RANK.get(holder["status"], 9):
        db.execute("UPDATE claims SET message=? WHERE id=?", (holder["message"], best["id"]))
        db.execute("UPDATE claims SET message='' WHERE id=?", (holder["id"],))


class _Abort(Exception):
    """Internal control-flow signal to bail out of a write_txn block cleanly
    (rolls back the transaction) while keeping the flash message set above.
    Optionally carries a specific response to return (e.g. straight to the
    guest's own /g/<token> on a remembered duplicate form_key)."""
    def __init__(self, response=None):
        super().__init__()
        self.response = response


@app.route("/r/<slug>/bracha", methods=["POST"])
def bracha_add(slug):
    """A guest's bracha without a gift: name + message, read only by the couple."""
    if rate_limited("bracha", limit=6, per=600):
        abort(429)
    if is_spam():
        return redirect(url_for("registry", slug=slug))
    lang = current_lang()
    db = get_db()
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
    if not reg or reg["visibility"] == "draft":
        abort(404)
    name = (request.form.get("guest_name") or "").strip()[:120]
    message = (request.form.get("message") or "").strip()[:1000]
    if not name or not message:
        flash(_t("bracha_required", lang), "err")
        return redirect(url_for("registry", slug=slug, _anchor="bracha"))
    form_key = sent_key(same=()) or None
    try:
        db.execute("INSERT INTO brachos (registry_id, guest_name, message, lang, form_key) VALUES (?,?,?,?,?)",
                   (reg["id"], name, message, lang, form_key))
    except sqlite3.IntegrityError:  # the same form sent twice: already saved
        return redirect(url_for("registry", slug=slug, bracha="sent", _anchor="bracha"))
    notify_owner(db, reg, "mail_bracha", lang, to_helpers=True, name=name, message=message)
    track("bracha", owner_uid=reg["user_id"])
    return redirect(url_for("registry", slug=slug, bracha="sent", _anchor="bracha"))


@app.route("/r/<slug>/us", methods=["POST"])
def us_details(slug):
    """The couple's Zelle / US account, only when a guest asks for it (POST with the form token, rate limited)."""
    if rate_limited("us_details", limit=20, per=600, shared=1):
        abort(429)
    reg = _basket_registry(get_db(), slug)
    us = reg_us(reg)
    if not us:
        abort(404)
    track("us_details_shown", owner_uid=reg["user_id"])
    if wants_json():
        resp = jsonify(ok=True, html=render_template("_us_details.html", us=us))
    else:
        resp = app.make_response(render_template("us_details.html", reg=reg, us=us))
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


@app.route("/r/<slug>/cash", methods=["POST"])
def cash_gift(slug):
    if rate_limited("cash", limit=15, per=600):
        abort(429)
    if is_spam():
        return redirect(url_for("registry", slug=slug))
    lang = current_lang()
    db = get_db()
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
    if not reg or (reg["visibility"] == "draft" and not can_manage(reg)):
        abort(404)
    if reg["closed_at"]:
        flash(_t("reg_closed_flash", lang), "err")
        return redirect(url_for("registry", slug=slug))
    name = (request.form.get("guest_name") or "").strip()[:120]
    currency = (request.form.get("currency") or "ILS").upper()
    if currency not in ob_money.CURRENCIES:
        currency = "ILS"
    if not name:
        flash(_t("claim_name_required", lang), "err")
        return redirect(url_for("registry", slug=slug))
    try:
        # optional: blank (or 0) stores no amount, so the couple never sees "₪0"
        amount_minor = ob_money.to_minor(request.form.get("amount") or "0", currency) or None
    except ValueError:
        flash(_t("form_error", lang), "err")
        return redirect(url_for("registry", slug=slug))
    form_key = sent_key()
    token = ob_security.new_token()
    try:
        with ob_db.write_txn(db):
            was = _sent_before(db, form_key)
            if was:   # the same form sent twice
                raise _Abort(_basket_done(was, done=None))
            cur = db.execute(
                "INSERT INTO claims (registry_id, item_id, guest_name, guest_email, message,"
                " qty, kind, status, amount_minor, currency, token_hash, token_created_at,"
                " idempotency_key, lang) VALUES (?, NULL, ?, ?, ?, 1, 'cash', 'reported', ?, ?, ?, ?, ?, ?)",
                (reg["id"], name, _guest_email(),
                 (request.form.get("message") or "").strip()[:1000], amount_minor, currency,
                 ob_security.hash_token(token), datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"),
                 form_key or None, lang))
            _log_claim_event(db, cur.lastrowid, "reported", "guest")
    except _Abort as ab:
        return ab.response
    _remember_claim_token(form_key, token)
    _owner_lang = db.execute("SELECT lang FROM users WHERE id=?", (reg["user_id"],)).fetchone()
    _ol = _owner_lang["lang"] if _owner_lang and _owner_lang["lang"] in ("en", "he") else lang
    notify_owner(db, reg, "mail_cash", lang, to_helpers=True, name=name,
                 guest_message=(request.form.get("message") or "").strip()[:1000],
                 amount=(ob_money.fmt_minor(amount_minor, currency, _ol) if amount_minor is not None
                         else _t("mail_cash_no_amount", _ol)))
    if _guest_email():
        send_guest_link(db, cur.lastrowid, token, _guest_email(), lang)
    elif (request.form.get("guest_email") or "").strip():
        flash(_t("guest_email_unusable", lang), "err")
    track("guest_report", owner_uid=reg["user_id"])
    return redirect(url_for("guest_manage", token=token))


# ---------------------------------------------------------------- guest manage
@app.route("/g/<token>")
def guest_manage(token):
    db = get_db()
    claim = _claim_by_token(db, token)
    if not claim:
        abort(404)
    order = concierge_of_claim(db, claim["id"])
    if order is not None:   # we order this one: its own page says where it is, this one would tell them to buy it
        return redirect(url_for("concierge_track", token=concierge_track_token(order["id"])))
    reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
    item = None
    if claim["item_id"]:
        item = db.execute("SELECT * FROM registry_items WHERE id=?", (claim["item_id"],)).fetchone()
    days_to_simcha = None
    if reg["event_date"]:
        try:
            days_to_simcha = (date.fromisoformat(reg["event_date"][:10]) - date.today()).days
        except ValueError:
            pass
    over = hold_over(claim)
    return render_template("guest_manage.html", claim=claim, reg=reg, item=item, days_to_simcha=days_to_simcha,
                           status="expired" if over else claim["status"],
                           can_again=over and can_reserve_again(db, reg, claim, item),
                           can_longer=can_hold_longer(db, reg, claim, item),
                           can_sign=can_sign(claim), split=split_offer(claim, reg, item),
                           can_order=can_order_instead(db, reg, claim, item) is not None,
                           token=token, pay_links=reg_pay_links(reg), bank=reg_bank(reg), us=reg_us(reg),
                           can_email=ob_mail.configured(), can_undo=can_take_back(db, claim),
                           cal=guest_cal(claim, reg, item, token, current_lang()),
                           just_done=request.args.get("done") == "1")


# ---------------------------------------------------------------- in the guest's own calendar (2026-12-30)
# A .ics file (iPhone, Outlook, any calendar) or Google's "add this event" page: the simcha's date, and for a reserved gift the day to buy it.
# Nothing is stored and no email is sent, so it works for a guest who gave no address too.

def _simcha_day(reg):
    """The simcha's date when it's today or later, for a registry guests can see; else None."""
    ev = _event_day(reg["event_date"])
    return ev if ev and ev >= _today() and reg["visibility"] != "draft" else None


def buy_by_day(claim):
    """The day before a reservation stops being held (in Israel), moved back past Shabbos and Yom Tov, never before today.
    None when nothing is held for the guest: cash, money toward a gift, reported, run out."""
    if claim["status"] != "reserved" or not claim["expires_at"] or hold_over(claim) or claim["kind"] in ("cash", "chip"):
        return None
    try:
        ends = utc_to_il(datetime.strptime(claim["expires_at"][:19], "%Y-%m-%d %H:%M:%S")).date()
    except ValueError:
        return None
    today = _today()
    day = ends - timedelta(days=1)
    while day > today and il_rest_day(day):
        day -= timedelta(days=1)
    return max(day, today)


def _simcha_event(reg, lang):
    day = _simcha_day(reg)
    if not day:
        return None
    names = pick(reg, "couple_names", lang) or pick(reg, "title", lang)
    what = _t(EVENT_TYPES.get(reg["event_type"], "event_other"), lang)
    summary = tf("cal_simcha_title", lang, names=names, what=what)
    desc = tf("cal_simcha_desc", lang, url=mail_url("registry", lang, slug=reg["slug"]))
    return day, summary, desc, ob_ics.event("simcha-%d@ourbayis" % reg["id"], day, summary, desc, stamp=_today())


def _buy_event(claim, reg, item, lang):
    """The day to buy the gift, or None. Not while the couple may not want it any more (removed, or the registry hidden or closed): they're
    asked, and until they answer nobody is reminded to buy it (ob_mail.still_due)."""
    day = buy_by_day(claim)
    if not day or item is None or not (claim["still_wanted"] == 1 or _reg_open(reg) and not item["archived"]):
        return None
    names = pick(reg, "couple_names", lang) or pick(reg, "title", lang)
    summary = tf("cal_buy_title", lang, names=names)
    ends = utc_to_il(datetime.strptime(claim["expires_at"][:19], "%Y-%m-%d %H:%M:%S")).date()
    # No link to the guest's own page: a calendar is synced and shared, and that link is the key to their reservation.
    desc = tf("cal_buy_desc", lang, brand=BRAND, gift=pick(item, "name", lang), date=format_date(ends.isoformat(), lang))
    if reg["visibility"] != "draft":
        desc += " " + tf("cal_simcha_desc", lang, url=mail_url("registry", lang, slug=reg["slug"]))
    return day, summary, desc, ob_ics.event("gift-%d@ourbayis" % claim["id"], day, summary, desc, alarm_hour=9, stamp=_today())


def _ics_response(text, name):
    resp = app.response_class(text, mimetype="text/calendar")
    resp.headers["Content-Disposition"] = 'attachment; filename="%s.ics"' % name
    resp.headers["Cache-Control"] = "no-store"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


def simcha_cal(reg, lang):
    """{ics, google} for the registry page, or None (Jinja)."""
    ev = _simcha_event(reg, lang)
    if not ev:
        return None
    day, summary, desc, _ = ev
    return dict(ics=url_for("simcha_ics", slug=reg["slug"], lang=lang if lang == "he" else None),
                google=ob_ics.google_link(day, summary, desc))


def guest_cal(claim, reg, item, token, lang):
    """{ics, google, buy_on} for a guest's page of their gift, or None. Google gets the buying day when there is one (one event a link)."""
    if claim["status"] == "cancelled" or hold_over(claim):
        return None
    buy, simcha = _buy_event(claim, reg, item, lang), _simcha_event(reg, lang)
    first = buy or simcha
    if not first:
        return None
    return dict(ics=url_for("guest_ics", token=token, lang=lang if lang == "he" else None),
                google=ob_ics.google_link(first[0], first[1], first[2]), buy_on=buy[0].isoformat() if buy else None)


@app.route("/r/<slug>/simcha.ics")
def simcha_ics(slug):
    db = get_db()
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
    if not reg or reg["visibility"] == "draft":
        abort(404)
    ev = _simcha_event(reg, current_lang())
    if not ev:
        abort(404)
    return _ics_response(ob_ics.calendar([ev[3]], name=BRAND), "simcha")


@app.route("/g/<token>/calendar.ics")
def guest_ics(token):
    db = get_db()
    claim = _claim_by_token(db, token)
    if not claim or claim["status"] == "cancelled" or hold_over(claim):
        abort(404)
    reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
    item = db.execute("SELECT * FROM registry_items WHERE id=?", (claim["item_id"],)).fetchone() if claim["item_id"] else None
    lang = current_lang()
    ours = claim_order(db, claim["id"])   # (we order it: the link was on the page as it stood before)
    evs = [e[3] for e in (None if ours else _buy_event(claim, reg, item, lang), _simcha_event(reg, lang)) if e]
    if not evs:
        abort(404)
    return _ics_response(ob_ics.calendar(evs, name=BRAND), "gift")


# ---------------------------------------------------------------- a card from the guest (2026-12-24)
# Drawn in the guest's own browser (app.js), so nothing written on it is sent or kept. It opens with the couple's
# name filled in from a registry (?r=slug), and also the guest's name and message from their own private page.
CARD_COLOURS = {  # cover key -> (paper, ink of the big line)
    "rimonim": ("#fdf3ee", "#8f2437"), "olive": ("#f4f7ee", "#3f5a2a"), "yerushalayim": ("#fdf6e9", "#8a4b12"),
    "candles": ("#eef1f8", "#27365c"), "tiles": ("#eef5fb", "#1f4e86"), "blush": ("#ffffff", "#c4314b"),
}
CARD_KINDS = ("wedding", "bar", "baby", "home", "chessed", "other", "thanks")


def _card_page(to="", sender="", text="", kind="wedding", back=None, head="", mode="gift", design=None, link=""):
    """`mode`: gift (to a couple), thanks (from a couple), share (a couple's own registry, with its QR code)."""
    kind = kind if kind in CARD_KINDS else "other"
    return render_template("card.html", to=to, sender=sender, text=text, kind=kind, kinds=CARD_KINDS, back=back,
                           head=head, mode=mode, link=link, picked=design if design in CARD_COLOURS else "rimonim",
                           designs=[k for k in CARD_COLOURS], colours=CARD_COLOURS)


@app.route("/card")
def card_page():
    """A card to print or send: anyone, for any simcha."""
    slug, reg = (request.args.get("r") or "").strip(), None
    if slug:
        reg = get_db().execute("SELECT * FROM registries WHERE slug=? AND visibility!='draft'",
                               (current_slug(get_db(), slug),)).fetchone()
    if not reg:
        return _card_page()
    return _card_page(to=pick(reg, "couple_names", current_lang()), kind=reg["event_type"],
                      back=url_for("registry", slug=reg["slug"]))


@app.route("/g/<token>/card")
def gift_card_page(token):
    db = get_db()
    claim = _claim_by_token(db, token)
    if not claim:
        abort(404)
    reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
    return _card_page(to=pick(reg, "couple_names", current_lang()), sender=claim["guest_name"], text=claim["message"],
                      kind=reg["event_type"], back=url_for("guest_manage", token=token))


@app.route("/b/<token>/card")
def basket_card_page(token):
    db = get_db()
    group = _group_by_token(db, token)
    reg = db.execute("SELECT * FROM registries WHERE id=?", (group["registry_id"],)).fetchone()
    claims = [r["claim"] for r in _group_rows(db, group["id"])]
    return _card_page(to=pick(reg, "couple_names", current_lang()), sender=claims[0]["guest_name"] if claims else "",
                      text=next((c["message"] for c in claims if c["message"]), ""),
                      kind=reg["event_type"], back=url_for("guest_basket", token=token))


@app.route("/dashboard/thanks/<anchor>/card")
@login_required
def thanks_card_page(anchor):
    """The couple's thank-you card for one gift: `anchor` is a claim's id, or o<id> for a gift from outside the list
    (the same names thanks.html gives its notes)."""
    reg, db = user_registry(), get_db()
    m = re.fullmatch(r"(o?)([0-9]{1,12})", anchor)
    if not reg or not m:
        abort(404)
    if m[1]:
        row = db.execute("SELECT * FROM outside_gifts WHERE id=? AND registry_id=?", (int(m[2]), reg["id"])).fetchone()
        gift = row and dict(row, kind="outside", guest_name=row["giver_name"], item_name=row["gift"], item_name_he=None)
    else:
        gift = next((g for g in _thanks_gifts(db, reg) if int(m[2]) in [x["id"] for x in g["all"]]), None)
    if not gift:
        abort(404)
    lang = gift["lang"] if gift["lang"] in ("en", "he") else current_lang()
    # the note without its greeting and signature: the card has its own lines for those
    words = "\n\n".join(_thanks_note(reg, gift, lang)["body"].split("\n\n")[1:-1])
    return _card_page(to=_givers_text(gift["givers"], lang) if gift.get("givers") else gift["guest_name"] or "", sender=pick(reg, "couple_names", lang), text=words, kind="thanks",
                      head=_t("card_head_thanks", lang), mode="thanks", design=ob_covers.cover_of(reg),
                      back=url_for("dashboard_thanks", _anchor=f"thanks-{anchor}"))


@app.route("/registry/share/picture")
@login_required
def share_picture():
    """A picture of the registry with its QR code, for a WhatsApp status or a sign at the vort."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("dashboard"))
    if reg["visibility"] == "draft":   # nobody could open the link yet; the share page says so
        return redirect(url_for("registry_share"))
    return _card_page(to=pick(reg, "couple_names", current_lang()), mode="share", design=ob_covers.cover_of(reg),
                      head=_t("card_head_share", current_lang()), text=_t("card_text_share", current_lang()),
                      link=registry_share_url(reg["slug"]), back=url_for("registry_share"))


def hold_over(claim):
    """Has this reservation run out? Also before `manage.py expire-claims` has flipped its status."""
    return claim["status"] == "expired" or bool(
        claim["status"] == "reserved" and claim["expires_at"] and claim["expires_at"] <= _utc_stamp())


def can_reserve_again(db, reg, claim, item):
    """Can a guest whose hold ran out have the same gift back? By claim_item's rules: the registry is open, the gift
    is still on it and can still be given this way, and enough of it is left. Not a gift we order (concierge)."""
    if item is None or item["archived"] or reg["closed_at"] or reg["visibility"] == "draft":
        return False
    if db.execute("SELECT 1 FROM concierge_requests WHERE claim_id=?", (claim["id"],)).fetchone():
        return False
    br = item_claim_breakdown(reg["id"]).get(item["id"]) or _blank_breakdown()
    if claim["kind"] == "chip":
        return bool(item["chip_in"] and reg_cash_ok(reg) and item["qty_wanted"] == 1 and not br["committed"]
                    and br["chip_minor"] + claim["amount_minor"] <= int(item["price_nis"] or 0) * 100)
    routes = item_routes(item, reg_cash_ok(reg))
    return bool(routes["cash" if claim["kind"] == "cash" else "store"] and not br["chip_count"]
                and item["qty_wanted"] - br["committed"] >= claim["qty"])


def _reserve_again(db, claim, item):
    """The hold ran out and the gift is still free: the same claim is reserved for another 14 days, at the price the
    couple lists now. It gets no second "gentle reminder". Inside the caller's write transaction; returns the hold's
    new end."""
    until = _utc_stamp(timedelta(days=HOLD_DAYS))
    price_minor, amount_minor = claim["price_snapshot_minor"], claim["amount_minor"]
    if claim["kind"] != "chip":
        price_minor = int(item["price_nis"] or 0) * 100
        amount_minor = (price_minor * claim["qty"] or None) if claim["kind"] == "cash" else None
    db.execute("UPDATE claims SET status='reserved', expires_at=?, reminded_at=COALESCE(reminded_at, ?),"
               " price_snapshot_minor=?, amount_minor=? WHERE id=?",
               (until, _utc_stamp(), price_minor, amount_minor, claim["id"]))
    _log_claim_event(db, claim["id"], "reserved", "guest", "reserved again")
    _keep_group_message(db, claim["id"])
    return until


HOLD_LONGER_WITHIN = 9  # days before the end: from when the "gentle reminder" (manage.py, after 5 of the 14 days) goes out


def can_hold_longer(db, reg, claim, item):
    """Can a guest keep a gift reserved for another 14 days? Only in the last days of the hold."""
    return bool(claim["status"] == "reserved" and claim["expires_at"] and not hold_over(claim)
                and claim["expires_at"] <= _utc_stamp(timedelta(days=HOLD_LONGER_WITHIN))
                and hold_is_theirs(db, reg, claim, item))


def hold_is_theirs(db, reg, claim, item):
    """Is this a reservation the guest may extend, now or in its last days? The registry is open and the gift is still
    on it. Not a gift we order (concierge): that hold isn't theirs to change."""
    if item is None or item["archived"] or reg["closed_at"] or reg["visibility"] == "draft":
        return False
    return not db.execute("SELECT 1 FROM concierge_requests WHERE claim_id=?", (claim["id"],)).fetchone()


def _hold_longer(db, claim):
    """Another 14 days from today. The amount stays as it was: the money may already be on its way. No "gentle
    reminder" after this. Inside the caller's write transaction; returns the hold's new end."""
    until = _utc_stamp(timedelta(days=HOLD_DAYS))
    db.execute("UPDATE claims SET expires_at=?, reminded_at=COALESCE(reminded_at, ?) WHERE id=?",
               (until, _utc_stamp(), claim["id"]))
    _log_claim_event(db, claim["id"], "reserved", "guest", "held longer")
    return until


HOLD_ENDING_DAYS = 2      # the daily job writes this long before a hold ends
HOLD_ENDING_QUIET = 3     # days since the "gentle reminder": never two emails about one gift close together
HOLD_ENDING_LIMIT = 200   # per run


def send_hold_endings(db):
    """Queue one email for each reservation that runs out in the next two days, while the guest can still extend it (sooner
    before Shabbos or Yom Tov, when nothing goes out). Extended, it gets another one before its new end (`claims.ending_mailed`
    holds the end it was sent for). Gifts reserved together share one. Needs a request context (mail_url). Returns how many were queued."""
    rows = db.execute(
        "SELECT * FROM claims WHERE status='reserved' AND guest_email != '' AND expires_at > ? AND expires_at <= ?"
        " AND ending_mailed != expires_at AND reminded_at <= ? ORDER BY expires_at, id",
        (_utc_stamp(), _utc_stamp(timedelta(days=HOLD_ENDING_DAYS + il_rest_ahead())),
         _utc_stamp(-timedelta(days=HOLD_ENDING_QUIET)))).fetchall()
    mails = {}   # one per basket, or per gift
    for c in rows:
        reg = db.execute("SELECT * FROM registries WHERE id=?", (c["registry_id"],)).fetchone()
        item = db.execute("SELECT * FROM registry_items WHERE id=?", (c["item_id"],)).fetchone()
        if can_hold_longer(db, reg, c, item):
            mails.setdefault(("b", c["group_id"]) if c["group_id"] else ("g", c["id"]), []).append(c)
    sent = 0
    for claims in list(mails.values())[:HOLD_ENDING_LIMIT]:
        first = claims[0]
        with ob_db.write_txn(db):   # marked and queued together, so it never goes out twice
            for c in claims:
                db.execute("UPDATE claims SET ending_mailed=expires_at WHERE id=?", (c["id"],))
            sent += notify_guest(db, first, "mail_hold_ending", more=len(claims) - 1, note=lambda lg, page: _t(
                "mail_hold_ending_note", lg).format(until=format_date(first["expires_at"][:10], lg), page=page)
                + order_instead_note(db, claims, lg), about="remind:" + ",".join(str(c["id"]) for c in claims))
    return sent


def order_instead_note(db, claims, lang):
    """"We can order it for you", with the link, for an email about gifts a guest still has to buy; "" when we can't."""
    for c in claims:
        reg = db.execute("SELECT * FROM registries WHERE id=?", (c["registry_id"],)).fetchone()
        item = db.execute("SELECT * FROM registry_items WHERE id=?", (c["item_id"],)).fetchone()
        if can_order_instead(db, reg, c, item) is not None:
            link = mail_url("basket_hand_over" if c["group_id"] else "guest_order", lang, token=gift_page_token(c["id"], c["group_id"]))
            return "\n\n" + _t("mail_order_instead_many" if c["group_id"] else "mail_order_instead", lang).format(link=link)
    return ""


@app.route("/g/<token>/again", methods=["POST"])
def guest_again(token):
    """"Reserve it again" on a private page whose hold ran out, or "Hold it for 14 days from today" shortly before."""
    if rate_limited("claim", limit=15, per=600):
        abort(429)
    lang = current_lang()
    db = get_db()
    until = None
    with ob_db.write_txn(db):
        claim = _claim_by_token(db, token)
        if not claim:
            abort(404)
        reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
        item = db.execute("SELECT * FROM registry_items WHERE id=?", (claim["item_id"],)).fetchone()
        over = hold_over(claim)
        if over and can_reserve_again(db, reg, claim, item):
            until = _reserve_again(db, claim, item)
        elif can_hold_longer(db, reg, claim, item):
            until = _hold_longer(db, claim)
    if until:
        flash(tf("guest_again_done", lang, date=format_date(until[:10], lang)), "ok")
    elif not over:   # a second press, or an old tab
        flash(_t("guest_action_invalid", lang), "err")
    # else somebody took it in between: the page itself says so
    return redirect(url_for("guest_manage", token=token))


# ---- a reserved gift handed to us to order (2026-12-24)
def claim_order(db, claim_id):
    """The request we have for a guest's gift, or None. A cancelled one doesn't count."""
    return db.execute("SELECT * FROM concierge_requests WHERE claim_id=? AND status != 'cancelled' ORDER BY id DESC LIMIT 1",
                      (claim_id,)).fetchone()


def _order_line(db, claim, item):
    """Where our order of a guest's gift stands: dict(step, url), or None when it isn't ours to order."""
    row = claim_order(db, claim["id"])
    if row is None:
        return None
    lang = current_lang()
    store = (item["store"] if item is not None else "") or _t("the_store", lang)
    return dict(step=tf("conc_track_step_" + row["status"], lang, store=store), open=row["status"] != "delivered",
                url=url_for("concierge_track", token=concierge_track_token(row["id"])))


def can_order_instead(db, reg, claim, item):
    """What we would order if the guest hands us the gift they reserved to buy themselves, or None. By the hold's rules:
    still theirs, or run out and still free."""
    if claim["kind"] != "item" or claim["status"] not in ("reserved", "expired") or not CONCIERGE_ON:
        return None
    ok = can_reserve_again(db, reg, claim, item) if hold_over(claim) else hold_is_theirs(db, reg, claim, item)
    return concierge_ritem(db, item) if ok else None


@app.route("/g/<token>/order", methods=["GET", "POST"])
def guest_order(token):
    """"Have OurBayis order it for me" on a gift already reserved: the same gift, now ordered by us."""
    claim = _claim_by_token(get_db(), token)
    if not claim:
        abort(404)
    item = get_db().execute("SELECT * FROM registry_items WHERE id=?", (claim["item_id"],)).fetchone()
    return _held_order(claim["registry_id"], lambda db: [dict(claim=_claim_by_token(db, token), item=item)] if item else [],
                       url_for("guest_manage", token=token), url_for("guest_order", token=token))


@app.route("/b/<token>/order", methods=["GET", "POST"])
def basket_hand_over(token):
    """The same for gifts reserved together: every one we can order, or only the ones named by ?claim=."""
    group = _group_by_token(get_db(), token)
    ids = _basket_ids(request.values.getlist("claim")) or None
    return _held_order(group["registry_id"], lambda db: _group_rows(db, group["id"], ids),
                       url_for("guest_basket", token=token), url_for("basket_hand_over", token=token))


def _held_order(reg_id, read, back, action):
    """The order's page for gifts a guest holds, and sending it: the reservations stay theirs, only longer. `read(db)`
    gives the [{claim, item}] to look at, again inside the transaction."""
    if not CONCIERGE_ON:
        abort(404)
    db, lang = get_db(), current_lang()

    def ours():
        reg = db.execute("SELECT * FROM registries WHERE id=?", (reg_id,)).fetchone()
        out = []
        for r in read(db):
            what = can_order_instead(db, reg, r["claim"], r["item"])
            if what is not None:
                out.append(dict(item=r["item"], claim=r["claim"], order=what, qty=r["claim"]["qty"] or 1))
        return reg, out

    form_key = sent_key()
    was = _sent_before(db, form_key)
    if was:
        return _basket_done(was, done=None)   # the same form sent twice
    reg, orders = ours()
    if not orders:   # already ordered, bought, cancelled, or taken by someone else: their page says which
        flash(_t("order_instead_no", lang), "err")
        return redirect(back)
    first = orders[0]["claim"]
    posting = request.method == "POST"
    form = {k: (request.form.get(k) if posting else "" if k not in ("guest_name", "guest_email") else first[k]) or ""
            for k in ("guest_name", "guest_email", "guest_phone", "guest_country")}
    form = {k: v.strip()[:{"guest_name": 120, "guest_email": 200, "guest_phone": 40, "guest_country": 80}[k]]
            for k, v in form.items()}
    note = _basket_message() if posting else next((r["claim"]["message"] for r in orders if r["claim"]["message"]), "")

    def page(status=200):
        return render_template("basket_order.html", reg=reg, held=action, held_back=back, lines=[], rest_names=[], form=form,
                               note0=note, consent=bool(request.form.get("consent")), noindex=True,
                               **_concierge_sum_page(orders, reg=reg)), status

    if not posting:
        track("view:held_order")
        return page()
    if is_spam():
        return redirect(back)
    if rate_limited("concierge", limit=5, per=600):
        abort(429)
    bad = ("form_error" if not form["guest_name"] else
           "conc_err_email" if not ob_security.valid_email(form["guest_email"]) else
           "conc_err_need" if _need_by() is None else "conc_err_consent" if not request.form.get("consent") else None)
    if bad:
        flash(_t(bad, lang), "err")
        return page(400)
    form["currency"] = _concierge_currency()
    asked = [r["claim"]["id"] for r in orders]
    made = []
    with ob_db.write_txn(db):
        _once(db, form_key)
        reg, orders = ours()
        if [r["claim"]["id"] for r in orders] == asked:
            until = _utc_stamp(timedelta(days=CONCIERGE_HOLD_DAYS))
            for r, figures in zip(orders, _concierge_figures([(r["order"], r["qty"]) for r in orders])):
                c = r["claim"]
                db.execute("UPDATE claims SET status='reserved', expires_at=?, reminded_at=COALESCE(reminded_at, ?),"
                           " guest_email=CASE WHEN guest_email='' THEN ? ELSE guest_email END WHERE id=?",
                           (until, _utc_stamp(), form["guest_email"], c["id"]))
                _log_claim_event(db, c["id"], "reserved", "guest", "we order it")
                made.append(_concierge_insert(db, r["order"], figures, r["qty"], dict(form, note="" if made else note), lang,
                                              reg=reg, claim_id=c["id"], together=made[0] if made else 0, form_key=form_key))
            if len(made) > 1:
                db.execute("UPDATE concierge_requests SET together=? WHERE id=?", (made[0], made[0]))
    if not made:
        flash(_t("order_instead_no", lang), "err")
        return redirect(back)
    if len(made) > 1:
        _concierge_mails_many(db, made[0], reg)
    else:
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (made[0],)).fetchone()
        _concierge_mails(db, made[0], _concierge_item_row(db, row), reg)
    if not reg_address(reg, lang):   # the couple was told about the reservation; now we need to know where to send it
        _mail_order_reserved(db, reg, dict(orders[0]["item"]), form["guest_name"], lang, orders[0]["qty"])
    for _ in made:
        track("concierge_request")
    track("concierge_held_order")
    session.pop("conc_rest", None)
    return _order_sent(made[0])


FIND_GIFTS_MAX = 20  # links in one "here are your gifts" email


@app.route("/my-gifts", methods=["GET", "POST"])
def guest_find():
    """A guest who lost their private link types their address and gets one email with a link for each gift given with
    it. The page always answers the same, so it doesn't reveal who gave what. A gift we order for them has its own
    page (/concierge/find). 404 while the site can't send email."""
    if not ob_mail.configured():
        abort(404)
    lang = current_lang()
    if request.method == "GET":
        return render_template("guest_find.html", concierge_on=CONCIERGE_ON)
    email = (request.form.get("email") or "").strip()[:200]
    if not is_spam() and not ob_security.valid_email(email):
        flash(_t("gfind_bad", lang), "err")
        return redirect(url_for("guest_find"))
    if not (is_spam() or rate_limited("guest_find", limit=5, per=3600) or _mailed_enough(email) or not _mail_host_trusted()):
        _send_gift_links(get_db(), email, lang)
    flash(_t("gfind_done", lang), "ok")
    return redirect(url_for("guest_find"))


def _mailed_enough(email):
    """Five emails with links in an hour to one inbox, from however many browsers somebody types it in."""
    return ob_security.rate_limited(get_db(), "links_to", ob_security.hash_token(email.lower())[:32], 5, 3600)


def _send_gift_links(db, email, lang):
    """One email listing every gift given with this address (gifts given together share a link), newest first. One
    we order for them has the link to follow its order. Cancelled ones are left out. Nothing is sent when there are none."""
    rows = db.execute(
        "SELECT c.*, ri.name AS item_name, ri.name_he AS item_name_he, r.couple_names, r.couple_names_he,"
        " (SELECT MAX(q.id) FROM concierge_requests q WHERE q.claim_id=c.id) AS order_id"
        " FROM claims c JOIN registries r ON r.id=c.registry_id LEFT JOIN registry_items ri ON ri.id=c.item_id"
        " WHERE lower(c.guest_email)=lower(?) AND c.status != 'cancelled'"
        " ORDER BY c.id DESC", (email,)).fetchall()
    he = lang == "he"
    gifts = {}   # (group or claim) -> its rows, newest first
    for r in rows:
        gifts.setdefault(("b", r["group_id"]) if r["group_id"] else ("g", r["id"]), []).append(r)
    lines = []
    for made in list(gifts.values())[:FIND_GIFTS_MAX]:
        r = made[-1]
        name = pick(r, "item_name", lang) or _t("gift_cash", lang)
        if r["kind"] == "chip" and r["item_name"]:
            name = chip_label(r["amount_minor"], r["item_name"], r["item_name_he"], lang)
        if len(made) > 1:
            name = t_count("mail_remind_more", len(made) - 1, lang).format(item=name, n=len(made) - 1)
        couple = (r["couple_names_he"] if he and r["couple_names_he"] else r["couple_names"]) or _t("the_couple", lang)
        lines.append(tf("gfind_mail_line", lang, item=name, couple=couple) + "\n" + (
            concierge_track_url(r["order_id"], lang) if r["order_id"] else gift_page_url(r["id"], r["group_id"], lang)))
    if lines:
        body = tf("gfind_mail_body", lang, list="\n\n".join(lines))
        send_mail(email, _t("gfind_mail_subj", lang), body, html=mail_html(lang, body))


@app.route("/g/<token>/email", methods=["POST"])
def guest_email_link(token):
    """Email the guest their private /g/ link — for guests who skipped the
    optional email field and would otherwise lose the gift with the tab. The
    address is kept on the claim (only if none was given) so the reminder
    reaches them too."""
    lang = current_lang()
    db = get_db()
    email = (request.form.get("email") or "").strip()[:200]
    if not ob_security.valid_email(email):
        flash(_t("guest_email_link_bad", lang), "err")
        return redirect(url_for("guest_manage", token=token))
    if rate_limited("guest_link_mail", limit=5, per=3600) or _mailed_enough(email):
        abort(429)
    with ob_db.write_txn(db):
        claim = _claim_by_token(db, token)
        if not claim:
            abort(404)
        if not claim["guest_email"]:
            db.execute("UPDATE claims SET guest_email=? WHERE id=?", (email, claim["id"]))
    send_guest_link(db, claim["id"], token, email, lang)
    flash(_t("guest_email_link_sent", lang), "ok")
    return redirect(url_for("guest_manage", token=token))


@app.route("/g/<token>/report", methods=["POST"])
def guest_report(token):
    lang = current_lang()
    db = get_db()
    with ob_db.write_txn(db):
        claim = _claim_by_token(db, token)
        if not claim:
            abort(404)
        if claim["status"] not in ("reserved", "expired") or claim_order(db, claim["id"]):
            flash(_t("guest_action_invalid", lang), "err")
            return redirect(url_for("guest_manage", token=token))
        late = 1 if hold_over(claim) else 0
        note = " ".join((request.form.get("report_note") or "").split())[:500]
        amount_minor, currency = claim["amount_minor"], claim["currency"]
        if claim["kind"] == "cash" and amount_minor is None:   # a gift with no price: they can say what they sent
            typed = (request.form.get("currency") or "ILS").upper()
            try:
                amount_minor = ob_money.to_minor((request.form.get("amount") or "").strip() or "0", typed) or None
            except ValueError:
                flash(_t("guest_amount_bad", lang), "err")
                return redirect(url_for("guest_manage", token=token))
            currency = typed if typed in ob_money.CURRENCIES else "ILS"
        db.execute("UPDATE claims SET status='reported', reported_at=?, late=?, report_note=?, amount_minor=?,"
                   " currency=? WHERE id=?",
                   (datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"), late, note,
                    amount_minor, currency, claim["id"]))
        _log_claim_event(db, claim["id"], "reported", "guest", "late" if late else "")
        reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
        item = (db.execute("SELECT * FROM registry_items WHERE id=?", (claim["item_id"],)).fetchone()
                if claim["item_id"] else None)
    owner_lang = (db.execute("SELECT lang FROM users WHERE id=?", (reg["user_id"],)).fetchone() or {"lang": ""})["lang"]
    owner_lang = owner_lang if owner_lang in ("en", "he") else lang
    twice = _may_come_twice(db, [dict(claim=claim, item=item)] if late else [])
    # what they typed for a gift with no price: the couple reads it in the email, not only on the dashboard
    wrote = (ob_money.fmt_minor(amount_minor, currency) if claim["amount_minor"] is None and amount_minor else "")
    # the item row (its name is localised per reader), or a ready label via `item_label`
    if not item:
        mail_item = {"item_label": _t("gift_cash", owner_lang)}
    elif claim["kind"] == "chip":
        mail_item = {"item_label": chip_label(claim["amount_minor"], item["name"], item["name_he"], owner_lang)}
    else:
        mail_item = {"item": item}
    notify_owner(db, reg, "mail_reported", lang, to_helpers=True, qty=claim["qty"] or 1, name=claim["guest_name"],
                 note={lg: (_t("mail_reported_amount", lg).format(amount=wrote) if wrote else "")
                       + (_t("mail_reported_note", lg).format(note=note) if note else "") + twice[lg]
                       for lg in ("en", "he")},
                 **mail_item)
    track("guest_report", owner_uid=reg["user_id"])
    flash(_t("guest_report_done", lang), "ok")
    return redirect(url_for("guest_manage", token=token))


NAMES_MAX = 200   # everyone a gift is from


def can_sign(claim):
    """Can the guest still change the names and the message on their gift? Until the couple has thanked them."""
    return claim["status"] != "cancelled" and not claim["thanked"]


SPLIT_MAX = 10


def split_offer(claim, reg, item):
    """For a store gift still being given: {total, texts} to share its cost with friends. `texts` holds a ready message
    for 2 to SPLIT_MAX people. They settle it between them; the site takes no part in the money."""
    if (not item or not item["price_nis"] or claim["kind"] in ("cash", "chip")
            or claim["status"] not in ("reserved", "reported") or hold_over(claim) or reg["closed_at"]):
        return None
    lang, total = current_lang(), item["price_nis"] * (claim["qty"] or 1)
    name = pick(item, "name", lang) + (f" ×{claim['qty']}" if (claim["qty"] or 1) > 1 else "")
    rows = []
    for n in range(2, SPLIT_MAX + 1):
        each = "{:,}".format(-(-total // n))
        rows.append(dict(n=n, each=each, text=tf(
            "split_msg", lang, n=n, each=each, total="{:,}".format(total), item=name,
            couple=pick(reg, "couple_names", lang) or pick(reg, "title", lang), link=registry_share_url(reg["slug"]))))
    return rows


def _save_names(db, claims):
    """Put the names and the message from the form on these gifts (one, or all of a basket that weren't cancelled), and
    say how it went. Several gifts carry the message once. Inside the caller's write transaction."""
    lang = current_lang()
    names = " ".join((request.form.get("names") or "").split())[:NAMES_MAX]
    message = (request.form.get("message") or "").strip()[:1000]
    if not claims or not all(can_sign(c) for c in claims):
        return flash(_t("guest_action_invalid", lang), "err")
    if not names:
        return flash(_t("form_error", lang), "err")
    holder = next((c for c in claims if c["message"]), claims[0])["id"]
    for c in claims:
        db.execute("UPDATE claims SET guest_name=?, message=? WHERE id=?", (names, message if c["id"] == holder else "", c["id"]))
    _keep_group_message(db, holder)
    flash(_t("names_saved", lang), "ok")


@app.route("/g/<token>/names", methods=["POST"])
def guest_names(token):
    """Who the gift is from, and the message with it: friends who joined in, a name spelled wrong. The couple sees it on
    their page, in the thank-you note and in the keepsake."""
    if rate_limited("guest_names", limit=30, per=3600):
        abort(429)
    db = get_db()
    with ob_db.write_txn(db):
        claim = _claim_by_token(db, token)
        if not claim:
            abort(404)
        _save_names(db, [claim])
    return redirect(url_for("guest_manage", token=token))


TAKE_BACK_DAYS = 3  # a report taken back leaves the guest at least this long to buy it


def can_take_back(db, claim):
    """Can the guest say "I haven't bought or sent it yet"? Only while the couple hasn't confirmed it, and only for
    their own report: one made for them (a concierge order) is a purchase that really happened."""
    if claim["status"] != "reported":
        return False
    last = db.execute("SELECT actor FROM claim_events WHERE claim_id=? AND event='reported' ORDER BY id DESC LIMIT 1",
                      (claim["id"],)).fetchone()
    return bool(last and last["actor"] == "guest")


def _take_back(db, claim):
    """A guest pressed "I've bought/sent it" too early: the gift goes back to reserved. A general cash gift has no
    reservation to go back to, so it's cancelled. When the hold had run out and someone else has the gift by now, it
    goes back to expired: two guests must not hold one gift. Inside the caller's write transaction; returns the
    status it has now and the hold's new end (or None)."""
    if not claim["item_id"]:
        _cancel_claim_row(db, claim["id"], "guest")
        return "cancelled", None
    status, until = _back_to_hold(db, claim)
    own = claim["kind"] == "cash" and claim["price_snapshot_minor"] == 0   # they had typed the amount themselves
    db.execute("UPDATE claims SET status=?, reported_at=NULL, late=0, report_note='', thanked=0,"
               " expires_at=?, amount_minor=? WHERE id=?",
               (status, until, None if own else claim["amount_minor"], claim["id"]))
    _log_claim_event(db, claim["id"], status, "guest", "report taken back")
    _keep_group_message(db, claim["id"])
    return status, until if status == "reserved" else None


def _back_to_hold(db, claim):
    """(status, expires_at) for a reported or received gift that goes back to being only reserved: held for at least
    TAKE_BACK_DAYS more, or expired when its hold had run out and someone else has the gift by now."""
    if (claim["expires_at"] or "9") <= _utc_stamp() and _over_taken(db, claim):
        return "expired", claim["expires_at"]
    return "reserved", max(claim["expires_at"] or "", _utc_stamp(timedelta(days=TAKE_BACK_DAYS)))


def _over_taken(db, claim):
    """Is this claim's gift given more than once, counting this claim? (It was reported after its hold ran out and
    another guest had already taken the gift.)"""
    item = db.execute("SELECT * FROM registry_items WHERE id=?", (claim["item_id"],)).fetchone()
    br = item_claim_breakdown(claim["registry_id"]).get(claim["item_id"]) or _blank_breakdown()
    if claim["kind"] == "chip":
        return br["chip_minor"] > int(item["price_nis"] or 0) * 100 or (br["committed"] and not br.get("chip_full"))
    return gift_over(item, br)


def gift_over(item, br):
    """Is more of this gift given than the couple asked for? Or did guests start chipping in toward a gift that
    someone gives whole? For an item with at least one whole-gift claim; `br` is its item_claim_breakdown row."""
    return br["committed"] > item["qty_wanted"] or br["chip_count"] > 0


def _may_come_twice(db, rows):
    """{lang: text} for the couple's email about gifts reported after their hold ran out ([{claim, item}]): which of
    them another guest has taken meanwhile. Empty texts when none. A chip-in is money, so it can't come twice."""
    rows = [r for r in rows if r["item"] and r["claim"]["kind"] != "chip" and _over_taken(db, r["claim"])]
    return {lg: _t("mail_reported_twice", lg).format(item=", ".join(pick(r["item"], "name", lg) for r in rows))
            if rows else "" for lg in ("en", "he")}


_TAKEN_BACK = {"reserved": "guest_not_yet_done", "expired": "guest_not_yet_gone", "cancelled": "guest_not_sent_done"}


def _tell_taken_back(db, claim, item, status, until, lang):
    """The couple was told it's on its way, so they hear that it isn't."""
    reg = db.execute("SELECT * FROM registries WHERE id=?", (claim["registry_id"],)).fetchone()
    if status == "cancelled":
        notify_owner(db, reg, "mail_not_sent", lang, to_helpers=True, name=claim["guest_name"])
        return
    notify_owner(db, reg, "mail_not_yet", lang, to_helpers=True, item=item, qty=claim["qty"] or 1,
                 name=claim["guest_name"],
                 note={lg: (_t("mail_not_yet_held", lg).format(date=format_date(until[:10], lg)) if until
                            else _t("mail_not_yet_gone", lg)) for lg in ("en", "he")})


@app.route("/g/<token>/not-yet", methods=["POST"])
def guest_not_yet(token):
    if rate_limited("guest_not_yet", limit=10, per=3600):   # each one emails the couple
        abort(429)
    lang = current_lang()
    db = get_db()
    with ob_db.write_txn(db):
        claim = _claim_by_token(db, token)
        if not claim:
            abort(404)
        ok = can_take_back(db, claim)
        status, until = _take_back(db, claim) if ok else (None, None)
    if not ok:
        flash(_t("guest_action_invalid", lang), "err")
        return redirect(url_for("guest_manage", token=token))
    item = (db.execute("SELECT * FROM registry_items WHERE id=?", (claim["item_id"],)).fetchone()
            if claim["item_id"] else None)
    _tell_taken_back(db, claim, item, status, until, lang)
    flash(_t(_TAKEN_BACK[status], lang), "ok")
    return redirect(url_for("guest_manage", token=token))


@app.route("/g/<token>/cancel", methods=["POST"])
def guest_cancel(token):
    lang = current_lang()
    db = get_db()
    with ob_db.write_txn(db):
        claim = _claim_by_token(db, token)
        if not claim:
            abort(404)
        if claim["status"] not in ("reserved", "expired") or claim_order(db, claim["id"]):
            flash(_t("guest_action_invalid", lang), "err")
            return redirect(url_for("guest_manage", token=token))
        _cancel_claim_row(db, claim["id"], "guest")
    flash(_t("guest_cancel_done", lang), "ok")
    return redirect(url_for("guest_manage", token=token))


# ---------------------------------------------------------------- several gifts at once (registry v6)
BASKET_MAX = 20  # gifts per basket; the rate limit counts baskets, so this also caps rows per submit


def basket_ok(item, st, pay_links, cash_ok):
    """Can this gift go in a guest's basket? Open, not a chip-in, and with some way to give it."""
    return bool(st["left"] > 0 and not st["chip"] and (item["url"] or pay_links or cash_ok))


def _basket_ids(values):
    """Item ids from "12,15" / ["12", "15"]: junk dropped, no repeats, at most BASKET_MAX."""
    out = []
    for v in values:
        if re.fullmatch(r"[0-9]{1,12}", v.strip()) and int(v) not in out:
            out.append(int(v))
    return out[:BASKET_MAX]


def _basket_lines(db, reg, ids):
    """(lines, gone) for these ids in this registry, in the order picked. `gone` = gifts that are on the registry but
    can't be given any more; ids that aren't this registry's (or were removed) are dropped without a word."""
    if not ids:
        return [], []
    rows = {r["id"]: r for r in db.execute(
        "SELECT * FROM registry_items WHERE registry_id=? AND archived=0 AND id IN (%s)" % ",".join("?" * len(ids)),
        [reg["id"]] + ids)}
    pay_links, cash_ok = reg_pay_links(reg), reg_cash_ok(reg)
    breakdown = item_claim_breakdown(reg["id"])
    lines, gone = [], []
    for_all = request.form.get("give_all") if request.form.get("give_all") in BASKET_WAYS else None
    for i in ids:
        item = rows.get(i)
        if item is None:
            continue
        st = gift_status(item, breakdown)
        if not basket_ok(item, st, pay_links, cash_ok):
            gone.append(item)
            continue
        try:
            asked = max(1, int(request.form.get("qty_%d" % i) or 1))
        except ValueError:
            asked = 1
        store, cash, said = bool(item["url"]), cash_ok, for_all or request.form.get("give_%d" % i)
        order = concierge_ritem(db, item) if reg["visibility"] != "draft" else None   # what we'd order for them
        give = "order" if order is not None and said == "order" else "cash" if (cash and said == "cash") or not store else "buy"
        lines.append(dict(item=item, st=st, left=st["left"], asked=asked, qty=min(asked, st["left"]),
                          store=store, cash=cash, give=give, order=order, no_order=said == "order" and order is None and not for_all))
    return lines, gone


BASKET_WAYS = ("buy", "cash", "order")


def _basket_all(lines):
    """The one answer to "how would you like to give them?" that comes to what every gift has now, or "each". A gift that
    can't be given that way keeps its own: bought at its store, or the money when it has none."""
    if len(lines) < 2 or sum(1 for ln in lines if ln["store"] and (ln["cash"] or ln["order"])) < 2:
        return None
    for way in BASKET_WAYS:
        can = [ln for ln in lines if ln[{"buy": "store"}.get(way, way)]]
        if can and all(ln["give"] == (way if ln in can else "buy" if ln["store"] else "cash") for ln in lines):
            return way
    return "each"


def _basket_delivery(lines):
    """[(store, shekels)] for a guest who buys the basket's gifts themself: each store's published charge for all of them
    together, dearest first. A store we have no charge for, or one that delivers them for free, isn't listed."""
    buy = [ln for ln in lines if ln["store"] and ln["item"]["price_nis"]]
    fees = {}
    for ln, (fee, exact) in zip(buy, ob_delivery.quotes_together(
            [(ln["item"]["store"], ln["item"]["price_nis"] * ln["qty"], ln["item"], ln["qty"]) for ln in buy])):
        store = (ln["item"]["store"] or "").strip()
        fees[store] = fees.get(store, 0) + fee if exact and fees.get(store, 0) is not None else None
    return sorted(((s, n) for s, n in fees.items() if s and n), key=lambda x: (-x[1], x[0]))


def stores_with_more(items, breakdown, pay_links, cash_ok):
    """The stores with at least two open gifts that could come in one delivery. Jinja global, for the gift's window."""
    seen, more = set(), set()
    for r in items:
        store = (r["store"] or "").strip()
        if (r["url"] and r["price_nis"] and r["availability"] != "unavailable" and ob_delivery.one_parcel(store, r)
                and basket_ok(r, gift_status(r, breakdown), pay_links, cash_ok)):
            (more if store in seen else seen).add(store)
    return more


app.jinja_env.globals["stores_with_more"] = stores_with_more


BASKET_SAME = 3   # gifts offered from a store that is in the basket already


def _basket_same(db, reg, lines):
    """(store, gifts) the couple would also like from a store in the basket, as they'd come in the same delivery: from the
    store that charges the most for it. What they want most is first, then the least expensive."""
    if not lines or len(lines) >= BASKET_MAX:
        return None
    here = [ln["item"]["id"] for ln in lines] + _basket_ids([request.form.get("remove") or ""])   # not the one just taken out
    stores = [s for s, _n in _basket_delivery(lines)]
    pay_links, cash_ok, breakdown = reg_pay_links(reg), reg_cash_ok(reg), item_claim_breakdown(reg["id"])
    for store in stores:
        more = [r for r in db.execute(
            "SELECT * FROM registry_items WHERE registry_id=? AND archived=0 AND TRIM(store)=? AND url != '' AND price_nis > 0"
            " AND availability != 'unavailable' ORDER BY priority DESC, price_nis, id", (reg["id"], store))
            if r["id"] not in here and ob_delivery.one_parcel(store, r)
            and basket_ok(r, gift_status(r, breakdown), pay_links, cash_ok)]
        if more:
            return store, more[:BASKET_SAME]
    return None


def _basket_registry(db, slug):
    """The registry a guest may give from, or 404 (unknown, or a draft that isn't theirs)."""
    reg = db.execute("SELECT * FROM registries WHERE slug=?", (slug,)).fetchone()
    if not reg or (reg["visibility"] == "draft" and not can_manage(reg)):
        abort(404)
    return reg


def _basket_label(claim, item, lang):
    """"Kettle ×2 — from KSP" / "Kettle — ₪300 by payment link": one line of a several-gifts email."""
    name = pick(item, "name", lang)
    if (claim["qty"] or 1) > 1:
        name += " ×%d" % claim["qty"]
    if claim["kind"] == "cash":
        if claim["amount_minor"] is None:   # the couple set no price: any amount
            return tf("basket_line_cash_open", lang, item=name)
        return tf("basket_line_cash", lang, item=name, amount=ob_money.fmt_minor(claim["amount_minor"], "ILS", lang))
    if (item["store"] or "").strip():
        return tf("basket_line_store", lang, item=name, store=item["store"].strip())
    return name


def _basket_list(rows, lang):
    return "\n".join("• " + _basket_label(r["claim"], r["item"], lang) for r in rows)


def _group_rows(db, group_id, ids=None):
    """[{claim, item}] of one basket, oldest first (optionally only these claim ids)."""
    rows = []
    for c in db.execute("SELECT * FROM claims WHERE group_id=? ORDER BY id", (group_id,)).fetchall():
        if ids is None or c["id"] in ids:
            item = db.execute("SELECT * FROM registry_items WHERE id=?", (c["item_id"],)).fetchone()
            if item:
                rows.append(dict(claim=c, item=item))
    return rows


def _group_by_token(db, token):
    row = _row_by_token(db, "claim_groups", "basket", token)
    if not row:
        abort(404)
    return row


def send_basket_link(db, group, token, to, lang):
    """The guest's one email for everything they reserved together: the list, where to send it, and the link. Asked for
    again later, it lists only what is still held for them; with nothing held it is the link and the gifts' names."""
    reg = db.execute("SELECT * FROM registries WHERE id=?", (group["registry_id"],)).fetchone()
    made = _group_rows(db, group["id"])
    rows = [r for r in made if r["claim"]["status"] == "reserved" and not hold_over(r["claim"])]
    he = lang == "he"
    couple = (reg["couple_names_he"] if he and reg["couple_names_he"] else reg["couple_names"]) or _t("the_couple", lang)
    link = mail_url("guest_basket", lang, token=token)
    held = [r["claim"]["expires_at"] for r in rows if r["claim"]["expires_at"]]
    address = reg_address(reg, lang)
    where = ""
    if any(r["claim"]["kind"] == "item" for r in rows):
        where = "\n\n" + (_t("mail_guest_address", lang).format(address=address) if address
                         else _t("mail_guest_no_address", lang))
    if any(r["claim"]["kind"] not in ("cash", "chip") and r["item"]["variant"] for r in rows):
        where += _t("mail_guest_want_many", lang)
    if rows:
        body = _t("mail_guest_many_body", lang).format(
            couple=couple, items=_basket_list(rows, lang), address=where, link=link,
            held=_t("mail_guest_held", lang).format(date=format_date(min(held)[:10], lang)) if held else "")
    else:
        rows = [r for r in made if r["claim"]["status"] != "cancelled"] or made
        body = _t("mail_guest_many_again_body", lang).format(
            couple=couple, link=link, items="\n".join("• " + pick(r["item"], "name", lang) for r in rows))
    html = mail_html(lang, body, button=(_t("mail_btn_gifts_page", lang), link),
                     typed=[couple, address] + [r["item"]["name"] for r in rows])
    send_mail(to, _t("mail_guest_many_subj", lang).format(couple=couple), body, html=html)


@app.route("/r/<slug>/basket", methods=["GET", "POST"])
def basket_page(slug):
    """Several gifts in one go. GET ?items=12,15 lists them with the details asked once; POST reserves them all in
    one transaction or none: if somebody took one meanwhile the page comes back saying which, with everything typed
    still there. The basket itself lives in the guest's browser (static/app.js); nothing is stored until they send."""
    db = get_db()
    lang = current_lang()
    reg = _basket_registry(db, slug)
    if reg["closed_at"]:
        flash(_t("reg_closed_flash", lang), "err")
        return redirect(url_for("registry", slug=slug))
    if request.method == "GET":
        lines, gone = _basket_lines(db, reg, _basket_ids((request.args.get("items") or "")[:400].split(",")))
        return _basket_render(reg, lines, gone)

    ids = _basket_ids(request.form.getlist("item"))
    drop = request.form.get("remove") or ""
    add = _basket_ids([request.form.get("add") or ""])
    if drop or "add" in request.form or request.form.get("back"):   # one line removed or added, or back from the order: nothing is sent
        lines, gone = _basket_lines(db, reg, _basket_ids([str(i) for i in ids + add if str(i) != drop]))
        did = None   # what the press did, said on the page: it opens at its top again
        if drop in map(str, ids):
            did = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=? AND archived=0", (int(drop), reg["id"])).fetchone()
        elif add:
            did = next((ln["item"] for ln in lines if ln["item"]["id"] in add), None)
        return _basket_render(reg, lines, gone, did=did, out=bool(drop))
    ordering = any(ln["give"] == "order" for ln in _basket_lines(db, reg, ids)[0])
    if ordering and request.form.get("step") != "order" and (request.form.get("guest_name") or "").strip():
        lines, gone = _basket_lines(db, reg, ids)
        if _basket_fine(lines, gone):   # the full price first; the order is sent from there
            return _basket_order_render(reg, lines)
    if rate_limited("claim", limit=15, per=600):
        abort(429)
    if is_spam():
        return redirect(url_for("registry", slug=slug))
    name = (request.form.get("guest_name") or "").strip()[:120]
    message = _basket_message()
    form_key = sent_key()
    if ordering:
        if rate_limited("concierge", limit=5, per=600):
            abort(429)
        bad = (None if not name else "conc_err_email" if not _guest_email()
               else "conc_err_consent" if not request.form.get("consent") else None)
        lines, gone = _basket_lines(db, reg, ids)
        if bad and _basket_fine(lines, gone):
            flash(_t(bad, lang), "err")
            return _basket_order_render(reg, lines, 400)
    lines = gone = ()
    made, ordered, group, token = [], [], None, ob_security.new_token()
    try:
        with ob_db.write_txn(db):
            was = _sent_before(db, form_key)
            if was:   # the same form sent twice
                raise _Abort(_basket_done(was))
            reg = _basket_registry(db, slug)  # read again inside the transaction: it may have closed
            lines, gone = _basket_lines(db, reg, ids)
            if reg["closed_at"] or not _basket_fine(lines, gone) or not name:
                raise _Abort()
            orders = [ln for ln in lines if ln["give"] == "order"]
            rest = [ln for ln in lines if ln["give"] != "order"]
            group_id = None
            if len(rest) > 1:
                group_id = db.execute(
                    "INSERT INTO claim_groups (registry_id, token_hash, form_key, lang) VALUES (?,?,?,?)",
                    (reg["id"], ob_security.hash_token(token), form_key or None, lang)).lastrowid
            for n, ln in enumerate(rest):
                price_minor = int(ln["item"]["price_nis"] or 0) * 100
                cash = ln["give"] == "cash"
                made.append(_insert_claim(
                    db, reg["id"], ln["item"]["id"], name, _guest_email(), message if n == 0 else "", ln["qty"],
                    "cash" if cash else "item", (price_minor * ln["qty"] or None) if cash else None, "ILS" if cash else None,
                    price_minor, form_key if group_id is None else None, lang, group_id=group_id))
            if group_id:
                group = db.execute("SELECT * FROM claim_groups WHERE id=?", (group_id,)).fetchone()
            ordered = _basket_order_rows(db, reg, orders, name, message, form_key, lang)
            for i in [m[0] for m in made] + [c for _r, c in ordered] if made and ordered else []:
                db.execute("UPDATE claims SET given_with=? WHERE id=?", (made[0][0], i))
    except _Abort as ab:
        if ab.response:
            return ab.response
        if reg["closed_at"]:
            flash(_t("reg_closed_flash", lang), "err")
            return redirect(url_for("registry", slug=slug))
        return _basket_render(reg, lines, gone, sent=True, no_name=not name)

    if ordered:
        return _basket_ordered(db, reg, rest, made, group, token, ordered, name, message, lang)
    if group is None:   # a basket of one is an ordinary gift, with the ordinary page and emails
        ln = lines[0]
        _claim_made(db, reg, ln["item"], made[0][0], made[0][1], ln["qty"], ln["give"] == "cash", None, form_key, lang)
        return _basket_done(made[0][1])
    _remember_claim_token(form_key, "b:" + token)
    rows = _group_rows(db, group["id"])
    notify_owner(db, reg, "mail_reserved_many", lang, to_helpers=True, items=lambda lg: _basket_list(rows, lg),
                 n=len(rows), name=name, guest_message=message)
    if _guest_email():
        send_basket_link(db, group, token, _guest_email(), lang)
    elif (request.form.get("guest_email") or "").strip():
        flash(_t("guest_email_unusable", lang), "err")
    for _ in rows:
        track("reservation", owner_uid=reg["user_id"])
    track("basket", owner_uid=reg["user_id"])
    return _basket_done("b:" + token)


def _basket_message():
    """The guest's message: "message" in the basket, "note" on the order's page (the order form's own field)."""
    return (request.form.get("message") or request.form.get("note") or "").strip()[:1000]


def _basket_fine(lines, gone):
    """Can everything in the basket still be given the way they picked?"""
    return bool(lines) and not gone and not any(ln["asked"] > ln["left"] or ln["no_order"] for ln in lines)


def _basket_order_render(reg, lines, status=200):
    """The step before sending when the basket has gifts for us to order: their full price, and what the order needs."""
    lang = current_lang()
    orders = [ln for ln in lines if ln["give"] == "order"]
    form = {k: (request.form.get(k) or "").strip()[:200] for k in ("guest_name", "guest_email", "guest_phone", "guest_country")}
    track("view:basket_order")
    resp = app.make_response(render_template(
        "basket_order.html", reg=reg, lines=lines, **_concierge_sum_page(orders, reg=reg),
        rest_names=[pick(ln["item"], "name", lang) + (" ×%d" % ln["qty"] if ln["qty"] > 1 else "")
                    for ln in lines if ln["give"] != "order"],
        form=form, note0=_basket_message(),
        consent=bool(request.form.get("consent")), noindex=True))
    resp.status_code = status
    return resp


def _concierge_sum_page(orders, one_fee=False, reg=None):
    """The template values of an order's page: its gifts with their price, the sum, and the guest's currency. `orders` are
    dicts with `order` (what we'd order) and `qty`; `one_fee` as in _concierge_figures."""
    lang, currencies = current_lang(), _concierge_currencies()
    money = _concierge_figures([(ln["order"], ln["qty"]) for ln in orders], one_fee)
    price, deliv, fee = sum(m[0] for m in money), sum(m[1] for m in money), sum(m[3] for m in money)
    return dict(orders=[dict(ln, price=m[0]) for ln, m in zip(orders, money)], price=price, deliv=deliv, fee=fee,
                deliv_exact=all(m[2] for m in money), total=price + deliv + fee, currencies=currencies,
                pay_now=_pay_now_ok([ln["order"] for ln in orders], all(m[2] for m in money), price + deliv + fee, reg),
                foreign=any(ob_delivery.is_foreign(ln["order"]["store"]) for ln in orders), cur0=_concierge_currency(),
                ests={c: _concierge_estimate(price + deliv + fee, c, lang) for c in currencies})


def _concierge_currency():
    """The currency picked on an order's page, or the one the visitor reads prices in."""
    cur = (request.form.get("currency") or "").upper()
    return cur if cur in _concierge_currencies() else _concierge_default_currency()


def _basket_order_rows(db, reg, orders, name, message, form_key, lang):
    """Reserve and request the gifts we order from one basket, inside its transaction. Returns [(request id, claim id)].
    They stay out of the basket's own private page: that one tells the guest to buy and pay for things themselves."""
    out = []
    form = dict(guest_name=name, guest_email=_guest_email(), guest_phone=(request.form.get("guest_phone") or "").strip()[:40],
                guest_country=(request.form.get("guest_country") or "").strip()[:80], currency=_concierge_currency())
    for ln, figures in zip(orders, _concierge_figures([(ln["order"], ln["qty"]) for ln in orders])):
        claim_id, _tok = _insert_claim(db, reg["id"], ln["item"]["id"], name, _guest_email(), "", ln["qty"], "item", None, None,
                                       int(ln["item"]["price_nis"] or 0) * 100, "", lang, days=CONCIERGE_HOLD_DAYS)
        req_id = _concierge_insert(db, ln["order"], figures, ln["qty"], dict(form, note="" if out else message), lang, reg=reg,
                                   claim_id=claim_id, together=out[0][0] if out else 0, form_key=form_key)
        out.append((req_id, claim_id))
    if len(out) > 1:
        db.execute("UPDATE concierge_requests SET together=? WHERE id=?", (out[0][0], out[0][0]))
    return out


def _basket_ordered(db, reg, rest, made, group, token, ordered, name, message, lang):
    """A basket with gifts for us to order was sent: one email to the couple about all of it, the guest's link for what
    they give themselves, and the order's own emails. Then the "request received" page."""
    first = ordered[0][0]
    ids = [m[0] for m in made] + [c for _r, c in ordered]
    rows = [dict(claim=c, item=db.execute("SELECT * FROM registry_items WHERE id=?", (c["item_id"],)).fetchone())
            for c in (db.execute("SELECT * FROM claims WHERE id=?", (i,)).fetchone() for i in ids)]
    msg = message if rest else ""   # with an order alone, the message comes with "it's on its way", as for one gift
    if len(rows) == 1:
        _mail_order_reserved(db, reg, rows[0]["item"], name, lang, rows[0]["claim"]["qty"] or 1)
    else:
        notify_owner(db, reg, "mail_reserved_many", lang, to_helpers=True, items=lambda lg: _basket_list(rows, lg),
                     n=len(rows), name=name, guest_message=msg, note=_ask_address(reg))
    session.pop("conc_rest", None)
    if group is not None:
        send_basket_link(db, group, token, _guest_email(), lang)
        session["conc_rest"] = dict(id=first, url=url_for("guest_basket", token=token))
    elif made:
        token = made[0][1]
        send_guest_link(db, made[0][0], token, _guest_email(), lang)
        session["conc_rest"] = dict(id=first, url=url_for("guest_manage", token=token))
    if len(ordered) > 1:
        _concierge_mails_many(db, first, reg)
    else:
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (first,)).fetchone()
        _concierge_mails(db, first, _concierge_item_row(db, row), reg)
    for _ in made:
        track("reservation", owner_uid=reg["user_id"])
    for _ in ordered:
        track("concierge_request")
    track("basket", owner_uid=reg["user_id"])
    return _basket_done("o:%d" % first)


def _basket_done(remembered, done=1):
    """To the private page behind a remembered token ("b:" marks a basket's, "o:" an order sent to us). `done` tells the
    page's script to empty the basket in this browser (None when it wasn't sent from there); the link the guest keeps doesn't carry it."""
    if remembered.startswith("o:"):
        return _order_sent(int(remembered[2:]), done=done)
    if remembered.startswith("b:"):
        return redirect(url_for("guest_basket", token=remembered[2:], done=done))
    return redirect(url_for("guest_manage", token=remembered, done=done))


@app.route("/sent/<key>")
def sent_or_not(key):
    """app.js asks this on a registry when a gift was sent from this tab and no page came back: the address of the gift's page, if it
    was written down. `key` is the hidden form_key of the page it was sent from, which nobody else has seen."""
    if len(key) < 16 or rate_limited("sent", limit=30, per=600):
        abort(404)
    db, was = get_db(), ""
    for table, col in (("concierge_requests", "form_key"), ("claim_groups", "form_key"), ("claims", "idempotency_key")):
        row = db.execute("SELECT %s FROM %s WHERE %s > ? AND %s < ? ORDER BY id DESC" % (col, table, col, col),
                         (key + ".", key + "/")).fetchone()   # sent_key: the page's key, a dot and what was asked for ("/" comes after ".")
        was = was or row and _sent_before(db, row[0])
    resp = jsonify(url=_basket_done(was, done=request.args.get("done") and 1).location if was else "")
    resp.headers["Cache-Control"] = "no-store"
    return resp


def _basket_render(reg, lines, gone, sent=False, no_name=False, did=None, out=False):
    short = [ln for ln in lines if ln["asked"] > ln["left"]]
    if reg["display_currency"] in ob_money.CURRENCIES and reg["display_currency"] != "ILS":
        g.display_currency = reg["display_currency"]  # same estimates as on the registry
    resp = app.make_response(render_template(
        "basket.html", reg=reg, lines=lines, for_all=_basket_all(lines), delivery=_basket_delivery(lines),
        same=_basket_same(get_db(), reg, lines), gone=gone, gone_names=[pick(i, "name", current_lang()) for i in gone], short=short, sent=sent, no_name=no_name and bool(lines),
        no_order=[pick(ln["item"], "name", current_lang()) for ln in lines if ln["no_order"]], did=did, out=out,
        typed=dict(guest_name=request.form.get("guest_name", ""), guest_email=request.form.get("guest_email", ""),
                   message=_basket_message()),
        total=sum((ln["item"]["price_nis"] or 0) * ln["qty"] for ln in lines),
        no_price=any(not ln["item"]["price_nis"] for ln in lines), noindex=True))
    resp.status_code = 409 if sent and (gone or short or any(ln["no_order"] for ln in lines)) else 400 if sent else 200
    return resp


@app.route("/b/<token>")
def guest_basket(token):
    """The private page for gifts given together: grouped by store, money in one place, one "I've sent these"."""
    db = get_db()
    group = _group_by_token(db, token)
    reg = db.execute("SELECT * FROM registries WHERE id=?", (group["registry_id"],)).fetchone()
    everything = _group_rows(db, group["id"])
    ordered = [dict(r, ours=line) for r, line in ((r, _order_line(db, r["claim"], r["item"])) for r in everything) if line]
    taken = {r["claim"]["id"] for r in ordered}   # ours to order now: nothing for the guest to buy, report or cancel here
    rows = [r for r in everything if r["claim"]["id"] not in taken]
    # a hold that ran out is no longer something to order or pay for: those are listed apart
    lapsed = [dict(r, free=can_reserve_again(db, reg, r["claim"], r["item"])) for r in rows if hold_over(r["claim"])]
    todo = [r for r in rows if r["claim"]["status"] == "reserved" and not hold_over(r["claim"])]
    stores = {}
    for r in todo:
        if r["claim"]["kind"] == "item":
            stores.setdefault((r["item"]["store"] or "").strip(), []).append(r)
    money = [r for r in todo if r["claim"]["kind"] == "cash"]
    held = [r["claim"]["expires_at"] for r in todo if r["claim"]["expires_at"]]
    message = next((r["claim"]["message"] for r in everything if r["claim"]["message"]), "")
    email = next((r["claim"]["guest_email"] for r in everything if r["claim"]["guest_email"]), "")
    live = [r["claim"] for r in everything if r["claim"]["status"] != "cancelled"]
    can_order = {r["claim"]["id"] for r in rows if can_order_instead(db, reg, r["claim"], r["item"]) is not None}
    return render_template(
        "guest_basket.html", reg=reg, token=token, group_id=group["id"], rows=everything, ordered=ordered, can_order=can_order,
        todo=todo, lapsed=lapsed, stores=stores, money=money,
        money_minor=sum(r["claim"]["amount_minor"] or 0 for r in money), held=min(held) if held else None,
        can_longer=any(can_hold_longer(db, reg, r["claim"], r["item"]) for r in todo),
        settled=[dict(r, can_undo=can_take_back(db, r["claim"])) for r in rows
                 if r["claim"]["status"] not in ("reserved", "expired")],
        message=message, email=email, names=live[0]["guest_name"] if live else "",
        can_sign=bool(live) and all(can_sign(c) for c in live),
        days_to_simcha=days_until(reg["event_date"]), pay_links=reg_pay_links(reg), bank=reg_bank(reg), us=reg_us(reg),
        can_email=ob_mail.configured(), just_done=request.args.get("done") == "1")


@app.route("/b/<token>/names", methods=["POST"])
def basket_names(token):
    """The names and the message of gifts given together, changed on all of them at once."""
    if rate_limited("guest_names", limit=30, per=3600):
        abort(429)
    db = get_db()
    with ob_db.write_txn(db):
        group = _group_by_token(db, token)
        _save_names(db, [r["claim"] for r in _group_rows(db, group["id"]) if r["claim"]["status"] != "cancelled"])
    return redirect(url_for("guest_basket", token=token))


@app.route("/b/<token>/email", methods=["POST"])
def basket_email_link(token):
    db = get_db()
    lang = current_lang()
    group = _group_by_token(db, token)
    email = (request.form.get("email") or "").strip()[:200]
    if not ob_security.valid_email(email):
        flash(_t("guest_email_link_bad", lang), "err")
        return redirect(url_for("guest_basket", token=token))
    if rate_limited("guest_link_mail", limit=5, per=3600) or _mailed_enough(email):
        abort(429)
    with ob_db.write_txn(db):   # kept only if none was given, so the reminder reaches them too
        db.execute("UPDATE claims SET guest_email=? WHERE group_id=? AND COALESCE(guest_email, '')=''",
                   (email, group["id"]))
    send_basket_link(db, group, token, email, lang)
    flash(_t("guest_email_link_sent", lang), "ok")
    return redirect(url_for("guest_basket", token=token))


@app.route("/b/<token>/report", methods=["POST"])
def basket_report(token):
    """"I've bought / sent these" for the ticked gifts: one note, one email to the couple."""
    db = get_db()
    lang = current_lang()
    group = _group_by_token(db, token)
    ids = _basket_ids(request.form.getlist("claim"))
    note = " ".join((request.form.get("report_note") or "").split())[:500]
    now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    with ob_db.write_txn(db):
        rows = [r for r in _group_rows(db, group["id"], ids)
                if r["claim"]["status"] in ("reserved", "expired") and not claim_order(db, r["claim"]["id"])]
        for r in rows:
            c = r["claim"]
            late = 1 if hold_over(c) else 0
            db.execute("UPDATE claims SET status='reported', reported_at=?, late=?, report_note=? WHERE id=?",
                       (now, late, note, c["id"]))
            _log_claim_event(db, c["id"], "reported", "guest", "late" if late else "")
        if rows:
            _keep_group_message(db, rows[0]["claim"]["id"])
    if not rows:
        flash(_t("basket_report_none", lang), "err")
        return redirect(url_for("guest_basket", token=token))
    reg = db.execute("SELECT * FROM registries WHERE id=?", (group["registry_id"],)).fetchone()
    twice = _may_come_twice(db, [r for r in rows if hold_over(r["claim"])])
    notify_owner(db, reg, "mail_reported_many", lang, to_helpers=True, items=lambda lg: _basket_list(rows, lg),
                 n=len(rows), name=rows[0]["claim"]["guest_name"], note_raw=note,
                 note={lg: (_t("mail_reported_note", lg).format(note=note) if note else "") + twice[lg]
                       for lg in ("en", "he")})
    for _ in rows:
        track("guest_report", owner_uid=reg["user_id"])
    flash(_t("guest_report_done", lang), "ok")
    return redirect(url_for("guest_basket", token=token))


@app.route("/b/<token>/again", methods=["POST"])
def basket_again(token):
    """On the several-gifts page: "Reserve again" (`do=again`) for every gift whose hold ran out and that is still
    free, or "Hold them for 14 days from today" (`do=longer`) for the ones whose hold ends soon."""
    if rate_limited("claim", limit=15, per=600):
        abort(429)
    db = get_db()
    lang = current_lang()
    group = _group_by_token(db, token)
    longer = request.form.get("do") == "longer"
    until = None
    with ob_db.write_txn(db):
        reg = db.execute("SELECT * FROM registries WHERE id=?", (group["registry_id"],)).fetchone()
        for r in _group_rows(db, group["id"]):
            if longer:
                if can_hold_longer(db, reg, r["claim"], r["item"]):
                    until = _hold_longer(db, r["claim"])
            elif hold_over(r["claim"]) and can_reserve_again(db, reg, r["claim"], r["item"]):
                until = _reserve_again(db, r["claim"], r["item"])
    if until:
        flash(tf("guest_again_done", lang, date=format_date(until[:10], lang)), "ok")
    elif longer:   # a second press, or an old tab
        flash(_t("guest_action_invalid", lang), "err")
    return redirect(url_for("guest_basket", token=token))


@app.route("/b/<token>/not-yet", methods=["POST"])
def basket_not_yet(token):
    if rate_limited("guest_not_yet", limit=10, per=3600):
        abort(429)
    db = get_db()
    lang = current_lang()
    group = _group_by_token(db, token)
    ids = _basket_ids(request.form.getlist("claim")[:1])
    with ob_db.write_txn(db):
        row = next((r for r in _group_rows(db, group["id"], ids) if can_take_back(db, r["claim"])), None)
        status, until = _take_back(db, row["claim"]) if row else (None, None)
    if row:
        _tell_taken_back(db, row["claim"], row["item"], status, until, lang)
    flash(_t(_TAKEN_BACK[status] if row else "guest_action_invalid", lang), "ok" if row else "err")
    return redirect(url_for("guest_basket", token=token))


@app.route("/b/<token>/cancel", methods=["POST"])
def basket_cancel(token):
    db = get_db()
    lang = current_lang()
    group = _group_by_token(db, token)
    ids = _basket_ids(request.form.getlist("claim")[:1])
    with ob_db.write_txn(db):
        rows = [r for r in _group_rows(db, group["id"], ids)
                if r["claim"]["status"] in ("reserved", "expired") and not claim_order(db, r["claim"]["id"])]
        for r in rows:
            _cancel_claim_row(db, r["claim"]["id"], "guest")
    flash(_t("guest_cancel_done" if rows else "guest_action_invalid", lang), "ok" if rows else "err")
    return redirect(url_for("guest_basket", token=token))


# ---------------------------------------------------------------- auth
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        if rate_limited("signup", limit=8, per=3600):
            abort(429)
        if is_spam():
            return redirect(url_for("signup"))
        lang = current_lang()
        name = (request.form.get("name") or "").strip()[:120]
        email = (request.form.get("email") or "").strip().lower()[:200]
        pw = request.form.get("password") or ""
        pw2 = request.form.get("password2", pw)  # the form has one field + "show password"; older forms sent two
        if not name or not ob_security.valid_email(email):
            flash(_t("form_error", lang), "err")
        elif len(pw) < 8:
            flash(_t("pw_short", lang), "err")
        elif pw != pw2:
            flash(_t("pw_mismatch", lang), "err")
        else:
            db = get_db()
            try:
                cur = db.execute(
                    "INSERT INTO users (email, pw_hash, name, src) VALUES (?,?,?,?)",
                    (email, generate_password_hash(pw), name, session.get("src") or 0))
                _fresh_session("pending_add", "pending_qty", "pending_join", "pending_link")
                session["uid"] = cur.lastrowid
                session["sv"] = 1
                _stay_if_asked()
                db.execute("UPDATE users SET lang=? WHERE id=?", (current_lang(), cur.lastrowid))
                track("signup")
                if session.get("pending_join"):  # came from an invite: back to it, not a registry of their own
                    return redirect(url_for("join_registry", token=session["pending_join"]))
                return redirect(url_for("registry_new"))
            except sqlite3.IntegrityError:
                flash(_t("email_taken", lang), "err")
    picked, picked_n = picked_rows()
    return render_template("signup.html", picked=picked, picked_n=picked_n)


def _save_picks(db):
    """Gifts picked before logging in go onto the registry; with no registry yet they wait for registry_new."""
    reg = user_registry()
    if not reg or not session.get("pending_add"):
        return
    with ob_db.write_txn(db):
        added = _apply_pending_add(db, reg["id"], session["pending_add"])
        if added:
            _maybe_track_first_gifts(db, reg["id"], added)
    session.pop("pending_add", None)
    session.pop("pending_qty", None)
    if added:
        flash(tf("pick_saved", current_lang(), n=added), "ok")


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        if rate_limited("login", limit=10, per=600):
            abort(429)
        email = (request.form.get("email") or "").strip().lower()[:200]
        pw = request.form.get("password") or ""
        db = get_db()
        # per-account, whatever the IP: many addresses guessing one password still run out of tries
        acct_key = ob_security.hash_token(email)[:32]
        if ob_security.rate_count(db, "login_fail", acct_key, 900) >= 10:
            abort(429)
        row = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        # hash-check even for an unknown email so response time doesn't reveal which accounts exist
        pw_ok = check_password_hash(row["pw_hash"] if row else _DUMMY_PW_HASH, pw)
        if not (row and pw_ok):
            ob_security.rate_hit(db, "login_fail", acct_key)
        if row and pw_ok:
            nxt = ob_security.safe_next(request.form.get("next") or request.args.get("next", ""))
            _fresh_session("pending_join", "pending_link", "pending_add", "pending_qty")
            session["uid"] = row["id"]
            session["sv"] = row["session_ver"]
            _stay_if_asked()
            _save_picks(db)
            get_db().execute("UPDATE users SET lang=? WHERE id=?", (current_lang(), row["id"]))
            if not nxt and session.get("pending_join"):
                nxt = url_for("join_registry", token=session["pending_join"])
            return redirect(nxt or url_for("dashboard"))
        flash(_t("login_error", current_lang()), "err")
    picked, picked_n = picked_rows()
    return render_template("login.html", next=request.args.get("next", ""), picked=picked, picked_n=picked_n)


@app.route("/logout", methods=["POST"])
def logout():
    _fresh_session()
    return redirect(url_for("index"))


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        if rate_limited("forgot", limit=5, per=3600):
            abort(429)
        lang = current_lang()
        email = (request.form.get("email") or "").strip().lower()[:200]
        if ob_security.rate_limited(get_db(), "forgot_to", ob_security.hash_token(email)[:32], 5, 3600):   # nobody's inbox gets filled
            abort(429)
        # host AND user AND password — a half-set ob.env sends nothing; and the link must come from
        # OB_BASE_URL (or a pinned host list), never from a request's own Host header
        if not ob_mail.configured() or not _mail_host_trusted():
            flash(_t("forgot_noemail", lang), "err")
            return redirect(url_for("contact"))
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user:
            token = ob_security.new_token()
            expires_at = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
            with ob_db.write_txn(db):
                db.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL",
                          (datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"), user["id"]))
                db.execute(
                    "INSERT INTO password_resets (user_id, token_hash, expires_at) VALUES (?,?,?)",
                    (user["id"], ob_security.hash_token(token), expires_at))
            reset_link = mail_url("reset_password", lang, token=token)
            reset_body = _t("mail_reset_body", lang).format(link=reset_link)
            send_mail(email, _t("mail_reset_subj", lang), reset_body,
                      html=mail_html(lang, reset_body, button=(_t("mail_btn_reset", lang), reset_link)))
        # same message either way, so the form can't be used to probe for accounts
        flash(_t("forgot_sent", lang), "ok")
        return redirect(url_for("login"))
    return render_template("forgot.html")


@app.route("/reset/<token>", methods=["GET", "POST"])
def reset_password(token):
    lang = current_lang()
    db = get_db()
    row = db.execute(
        "SELECT * FROM password_resets WHERE token_hash=? AND used_at IS NULL",
        (ob_security.hash_token(token),)).fetchone()
    now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    if not row or row["expires_at"] < now:
        flash(_t("reset_invalid", lang), "err")
        return redirect(url_for("forgot"))
    if request.method == "POST":
        pw = request.form.get("password") or ""
        pw2 = request.form.get("password2") or ""
        if len(pw) < 8:
            flash(_t("pw_short", lang), "err")
        elif pw != pw2:
            flash(_t("pw_mismatch", lang), "err")
        else:
            pw_hash = generate_password_hash(pw)
            with ob_db.write_txn(db):
                # spend this token first, under the lock: of two simultaneous submits only one
                # gets rowcount 1 — a reset link sets the password exactly once
                spent = db.execute(
                    "UPDATE password_resets SET used_at=? WHERE id=? AND used_at IS NULL AND expires_at>=?",
                    (now, row["id"], now)).rowcount
                if spent:
                    db.execute(
                        "UPDATE users SET pw_hash=?, session_ver=session_ver+1 WHERE id=?",
                        (pw_hash, row["user_id"]))
                    db.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL",
                              (now, row["user_id"]))
            if not spent:
                flash(_t("reset_invalid", lang), "err")
                return redirect(url_for("forgot"))
            flash(_t("reset_done", lang), "ok")
            return redirect(url_for("login"))
    return render_template("reset.html", token=token)


# ---------------------------------------------------------------- couple dashboard
def _dashboard_checklist(db, reg, n_items, n_usable, gifts):
    """Onboarding checklist items, each (key, done: bool). Disappears from the
    dashboard once every item is done (SPEC_V3 "Onboarding & dashboard")."""
    prefs = _prefs(reg)
    # a cash-only gift = a registry_items row with no store url at all
    n_cash_only = db.execute(
        "SELECT COUNT(*) FROM registry_items WHERE registry_id=? AND archived=0 AND url=''",
        (reg["id"],)).fetchone()[0]
    has_pay_link = reg_cash_ok(reg)
    return [
        ("details", bool(reg["title"] and reg["couple_names"])),
        ("gifts", n_usable >= 5),
        ("payment", has_pay_link or n_cash_only == 0),
        # guests who buy from a store are told to "have it delivered" — they need an address
        ("delivery", bool(reg["delivery_note"] or reg["delivery_note_he"])
                     or (n_items > 0 and n_items == n_cash_only)),
        ("visibility", bool(prefs.get("visibility_reviewed_at"))),
        ("previewed", bool(prefs.get("previewed_at"))),
        ("shared", (reg["views"] or 0) > 0 or bool(prefs.get("shared_at"))),
    ]


@app.route("/dashboard")
@login_required
def dashboard():
    reg = user_registry()
    gifts = stats = totals = checklist = queues = room_fills = None
    if reg:
        db = get_db()
        now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
        gifts = []
        breakdown = item_claim_breakdown(reg["id"])
        orders = {r["claim_id"]: r for r in db.execute(   # the gifts guests asked us to order
            "SELECT q.claim_id, q.status, q.paid_said, q.eta_date, q.guest_name, COALESCE(NULLIF(q.link_store, ''), k.store, '') AS store"
            " FROM concierge_requests q LEFT JOIN catalog_items k ON k.id=q.catalog_id"
            " WHERE q.claim_id IN (SELECT id FROM claims WHERE registry_id=?) ORDER BY q.id", (reg["id"],))}
        givers = registry_givers(db, reg["id"])
        for row in db.execute(
                "SELECT c.*, ri.name AS item_name, ri.name_he AS item_name_he,"
                " ri.url AS item_url, ri.store AS item_store, ri.availability AS item_availability, ri.qty_wanted,"
                " ri.archived AS item_archived"
                " FROM claims c"
                " LEFT JOIN registry_items ri ON ri.id = c.item_id"
                " WHERE c.registry_id=? ORDER BY c.created_at DESC", (reg["id"],)):
            gft = dict(row)
            if gft["kind"] == "chip":
                gft["chip_label"] = chip_label(gft["amount_minor"], gft["item_name"], gft["item_name_he"], current_lang())
                gft["chip_gift"] = _thank_item(gft, current_lang())
            # a reservation past its hold is already free on the public page; show it the
            # same way here even before `manage.py expire-claims` flips the stored status
            if gft["status"] == "reserved" and gft["expires_at"] and gft["expires_at"] <= now:
                gft["status"] = "expired"
            gft["over"] = bool(gft["qty_wanted"] and gft["kind"] != "chip" and gft["status"] in ("reserved", "reported")
                               and gift_over(gft, breakdown.get(gft["item_id"]) or _blank_breakdown()))
            gft["from"] = _givers_text(givers[gft["id"]], current_lang()) if givers.get(gft["id"]) else gft["guest_name"]
            order = orders.get(gft["id"])
            gft["order"] = order["status"] if order is not None else ""
            gft["order_paid"] = order is not None and paid_or_says(order)
            gft["order_line"] = order_line(order, gft["status"], current_lang())
            if gft["item_archived"] == 3 and gft["order_line"]:
                gft["order_line"] = _t("dash_other", current_lang()) + " " + gft["order_line"]
            gft["order_address"] = bool(gft["order_line"] and gft["order"] in ("new", "quoted", "paid")
                                        and not reg_address(reg, current_lang()))
            gft["can_unconfirm"] = can_unconfirm(gft, order)
            gifts.append(gft)
        _mark_came_with(db, reg, gifts)
        # open gifts first, cancelled/expired ones last (still newest-first within each group)
        gifts.sort(key=lambda gft: gft["status"] in ("cancelled", "expired"))
        n_items = db.execute("SELECT COUNT(*) FROM registry_items WHERE registry_id=? AND archived=0",
                             (reg["id"],)).fetchone()[0]
        n_usable = db.execute(
            "SELECT COUNT(*) FROM registry_items WHERE registry_id=? AND archived=0"
            " AND (url != '' OR ?)", (reg["id"], 1 if reg_cash_ok(reg) else 0)).fetchone()[0]
        live = [gft for gft in gifts if gft["status"] in ("reserved", "reported", "received")]
        committed = {k: v["committed"] for k, v in breakdown.items()}
        # an item chipped in on counts as reserved only once it is fully funded (committed counts it then)
        n_claimed = len({gft["item_id"] for gft in live if gft["item_id"] is not None
                         and (gft["kind"] != "chip" or committed.get(gft["item_id"], 0) > 0)})
        n_cash = sum(1 for gft in live if gft["kind"] in ("cash", "chip"))
        still = [r for r in db.execute("SELECT * FROM registry_items WHERE registry_id=? AND archived=0", (reg["id"],))
                 if committed.get(r["id"], 0) < r["qty_wanted"]]
        all_taken = n_items > 0 and not still
        stats = dict(items=n_items, claimed=n_claimed, cash=n_cash, all_taken=all_taken,
                     open=sum(1 for r in still if r["kind"] != "cash_need" and not is_fund(r)),
                     brachos=db.execute("SELECT COUNT(*) FROM brachos WHERE registry_id=?", (reg["id"],)).fetchone()[0],
                     given=any(gft["status"] in ("reported", "received") for gft in gifts),
                     views=reg["views"] if "views" in reg.keys() else 0)
        totals = {}
        for gft in gifts:
            if gft["amount_minor"] is not None and gft["status"] == "received":
                cur = gft["currency"] or "ILS"
                totals[cur] = totals.get(cur, 0) + gft["amount_minor"]
        checklist = _dashboard_checklist(db, reg, n_items, n_usable, gifts)
        room_fills = _room_fills(db, reg, committed)
        queues = dict(
            awaiting_confirm=[g for g in gifts if g["status"] == "reported"],
            waiting=[g for g in gifts if g["status"] == "reserved"],
            unthanked=[g for g in gifts if g["status"] == "received" and not g["thanked"]],
            done=[g for g in gifts if g["status"] == "received" and g["thanked"]],
            closed=[g for g in gifts if g["status"] in ("cancelled", "expired")],
        )
    after_days = to_thank = None
    if reg:
        try:
            after_days = (date.today() - date.fromisoformat(reg["event_date"])).days
        except (ValueError, TypeError):
            pass
        if not after_days or after_days < 1:
            after_days = None
        to_thank = notes_to_write(get_db(), reg["id"])
    remind_count = get_db().execute("SELECT COUNT(*) FROM guest_reminders WHERE registry_id=?",
                                    (reg["id"],)).fetchone()[0] if reg else 0
    return render_template("dashboard.html", reg=reg, gifts=gifts, stats=stats, totals=totals,
                           after_days=after_days, to_thank=to_thank, remind_count=remind_count,
                           warranties=warranties_ending(get_db(), reg, current_lang()) if reg else [],
                           asked=get_db().execute(
                               "SELECT * FROM questions WHERE registry_id=? AND answer='' ORDER BY id", (reg["id"],)).fetchall()
                           if reg else [],
                           looking=get_db().execute(
                               "SELECT * FROM link_asks WHERE registry_id=? AND created_at >= datetime('now', ?) ORDER BY id",
                               (reg["id"], "-%d days" % LOOKING_DAYS)).fetchall() if reg else [],
                           packs=ready_lists(get_db(), reg) if reg and not stats["items"] else [],
                           sold_out=sold_out_gifts(get_db(), reg) if reg and not reg["closed_at"] else [],
                           checklist=checklist, queues=queues, room_fills=room_fills, can_email=ob_mail.configured(),
                           old_address=[rows[-1] for rows in old_address_guests(get_db(), reg)] if reg else [],
                           changed=changed_gifts(get_db(), reg) if reg else [],
                           holds=holds_in_doubt(get_db(), reg) if reg else [], reg_open=bool(reg) and _reg_open(reg),
                           has_bank=bool(reg_bank(reg)) if reg else False, has_us=bool(reg_us(reg)) if reg else False,
                           helping_owner=(_people(reg)[0] if reg and not is_reg_owner(reg) else None))


# which room of the dashboard's floor plan each category's gifts live in
ROOM_FOR_CATEGORY = {"kitchen": "kitchen", "appliances": "kitchen", "dining": "salon", "judaica": "salon",
                     "bedding": "bedroom", "home": "entry", "baby": "bedroom"}


def room_of(category):
    """The room of the apartment drawing a gift of this category lives in."""
    return ROOM_FOR_CATEGORY.get(category, "entry")


def room_fills_for(items, committed):
    """{room: {done, total, pct}} in gift units (qty) over registry item rows: how much of each
    room's list is already spoken for (reserved, on the way or received). Shared by the couple's
    dashboard and the guests' view of the registry ("their home, filling up")."""
    fills = {room: {"done": 0, "total": 0, "pct": 0.0} for room in set(ROOM_FOR_CATEGORY.values())}
    for r in items:
        f = fills[room_of(r["category"])]
        f["total"] += r["qty_wanted"]
        f["done"] += min(committed.get(r["id"], 0), r["qty_wanted"])
    for f in fills.values():
        f["pct"] = round(f["done"] / f["total"], 3) if f["total"] else 0.0
    return fills


def _room_fills(db, reg, committed):
    return room_fills_for(db.execute(
        "SELECT id, category, qty_wanted FROM registry_items WHERE registry_id=? AND archived=0",
        (reg["id"],)).fetchall(), committed)


@app.route("/dashboard/shared", methods=["POST"])
@login_required
def dashboard_shared():
    """Beacon the design agent's app.js fires on a copy-link/WhatsApp-share
    click (data-share-beacon). Records the share so the dashboard checklist's
    "shared" step can complete even before a guest visits. No body needed."""
    reg = user_registry()
    if reg:
        db = get_db()
        prefs = _prefs(reg)
        if not prefs.get("shared_at"):
            prefs["shared_at"] = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
            with ob_db.write_txn(db):
                db.execute("UPDATE registries SET preferences_json=? WHERE id=?",
                          (json.dumps(prefs), reg["id"]))
        track("share_click")
    return ("", 204)


def old_address_guests(db, reg):
    """[[claim rows], ...], one list per guest, for guests who may still have the couple's old delivery address: they
    chose a gift to be delivered before the address changed, and it hasn't arrived. Gifts we order don't count."""
    changed = _prefs(reg).get("address_changed_at")
    if not changed or not reg_address(reg, "en"):
        return []
    guests = {}
    for c in db.execute(
            "SELECT c.*, ri.name AS item_name, ri.name_he AS item_name_he FROM claims c"
            " JOIN registry_items ri ON ri.id=c.item_id WHERE c.registry_id=? AND c.kind NOT IN ('cash', 'chip')"
            " AND c.status IN ('reserved', 'reported') AND c.created_at <= ?"
            " AND NOT EXISTS (SELECT 1 FROM concierge_requests q WHERE q.claim_id=c.id) ORDER BY c.id",
            (reg["id"], changed)):
        if not hold_over(c):
            guests.setdefault((c["guest_email"] or "").lower() or c["id"], []).append(c)
    return list(guests.values())


def _reg_open(reg):
    """Can guests open it and choose a gift?"""
    return not reg["closed_at"] and reg["visibility"] != "draft"


def holds_in_doubt(db, reg, gone=False):
    """Claims of guests who still mean to give a gift that the couple took off the registry since, or any gift once it's closed
    or hidden. Nobody told those guests, so the couple says which they still want (dashboard_holds). Not a gift that's on its way
    or that we've been paid for, nor one the couple wrote down themselves (gift_told: it has no end). `gone`: every
    such claim, for a registry that's about to be deleted."""
    rows = db.execute(
        "SELECT c.*, ri.name AS item_name, ri.name_he AS item_name_he FROM claims c JOIN registry_items ri ON ri.id=c.item_id"
        " WHERE c.registry_id=? AND c.status='reserved' AND c.expires_at > ?"
        + ("" if gone else " AND c.still_wanted=0") + ("" if gone or not _reg_open(reg) else " AND ri.archived=1")
        + " ORDER BY c.id", (reg["id"], _utc_stamp())).fetchall()
    orders = [claim_order(db, c["id"]) for c in rows]
    return [c for c, order in zip(rows, orders) if order is None or not paid_or_says(order)]


WHAT_TO_BUY = ("name", "brand", "store", "url", "variant")   # a guest who reserved the gift goes by these


def _note_change(db, reg, item, new):
    """The couple saved `new` over `item`. Whoever has it reserved and hasn't bought it may go by the old details: those claims are
    marked, and the overview offers to tell the guests (changed_gifts). When we're the ones to order it, we hear about it now.
    Inside the caller's write transaction. Returns the guests' names."""
    was = {k: (item[k] or "").strip() for k in WHAT_TO_BUY}
    if all(was[k] == new[k] for k in WHAT_TO_BUY):
        return []
    names = []
    for c in db.execute("SELECT * FROM claims WHERE item_id=? AND status='reserved' ORDER BY id", (item["id"],)).fetchall():
        order = claim_order(db, c["id"])
        if order is not None:
            if order["status"] in ("new", "quoted", "paid"):
                said = "; ".join("%s: %s (was: %s)" % (k, new[k] or "-", was[k] or "-") for k in WHAT_TO_BUY if was[k] != new[k])
                _concierge_log(db, order["id"], "gift", ("The couple changed the gift after this was asked for. " + said)[:1000])
                _tell_operator("Concierge #%d: the couple changed the gift" % order["id"],
                               "It isn't ordered yet. See if this order is still for the right thing, and at the same price.\n\n%s\n\n%s" % (
                                   said.replace("; ", "\n"), ext_url("admin_concierge_detail", req_id=order["id"])))
        elif c["kind"] not in ("cash", "chip") and c["expires_at"] and not hold_over(c):
            db.execute("UPDATE claims SET changed_at=?, change_told=0 WHERE id=?", (_utc_stamp(), c["id"]))
            names.append(c["guest_name"])
    return list(dict.fromkeys(names))


def _removed_but_paid(db, item_id):
    """The couple removed a gift that a guest paid us for and that isn't ordered yet. They're not asked about it (there's money to
    give back), so we are the ones to know. Inside the caller's write transaction."""
    for order in db.execute("SELECT q.* FROM concierge_requests q JOIN claims c ON c.id=q.claim_id WHERE c.item_id=? AND c.status='reserved'"
                            " AND q.status IN ('new', 'quoted', 'paid')", (item_id,)).fetchall():
        if paid_or_says(order):
            _concierge_log(db, order["id"], "gift", "The couple removed the gift from their registry after this was asked for")
            _tell_operator("Concierge #%d: the couple removed the gift" % order["id"],
                           "They took it off their registry, and it isn't ordered yet. %s paid for it, or says so. Ask the couple before you"
                           " order it.\n\n%s" % (order["guest_name"], ext_url("admin_concierge_detail", req_id=order["id"])))


def changed_gifts(db, reg):
    """Claims of guests who still have to buy a gift that the couple changed after they reserved it, until the couple says whether
    to tell them (dashboard_changed). Not what is off the registry: there the question is another one."""
    return db.execute(
        "SELECT c.*, ri.name AS item_name, ri.name_he AS item_name_he FROM claims c JOIN registry_items ri ON ri.id=c.item_id"
        " WHERE c.registry_id=? AND c.status='reserved' AND c.expires_at > ? AND c.changed_at != '' AND c.change_told=0"
        " AND ri.archived=0 AND NOT EXISTS (SELECT 1 FROM concierge_requests q WHERE q.claim_id=c.id AND q.status != 'cancelled')"
        " ORDER BY c.id", (reg["id"], _utc_stamp())).fetchall() if _reg_open(reg) else []


@app.route("/dashboard/changed", methods=["POST"])
@login_required
def dashboard_changed():
    """The overview's note about changed gifts: ask the guests by email to look again (`do=mail`, one email for each private page of
    theirs), or it was nothing they need to know, and their page doesn't say so either."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db, lang = get_db(), current_lang()
    with ob_db.write_txn(db):
        rows = changed_gifts(db, reg)
        mail = request.form.get("do") == "mail"
        db.executemany("UPDATE claims SET change_told=1%s WHERE id=?" % ("" if mail else ", changed_at=''"), [(c["id"],) for c in rows])
        pages, told = {}, []
        for c in rows if mail else []:
            pages.setdefault(c["group_id"] or -c["id"], []).append(c)
        for first, *rest in pages.values():
            if notify_guest(db, first, "mail_gift_changed", more=len(rest), note=lambda lang, page: "\n\n" + page):
                told.append(first["guest_name"])
    if told:
        flash(tf("changed_told", lang, names=", ".join(dict.fromkeys(told))), "ok")
    elif rows:
        flash(_t("changed_known", lang), "ok")
    return redirect(url_for("dashboard"))


def _tell_released(db, claims, gone=False):
    """One email to a guest whose reservations the couple took back: without it they'd still buy the gifts, and the couple gets
    them after all. False when they left no address."""
    reg = db.execute("SELECT * FROM registries WHERE id=?", (claims[0]["registry_id"],)).fetchone()
    return notify_guest(db, claims[0], "mail_guest_released_many" if len(claims) > 1 else "mail_guest_released", more=len(claims) - 1,
                        note=lambda lang, page: "" if gone or not _reg_open(reg) else tf(
                            "mail_released_else", lang, link=mail_url("registry", lang, slug=reg["slug"])))


def _by_guest(claims):
    """[[claims of one guest], ...]: the same email address, or each by itself without one."""
    guests = {}
    for c in claims:
        guests.setdefault((c["guest_email"] or "").lower() or c["id"], []).append(c)
    return list(guests.values())


def _holds_off(db, claims):
    """Cancel these reservations of `holds_in_doubt` and tell the guests. Returns the names of those we emailed, and of those the
    couple has to tell themselves. Inside the caller's write transaction."""
    told, tell, orders = [], [], {}
    for c in claims:
        order = claim_order(db, c["id"])
        if order is not None:
            orders.setdefault(order["together"] or -order["id"], []).append((c, order))
    ours = {c["id"] for rows in orders.values() for c, _order in rows}
    for (claim, first), *rest in orders.values():
        _concierge_couple_off(db, claim, first, [order for _c, order in rest])
        told.append(claim["guest_name"])
    for rows in _by_guest(c for c in claims if c["id"] not in ours):
        for c in rows:
            _cancel_claim_row(db, c["id"], "owner")
        (told if _tell_released(db, rows) else tell).append(rows[0]["guest_name"])
    return list(dict.fromkeys(told)), list(dict.fromkeys(tell))


@app.route("/dashboard/holds", methods=["POST"])
@login_required
def dashboard_holds():
    """The couple's answer about gifts that are off the registry and that guests still have reserved (`id`): `do=off`, they
    don't want them, or else they do and nothing changes."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db, lang = get_db(), current_lang()
    ids = {_row_id(x) for x in request.form.getlist("id")}
    told = tell = ()
    with ob_db.write_txn(db):   # read again under the lock: the guest may have just bought it
        reg = db.execute("SELECT * FROM registries WHERE id=?", (reg["id"],)).fetchone()
        rows = [c for c in holds_in_doubt(db, reg) if c["id"] in ids]
        if request.form.get("do") == "off":
            told, tell = _holds_off(db, rows)
        else:
            for c in rows:
                db.execute("UPDATE claims SET still_wanted=1 WHERE id=?", (c["id"],))
    if not rows:   # answered on the other one's phone, or the guest was quicker
        flash(_t("holds_moved", lang), "ok")
    elif request.form.get("do") != "off":
        flash(tf("holds_kept", lang, names=", ".join(dict.fromkeys(c["guest_name"] for c in rows))), "ok")
    if told:
        flash(tf("holds_told", lang, names=", ".join(told)), "ok")
    if tell:
        flash(_t("claim_released_off", lang) + " " + tf("address_changed_noemail", lang, names=", ".join(tell)), "ok")
    return redirect(url_for("dashboard", _anchor="holds" if holds_in_doubt(db, reg) else None))


def _send_new_address(reg, rows, fallback_lang):
    """One guest's email about the new address, with a link to each of their gifts (one for gifts given together)."""
    lang = rows[-1]["lang"] if rows[-1]["lang"] in ("en", "he") else fallback_lang
    couple = pick(reg, "couple_names", lang) or _t("the_couple", lang)
    names = {}   # private page -> the gifts on it
    for c in rows:
        names.setdefault(gift_page_url(c["id"], c["group_id"], lang), []).append(pick(c, "item_name", lang))
    address = reg_address(reg, lang)
    body = _t("mail_address_body", lang).format(
        couple=couple, address=address, list="\n\n".join(", ".join(n) + "\n" + page for page, n in names.items()))
    send_mail(rows[-1]["guest_email"], _t("mail_address_subj", lang).format(couple=couple), body,
              html=mail_html(lang, body, typed=[couple, address] + [n for ns in names.values() for n in ns]))


@app.route("/dashboard/new-address", methods=["POST"])
@login_required
def dashboard_new_address():
    """The dashboard's note after the delivery address changed: email the new one to guests who may have the old one, or
    just take the note away."""
    if rate_limited("new_address", limit=5, per=3600):
        abort(429)
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    lang = current_lang()
    db = get_db()
    with ob_db.write_txn(db):   # the note goes first, so a second press finds nobody to write to
        reg = db.execute("SELECT * FROM registries WHERE id=?", (reg["id"],)).fetchone()
        guests = old_address_guests(db, reg)
        prefs = _prefs(reg)
        prefs.pop("address_changed_at", None)
        db.execute("UPDATE registries SET preferences_json=? WHERE id=?", (json.dumps(prefs), reg["id"]))
    if request.form.get("do") == "mail" and guests:
        told = [rows for rows in guests if rows[-1]["guest_email"]]
        for rows in told:
            _send_new_address(reg, rows, lang)
        if told:
            flash(tf("address_told", lang, n=len(told)), "ok")
    elif guests:
        flash(_t("address_known", lang), "ok")
    return redirect(url_for("dashboard"))


@app.route("/registry/close", methods=["POST"])
@login_required
def registry_close():
    """Close the gift list (owner or helper): guests see a thank-you instead of the gifts and can
    still leave a bracha; reservations already made stay as they are. `/registry/reopen` undoes it."""
    return _set_closed(True)


@app.route("/registry/reopen", methods=["POST"])
@login_required
def registry_reopen():
    return _set_closed(False)


def _set_closed(closed):
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    with ob_db.write_txn(db):
        db.execute("UPDATE registries SET closed_at=? WHERE id=?",
                   (datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
                    if closed else None, reg["id"]))
    track("registry_closed" if closed else "registry_reopened")
    flash(_t("list_closed_flash" if closed else "list_reopened_flash", current_lang()), "ok")
    asks = closed and holds_in_doubt(db, dict(reg, closed_at=_utc_stamp()))   # the overview asks what to do about these
    return redirect(url_for("registry_edit", _anchor="rf-close") if request.form.get("back") == "edit" and not asks
                    else url_for("dashboard", _anchor="holds" if asks else None))


@app.route("/dashboard/print")
@login_required
def dashboard_print():
    reg = user_registry()
    if not reg:
        abort(404)
    return render_template("dashboard_print.html", reg=reg)


@app.route("/registry/told", methods=["GET", "POST"])
@login_required
def gift_told():
    """"Someone told us they're giving this": a gift promised by phone or in person, written down by the couple, so no
    other guest gives it too. It is an ordinary reservation without an end, and never an email."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db, lang = get_db(), current_lang()

    def open_gifts():
        breakdown = item_claim_breakdown(reg["id"])
        return [dict(item=m, st=st) for m, st in ((m, gift_status(m, breakdown)) for m in db.execute(
            "SELECT * FROM registry_items WHERE registry_id=? AND archived=0" + item_order(reg), (reg["id"],))) if st["left"] > 0]

    def page(status=200):
        picked = _row_id(request.values.get("gift"))
        return render_template("told.html", reg=reg, gifts=open_gifts(), picked=picked), status

    if request.method == "GET":
        return page()
    if rate_limited("gift_told", limit=60, per=600):
        abort(429)
    name = " ".join((request.form.get("name") or "").split())[:NAMES_MAX]
    gift = _row_id(request.form.get("gift"))
    here = request.form.get("where") == "here"
    if not name or not gift:
        flash(_t("form_error", lang), "err")
        return page(400)
    digits = lambda key: int(request.form.get(key)) if re.fullmatch(r"[0-9]{1,6}", request.form.get(key) or "") else 0  # noqa: E731
    try:
        with ob_db.write_txn(db):
            if _sent_before(db, sent_key()):   # the same form sent twice
                raise _Abort(redirect(url_for("dashboard")))
            row = next((r for r in open_gifts() if r["item"]["id"] == gift), None)
            if row is None:   # a guest was quicker, or it was removed in another tab
                flash(_t("told_gone", lang), "err")
                raise _Abort()
            item, st, chip = row["item"], row["st"], row["st"]["chip"]
            qty, minor = max(1, digits("qty")), None
            if chip:
                qty, minor = 0, digits("amount") * 100
                if not 0 < minor <= chip["remaining_minor"]:
                    flash(tf("told_amount", lang, amount=ob_money.fmt_minor(chip["remaining_minor"], "ILS", lang)), "err")
                    raise _Abort()
            elif qty > st["left"]:
                flash(tf("told_qty", lang, n=st["left"]), "err")
                raise _Abort()
            claim_id, _tok = _insert_claim(db, reg["id"], gift, name, "", "", qty, "chip" if chip else "item", minor,
                                           "ILS" if chip else None, int(item["price_nis"] or 0) * 100,
                                           sent_key(), lang, days=None, by="owner")
            if here:
                db.execute("UPDATE claims SET status='received', confirmed_at=? WHERE id=?", (_utc_stamp(), claim_id))
                _log_claim_event(db, claim_id, "received", "owner")
    except _Abort as ab:
        return ab.response or page(409)
    track("gift_told")
    flash(tf("told_done", lang, item=pick(item, "name", lang)), "ok")
    return redirect(url_for("dashboard", _anchor="claim-%d" % claim_id))


@app.route("/dashboard/list", methods=["GET", "POST"])
@login_required
def paper_list():
    """The registry on paper, for family without internet: what is still open, in large print, and the phone number to
    call before buying (kept in the registry's preferences)."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    if request.method == "POST":
        phone = " ".join((request.form.get("phone") or "").split())[:40]
        who = " ".join((request.form.get("who") or "").split())[:60]
        if phone and not re.fullmatch(r"[0-9+()\-. ]{6,40}", phone):
            flash(_t("paper_bad_phone", current_lang()), "err")
        else:
            with ob_db.write_txn(db):
                prefs = _prefs(db.execute("SELECT * FROM registries WHERE id=?", (reg["id"],)).fetchone())
                prefs.update(paper_phone=phone, paper_who=who)
                db.execute("UPDATE registries SET preferences_json=? WHERE id=?", (json.dumps(prefs), reg["id"]))
            flash(_t("paper_saved", current_lang()), "ok")
        return redirect(url_for("paper_list"))
    breakdown = item_claim_breakdown(reg["id"])
    groups, money = {}, []
    for m in db.execute("SELECT * FROM registry_items WHERE registry_id=? AND archived=0 ORDER BY priority DESC, price_nis, id",
                        (reg["id"],)):
        st = gift_status(m, breakdown)
        if st["left"] <= 0 or m["availability"] == "unavailable":
            continue
        if is_fund(m) or m["kind"] == "cash_need" or st["chip"]:
            money.append(dict(item=m, st=st))
        else:
            groups.setdefault(m["category"], []).append(dict(item=m, st=st))
    prefs = _prefs(reg)
    return render_template("paper_list.html", reg=reg, money=money, phone=prefs.get("paper_phone", ""), who=prefs.get("paper_who", ""),
                           today=date.today().isoformat(),
                           groups=[(c, groups[c]) for c in sorted(groups, key=lambda c: list(CATEGORIES).index(c)
                                                                  if c in CATEGORIES else 99)])


@app.route("/dashboard/qr.svg")
@login_required
def dashboard_qr():
    reg = user_registry()
    if not reg:
        abort(404)
    return qr_svg(registry_share_url(reg["slug"]))


# ---------------------------------------------------------------- share kit
SHARE_KINDS = ("family", "friends", "abroad", "invite", "reminder")


def share_messages(reg, msg_lang):
    """Ready-to-send messages in `msg_lang`, each linking to the registry page in that language
    (a Hebrew message opens the Hebrew page whatever language the couple uses). The abroad
    message mentions the cash option only when the couple has a payment link or an Israeli account, and
    Zelle / the US account when they added one (never the details: those stay behind the page's button);
    the reminder only shows while the date is 3+ days away."""
    link = ext_url("registry", slug=reg["slug"], **({"lang": "he"} if msg_lang == "he" else {}))
    cash = _t("share_msg_abroad_cash", msg_lang) if (reg_pay_links(reg) or reg_bank(reg)) else ""
    us = reg_us(reg)
    if us:
        cash += _t("share_msg_abroad_zelle" if us["zelle"] else "share_msg_abroad_usbank", msg_lang)
    try:
        days = (date.fromisoformat(reg["event_date"]) - date.today()).days
    except (ValueError, TypeError):
        days = 0
    out = []
    for kind in SHARE_KINDS:
        if kind == "reminder" and days < 3:
            continue
        text = _t("share_msg_" + kind, msg_lang).format(
            link=link, names=pick(reg, "couple_names", msg_lang), cash=cash, n=days)
        out.append(dict(kind=kind, text=text, subject=_t("share_mail_subj", msg_lang)))
    return out


@app.route("/registry/share")
@login_required
def registry_share():
    """Share kit: the messages in the couple's language first, the other language folded below,
    each with WhatsApp / email / copy (an edited message sends as edited: app.js), plus the QR
    code and the printable insert."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    lang = current_lang()
    groups = [(code, share_messages(reg, code)) for code in (lang, "he" if lang == "en" else "en")]
    typed = session.pop("link_typed", "")
    return render_template("share.html", reg=reg, groups=groups, link_base=ext_url("registry", slug="x")[:-1],
                           link_typed=typed, can_rename=is_reg_owner(reg),
                           link_idea=typed or suggested_link(get_db(), reg))


LINK_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
LINK_MIN, LINK_MAX, LINK_CHANGES = 4, 40, 10
LINK_KEPT = {"admin", "ourbayis", "official", "sample", "help", "support", "registry", "login", "signup", "contact"}


def link_taken(db, slug, reg_id=None):
    """Does another registry have this address, or did one ever have it? (Not counting registry `reg_id`.)"""
    return bool(
        db.execute("SELECT 1 FROM registries WHERE slug=? AND id IS NOT ?", (slug, reg_id)).fetchone()
        or db.execute("SELECT 1 FROM registry_links WHERE slug=? AND registry_id IS NOT ?", (slug, reg_id)).fetchone()
        or db.execute("SELECT 1 FROM retired_links WHERE slug_hash=?", (ob_security.hash_token(slug),)).fetchone())


def suggested_link(db, reg):
    """A short free address from the couple's names ("dina-yossi"), or "" when their names give none."""
    base = slugify(re.sub(r"\s+(?:and|&)\s+", " ", reg["couple_names"] or "", flags=re.I))[:LINK_MAX - 5].strip("-")
    if base in LINK_KEPT or len(base) < LINK_MIN:
        return ""
    year = (reg["event_date"] or "")[:4]
    for idea in (base, f"{base}-{year}" if year.isdigit() else ""):
        if idea and idea != reg["slug"] and not link_taken(db, idea, reg["id"]):
            return idea
    return ""


@app.route("/registry/link", methods=["POST"])
@login_required
def registry_link():
    """The couple's own address for their registry. The one they had keeps opening it, so nothing already sent or printed
    breaks, and nobody else can ever take it."""
    reg = _owned_registry_or_403()
    lang = current_lang()
    here = redirect(url_for("registry_share", _anchor="your-link"))
    if rate_limited("own_link", limit=30, per=3600):
        abort(429)
    typed = (request.form.get("link") or "").strip().lower()
    typed = re.sub(r"[\s_]+", "-", typed.rsplit("/", 1)[-1])[:80]      # a pasted whole link: its last part
    if typed == reg["slug"]:
        return here
    problem = None
    db = get_db()
    if not LINK_RE.fullmatch(typed) or not LINK_MIN <= len(typed) <= LINK_MAX or typed in LINK_KEPT:
        problem = "link_bad"
    else:
        with ob_db.write_txn(db):
            if link_taken(db, typed, reg["id"]):
                problem = "link_taken"
            elif (db.execute("SELECT COUNT(*) FROM registry_links WHERE registry_id=?", (reg["id"],)).fetchone()[0]
                    >= LINK_CHANGES and not db.execute("SELECT 1 FROM registry_links WHERE slug=?", (typed,)).fetchone()):
                problem = "link_enough"
            else:
                db.execute("DELETE FROM registry_links WHERE slug=?", (typed,))      # back to one they had before
                db.execute("INSERT OR IGNORE INTO registry_links (slug, registry_id) VALUES (?,?)", (reg["slug"], reg["id"]))
                db.execute("UPDATE registries SET slug=? WHERE id=?", (typed, reg["id"]))
    if problem:
        session["link_typed"] = typed[:LINK_MAX]
        flash(_t(problem, lang), "err")
    else:
        flash(_t("link_saved", lang), "ok")
    return here


@app.route("/registry/switch/<int:rid>", methods=["POST"])
@login_required
def registry_switch(rid):
    """Make one of the account's registries the active one for this browser session."""
    if not any(r["id"] == rid for r in user_registries()):
        abort(404)
    _make_active(rid)
    here = ob_security.safe_next(request.form.get("next")) or ""
    if not here or re.search(r"/o?[0-9]", here):   # (the page of one gift belongs to the registry they're leaving)
        here = url_for("dashboard")
    return redirect(here)


@app.route("/registry/new", methods=["GET", "POST"])
@login_required
def registry_new():
    another = request.args.get("another") == "1"
    if another:
        if sum(1 for r in user_registries() if r["role"] == "owner") >= MAX_REGISTRIES:
            flash(tf("reg_cap", current_lang(), n=MAX_REGISTRIES), "err")
            return redirect(url_for("dashboard"))
    elif user_registry():
        return redirect(url_for("registry_edit"))
    if request.method == "POST":
        return _save_registry(None)
    # the name they gave at signup is almost always who the registry is for —
    # start "Your names" with it rather than asking twice
    user = current_user()
    start = {"couple_names": user["name"]} if user and user["name"] else None
    return render_template("registry_form.html", reg=None, form=start, prefs={})


@app.route("/registry/edit", methods=["GET", "POST"])
@login_required
def registry_edit():
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    if request.method == "POST":
        return _save_registry(reg)
    return render_template("registry_form.html", reg=reg, prefs=_prefs(reg))


PREFERENCE_FIELDS = ("bed_size", "colors", "apartment_size", "furnished",
                     "arrival_date", "items_needed", "deliver_from", "no_else")
VISIBILITY_VALUES = ("draft", "unlisted", "public")


def _hebrew_picked(f):
    """The day, month and year chosen in the form's Hebrew picker, when they aren't what the page showed (`hdate_was`); else None."""
    picked = tuple((f.get(k) or "").strip() for k in ("hd_day", "hd_month", "hd_year"))
    return picked if any(picked) and "|".join(picked) != (f.get("hdate_was") or "") else None


def _form_event_date(f, lang):
    """The simcha date from the registry form as ISO ('' for none); ValueError with the
    message to show. The Hebrew picker (hd_day / hd_month / hd_year) wins only when the
    couple changed it: `hdate_was` carries what the page showed, so on a form prefilled
    from the saved date, editing just the calendar date still works."""
    picked = _hebrew_picked(f)
    if picked:
        if not all(picked):
            raise ValueError(_t("r_hdate_incomplete", lang))
        try:
            day, year = int(picked[0]), int(picked[2])
        except ValueError:
            raise ValueError(_t("r_bad_date", lang))
        month = ob_hebcal.resolve_month(picked[1], year)
        if month is None or not 5600 <= year <= 6000:
            raise ValueError(_t("r_bad_date", lang))
        try:
            return ob_hebcal.from_hebrew(year, month, day).isoformat()
        except ValueError:
            raise ValueError(_t("r_hdate_no_day", lang).format(
                month=ob_hebcal.month_name(year, month, lang),
                year=ob_hebcal.numeral(year) if lang == "he" else year,
                days=ob_hebcal.month_days(month, year)))
    raw = (f.get("event_date") or "").strip()
    if not raw:
        return ""
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError:
        raise ValueError(_t("r_bad_date", lang))


def _flash_date_note(event_type, event_date, old_date, lang):
    """A newly set wedding date on Shabbos, Yom Tov, Chol Hamoed or Tisha B'Av gets one
    gentle "check the date" note (motzei Shabbos weddings are real, so it never blocks).
    Other simchas skip it: a bar mitzvah or a bris on Shabbos is ordinary."""
    if event_type != "wedding" or not event_date or event_date == (old_date or ""):
        return
    note = ob_hebcal.day_note(date.fromisoformat(event_date))
    if not note:
        return
    kind, holiday = note
    when = f"{format_date(event_date, lang)} ({ob_hebcal.format_hebrew(event_date, lang)})"
    flash(_t("r_date_note_" + kind, lang).format(
        date=when, holiday=_t("hol_" + holiday, lang) if holiday else ""), "warn")


def hdate_form(form, reg, lang):
    """What the registry form's Hebrew-date picker shows: the submitted values when the
    form came back with an error, else the saved date's Hebrew date; plus the year list
    (last year to three years on, and the shown year if it's outside that)."""
    if form is not None and "hdate_was" in form:
        shown = tuple((form.get(k) or "") for k in ("hd_day", "hd_month", "hd_year"))
        was = form.get("hdate_was") or ""
    else:
        iso = (form or {}).get("event_date") or (reg["event_date"] if reg else "") or ""
        try:
            y, m, d = ob_hebcal.to_hebrew(date.fromisoformat(iso[:10]))
            shown = (str(d), ob_hebcal.month_choice(y, m), str(y))
        except ValueError:
            shown = ("", "", "")
        was = "|".join(shown) if any(shown) else ""
    this_year = ob_hebcal.to_hebrew(date.today())[0]
    years = list(range(this_year - 1, this_year + 4))
    if re.fullmatch(r"[0-9]{4}", shown[2]) and int(shown[2]) not in years:
        years.append(int(shown[2]))
        years.sort()
    return dict(day=shown[0], month=shown[1], year=shown[2], was=was,
                open=any(shown) and "|".join(shown) != was,
                days=range(1, 31), years=[(y, ob_hebcal.numeral(y) if lang == "he" else str(y)) for y in years],
                months=[(c, ob_hebcal.choice_label(c, lang)) for c in ob_hebcal.MONTH_CHOICES])


US_COLS = ("us_holder", "us_zelle", "us_routing", "us_account", "us_kind")
BANK_COLS = ("bank_holder", "bank_code", "bank_branch", "bank_account", "bank_iban") + US_COLS
PAY_COLS = ("paypal_url", "stripe_url", "bit_url")

# the settings form: its parts, and the boxes in each
SETTINGS_PARTS = {
    "rform_step_details": ("couple_names", "couple_names_he", "event_type", "event_date", "city", "title", "title_he", "message", "message_he"),
    "rform_step_delivery": ("delivery_note", "delivery_note_he", "deliver_from"),
    "rform_step_payment": PAY_COLS + BANK_COLS,
    "rform_step_cover": ("cover",),
    "rform_step_prefs": ("bed_size", "colors", "apartment_size", "furnished", "arrival_date", "items_needed"),
    "rform_step_visibility": ("no_else", "visibility"),
}
SETTINGS_NAMES = {box: part for part, boxes in SETTINGS_PARTS.items() for box in boxes}


def settings_shown(reg):
    """What every box of the settings form holds for this registry, as a browser sends it when nobody touches it (see only_changed)."""
    prefs, keys = _prefs(reg), reg.keys()
    shown = {box: prefs.get(box, "") if box in PREFERENCE_FIELDS else (reg[box] if box in keys else "") for box in SETTINGS_NAMES}
    shown.update(event_type=shown["event_type"] or "wedding", us_kind=shown["us_kind"] or "checking", cover=ob_covers.cover_of(reg),
                 no_else="1" if prefs.get("no_else") else "")
    if not is_reg_owner(reg):   # a helper sees these but can't send them
        shown = {k: v for k, v in shown.items() if k not in PAY_COLS + BANK_COLS}
    return shown


def _address_changed(reg, f):
    """Did the form change the delivery address to another one? (Not when it's cleared, or for spaces and line ends.)"""
    new = [" ".join((f.get(k) or "").split()) for k in ("delivery_note", "delivery_note_he")]
    return any(new) and new != [" ".join((reg[k] or "").split()) for k in ("delivery_note", "delivery_note_he")]


def _save_registry(reg):
    """4-section form: Details -> Israel preferences -> Payment (optional) ->
    Visibility. On any validation error, re-render with `request.form` so the
    couple never loses what they typed (SPEC_V3 "Onboarding & dashboard")."""
    lang = current_lang()
    f, kept, over = request.form, [], []
    if reg:
        now, picked = settings_shown(reg), _hebrew_picked(f)
        if picked:
            now.pop("event_date")   # changed here, in the Hebrew picker
        f, kept, over = only_changed(f, now)
        if "event_date" in kept:   # the picker still has the old one
            for box in ("hd_day", "hd_month", "hd_year", "hdate_was"):
                f.poplist(box)
    title = (f.get("title") or "").strip()[:160]
    couple = (f.get("couple_names") or "").strip()[:160]
    pay = {}
    pay_errors = []
    for col in PAY_COLS:
        u = (f.get(col) or "").strip()[:300]
        if not u:
            pay[col] = ""
            continue
        try:
            _provider, canon = ob_security.classify_pay_url(u)
            pay[col] = canon
        except ValueError as e:
            pay[col] = u  # keep what they typed so they can fix it
            pay_errors.append(_t(str(e), lang))
    bank, bank_err = ob_security.validate_bank(f.get("bank_holder"), f.get("bank_code"), f.get("bank_branch"),
                                               f.get("bank_account"), f.get("bank_iban"))
    if bank_err:
        pay_errors.append(_t(bank_err, lang))
    us, us_err = ob_security.validate_us(*(f.get(c) for c in US_COLS))
    if us_err:
        pay_errors.append(_t(us_err, lang))
    bank.update(us)
    if reg and not is_reg_owner(reg):
        # a helper edits everything else; where guests' money goes stays the owner's decision
        pay = {c: (reg[c] or "") for c in PAY_COLS}
        bank = {c: (reg[c] or "") for c in BANK_COLS}
        pay_errors = []
    event_type = f.get("event_type") if f.get("event_type") in EVENT_TYPES else "wedding"
    visibility = f.get("visibility") if f.get("visibility") in VISIBILITY_VALUES else (
        reg["visibility"] if reg else "unlisted")
    prefs = _prefs(reg) if reg else {}
    for pf in PREFERENCE_FIELDS:
        val = (f.get(pf) or "").strip()[:300]
        if val:
            prefs[pf] = val
        else:
            prefs.pop(pf, None)
    try:  # "deliver gifts from" must be a real date, else it is dropped
        if prefs.get("deliver_from"):
            prefs["deliver_from"] = date.fromisoformat(prefs["deliver_from"][:10]).isoformat()
    except ValueError:
        prefs.pop("deliver_from", None)
    if reg and _address_changed(reg, f):
        prefs["address_changed_at"] = _utc_stamp()   # guests who reserved before this may have the old one
    if "visibility" in f:
        prefs["visibility_reviewed_at"] = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    if not reg and not title:  # first-time setup: the title can wait ("Our new home" until they change it)
        title = _t("r_default_title", "en")
    if not title or not couple:
        flash(_t("form_error", lang), "err")
        return render_template("registry_form.html", reg=reg, form=f, prefs=prefs)
    try:
        event_date = _form_event_date(f, lang)
    except ValueError as e:
        flash(str(e), "err")
        return render_template("registry_form.html", reg=reg, form=f, prefs=prefs)
    if pay_errors:
        for msg in pay_errors:
            flash(msg, "err")
        return render_template("registry_form.html", reg=reg, form=f, prefs=prefs)
    db = get_db()
    # payment-link changes are security-sensitive (they redirect guest money) —
    # require the couple to re-enter their current password whenever any pay
    # field actually changes, per SPEC_V3 "Security".
    if reg:
        changed_bank = any(bank[c] != ((reg[c] if c in reg.keys() else "") or "") for c in BANK_COLS)
        changed_pay = changed_bank or any(pay[c] != (reg[c] if c in reg.keys() else "") for c in PAY_COLS)
        if changed_pay:
            if rate_limited("pay_reauth", limit=8, per=900):
                abort(429)
            cur_pw = f.get("current_password") or ""
            user = db.execute("SELECT * FROM users WHERE id=?", (session["uid"],)).fetchone()
            if not cur_pw or not check_password_hash(user["pw_hash"], cur_pw):
                flash(_t("reauth_required", lang), "err")
                return render_template("registry_form.html", reg=reg, form=f, prefs=prefs, show_reauth=True)
    title_he = (f.get("title_he") or "").strip()[:160]
    if not reg and not title_he and title == _t("r_default_title", "en"):
        title_he = _t("r_default_title", "he")
    fields = (title, title_he,
              couple, (f.get("couple_names_he") or "").strip()[:160],
              event_type, event_date,
              (f.get("city") or "").strip()[:120],
              (f.get("message") or "").strip()[:2000],
              (f.get("message_he") or "").strip()[:2000],
              pay["paypal_url"], pay["stripe_url"], pay["bit_url"],
              1 if visibility == "public" else 0, visibility,
              (f.get("delivery_note") or "").strip()[:1000],
              (f.get("delivery_note_he") or "").strip()[:1000],
              json.dumps(prefs)) + tuple(bank[c] for c in BANK_COLS)
    if reg:
        with ob_db.write_txn(db):
            db.execute(
                "UPDATE registries SET title=?, title_he=?, couple_names=?, couple_names_he=?,"
                " event_type=?, event_date=?, city=?, message=?, message_he=?, paypal_url=?,"
                " stripe_url=?, bit_url=?, is_public=?, visibility=?, delivery_note=?,"
                " delivery_note_he=?, preferences_json=?, bank_holder=?, bank_code=?, bank_branch=?,"
                " bank_account=?, bank_iban=?, us_holder=?, us_zelle=?, us_routing=?, us_account=?, us_kind=?"
                " WHERE id=?",
                fields + (reg["id"],))
            if "cover" in f:
                db.execute("UPDATE registries SET cover=? WHERE id=?", (ob_covers.clean(f["cover"]), reg["id"]))
            if event_date != (reg["event_date"] or ""):
                _move_reminders(db, reg["id"], event_date)
            if changed_pay:
                db.execute("UPDATE users SET session_ver=session_ver+1 WHERE id=?", (session["uid"],))
                session["sv"] = db.execute("SELECT session_ver FROM users WHERE id=?",
                                           (session["uid"],)).fetchone()[0]
                pay_changed = True
            else:
                pay_changed = False
            if _address_changed(reg, f):
                _concierge_moved(db, reg)
        if pay_changed:
            # these links decide where guests' money goes: always tell the account owner
            owner = db.execute("SELECT email FROM users WHERE id=?", (session["uid"],)).fetchone()
            if owner and owner["email"]:
                links = ("\n".join(u for u in (pay["paypal_url"], pay["stripe_url"], pay["bit_url"]) if u)
                         or _t("mail_paylinks_none", lang))
                if bank["bank_holder"]:
                    links += "\n" + _t("mail_bank_line", lang).format(
                        holder=bank["bank_holder"], bank=bank["bank_code"],
                        account=bank["bank_iban"] or (bank["bank_branch"] + "/" + bank["bank_account"]))
                if bank["us_zelle"]:
                    links += "\n" + _t("mail_zelle_line", lang).format(holder=bank["us_holder"], zelle=bank["us_zelle"])
                if bank["us_account"]:   # an email is no place for the whole number
                    links += "\n" + _t("mail_us_line", lang).format(holder=bank["us_holder"], last4=bank["us_account"][-4:])
                pl_body = _t("mail_paylinks_body", lang).format(links=links, contact=mail_url("contact", lang))
                send_mail(owner["email"], _t("mail_paylinks_subj", lang), pl_body,
                          html=mail_html(lang, pl_body,
                                         button=(_t("mail_btn_contact", lang), mail_url("contact", lang))))
        flash(_t("r_saved", lang), "ok")
        _flash_both(kept, over, SETTINGS_NAMES, lang)
        _flash_date_note(event_type, event_date, reg["event_date"], lang)
        return redirect(url_for("dashboard"))
    slug = slugify(couple)[:40] + "-" + secrets.token_hex(2)
    while link_taken(db, slug):
        slug = slugify(couple)[:40] + "-" + secrets.token_hex(2)
    with ob_db.write_txn(db):
        if request.args.get("another") == "1":
            if db.execute("SELECT COUNT(*) FROM registries WHERE user_id=?",
                          (session["uid"],)).fetchone()[0] >= MAX_REGISTRIES:
                flash(tf("reg_cap", lang, n=MAX_REGISTRIES), "err")
                return redirect(url_for("dashboard"))
            # a double-clicked "create": the same title + names made by this account seconds ago -> that one
            twin = db.execute("SELECT id FROM registries WHERE user_id=? AND title=? AND couple_names=?"
                              " AND created_at >= datetime('now', '-30 seconds') ORDER BY id DESC LIMIT 1",
                              (session["uid"], title, couple)).fetchone()
            if twin:
                _make_active(twin["id"])
                return redirect(url_for("dashboard"))
        elif (db.execute("SELECT 1 FROM registries WHERE user_id=?", (session["uid"],)).fetchone()
                or db.execute("SELECT 1 FROM registry_members WHERE user_id=?", (session["uid"],)).fetchone()):
            return redirect(url_for("registry_edit"))  # a double-submitted create form, or already helping
        cur = db.execute(
            "INSERT INTO registries (user_id, slug, title, title_he, couple_names,"
            " couple_names_he, event_type, event_date, city, message, message_he,"
            " paypal_url, stripe_url, bit_url, is_public, visibility, delivery_note,"
            " delivery_note_he, preferences_json, bank_holder, bank_code, bank_branch, bank_account, bank_iban,"
            " us_holder, us_zelle, us_routing, us_account, us_kind)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (session["uid"], slug) + fields)
        reg_id = cur.lastrowid
        if request.args.get("another") == "1":
            _make_active(reg_id)
        pending = session.pop("pending_add", None) or []
        picked = _apply_pending_add(db, reg_id, pending) if pending else 0
        if picked:
            _maybe_track_first_gifts(db, reg_id, picked)
        session.pop("pending_qty", None)
    track("registry_created")
    flash(_t("r_created", lang), "ok")
    if picked:
        flash(tf("pick_saved", lang, n=picked), "ok")   # what they picked with "+" before signing up is on it
    _flash_date_note(event_type, event_date, "", lang)
    pending_link = session.pop("pending_link", None)  # they came from an "Add to OurBayis" button/share
    if pending_link:
        return redirect(url_for("add_from_link", url=pending_link))
    return redirect(url_for("items_manage"))


@app.route("/registry/items")
@login_required
def items_manage():
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    prefill = session.pop("link_prefill", None) or {}   # set by items_lookup; gone after one view
    lookup_note = prefill.get("status", "")
    cat = request.args.get("cat", "")
    q = (request.args.get("q") or "").strip()
    sql = "SELECT * FROM catalog_items WHERE active=1"
    params = []
    if cat in CATEGORIES:
        sql += " AND category=?"
        params.append(cat)
    if q:
        clause, qparams = ob_search.search_clause(q)
        sql += clause
        params += qparams
    # a page at a time, as on the public catalog: the whole catalog on one page was over 800KB for a phone
    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    browsing = bool(q or cat or request.args.get("page"))   # what the add box found; the whole catalog has its own page
    total = db.execute(f"SELECT COUNT(*) FROM ({sql})", params).fetchone()[0] if browsing else 0
    pages = max(1, (total + ITEMS_ADD_PAGE_SIZE - 1) // ITEMS_ADD_PAGE_SIZE)
    page = min(page, pages)
    rank, rank_params = ob_search.rank_expr(q) if q else ("", [])
    catalog = db.execute(sql + f" ORDER BY {rank + ', ' if rank else ''}{CATALOG_SORTS['']} LIMIT ? OFFSET ?",
                         params + rank_params + [ITEMS_ADD_PAGE_SIZE, (page - 1) * ITEMS_ADD_PAGE_SIZE]).fetchall() if browsing else []
    if q and total < 3:   # same fallback as the public catalog search
        pool = db.execute("SELECT * FROM catalog_items WHERE active=1" + (" AND category=?" if cat in CATEGORIES else ""),
                          [cat] if cat in CATEGORIES else []).fetchall()
        by_id, seen = {r["id"]: r for r in pool}, {c["id"] for c in catalog}
        catalog = list(catalog) + [by_id[i] for i in ob_match.ranked(q, pool, limit=24) if i not in seen]
    # gifts removed over an hour ago that no guest ever reserved: "Undo" has lapsed, so they go. One a guest asked about
    # stays: its question would lose its gift, and an answer shown to everyone would be read as about the whole registry
    db.execute("DELETE FROM registry_items WHERE registry_id=? AND archived=2"
               " AND COALESCE(removed_at, '') < datetime('now', '-1 hour')"
               " AND NOT EXISTS (SELECT 1 FROM claims WHERE item_id=registry_items.id)"
               " AND NOT EXISTS (SELECT 1 FROM questions WHERE item_id=registry_items.id)", (reg["id"],))
    mine = db.execute(
        "SELECT * FROM registry_items WHERE registry_id=? AND archived=0" + item_order(reg), (reg["id"],)).fetchall()
    archived = db.execute(
        "SELECT * FROM registry_items WHERE registry_id=? AND archived IN (1, 2)"
        " ORDER BY archived DESC, category, id", (reg["id"],)).fetchall()
    ours = _being_ordered(db, reg["id"])   # on "What's left to buy" instead, with where the order stands
    archived = [a for a in archived if a["id"] not in ours]
    archived_claim_counts = {a["id"]: db.execute(
        "SELECT COUNT(*) FROM claims WHERE item_id=?", (a["id"],)).fetchone()[0] for a in archived}
    have_catalog_ids = {m["catalog_id"] for m in mine if m["catalog_id"]}
    breakdown = item_claim_breakdown(reg["id"])
    claimed = {k: v["committed"] for k, v in breakdown.items()}
    n_committed = sum(1 for m in mine if claimed.get(m["id"]))
    packs = [] if mine else ready_lists(db, reg)
    n_needs_link = 0 if reg_cash_ok(reg) else sum(1 for m in mine if not m["url"])
    price_news = _catalog_price_news(db, mine)
    stock_news = _catalog_stock_news(db, mine, have_catalog_ids)
    return render_template("items.html", reg=reg, packs=packs, catalog=catalog, mine=mine, archived=archived,
                           archived_claim_counts=archived_claim_counts,
                           have=have_catalog_ids, claimed=claimed, breakdown=breakdown, cat=cat, q=q,
                           page=page, pages=pages, browsing=browsing, mine_find_min=MINE_FIND_MIN,
                           n_committed=n_committed, n_needs_link=n_needs_link, price_news=price_news, stock_news=stock_news,
                           prefill=prefill, lookup_note=lookup_note, has_pay=reg_cash_ok(reg))


# ------------------------------------------------- paste a link from any store
# Friendly store names for hosts the catalog already uses (matched on a dot boundary).
STORE_NAMES = {
    "ksp.co.il": "KSP",
    "judaicawebstore.com": "Judaica WebStore",
    "homecenter.co.il": "Home Center",
    "payngo.co.il": "Machsanei Chashmal",
    "heichal.co.il": "Heichal Menachem",
    "vardinon.co.il": "Vardinon",
    "ikea.com": "IKEA",
    "ikea.co.il": "IKEA",
    "ace.co.il": "ACE",
    "pomeranzbooks.co.il": "Pomeranz Books",
    "zarahome.com": "Zara Home",
    "foxhome.co.il": "Fox Home",
    "golfco.co.il": "Golf & Co",
    "naaman.co.il": "Naaman",
    "hakolabait.co.il": "Hakol LaBait",
    "bug.co.il": "Bug",
    "cookshop.co.il": "Cookshop",
    "classica-asher.co.il": "Classica Asher",
    "culinartica.co.il": "Culinartica",
    "sodastream.co.il": "SodaStream Israel",
    "judaicagifts.co.il": "Judaica Gifts",
    "levhabait.co.il": "Lev HaBayit",
    "moonled.co.il": "Moonled",
    "soferavi.co.il": "Avi Sofer",
    "hazorfim.co.il": "Hazorfim",
    "homestyle.co.il": "Homestyle",
    "kdusha.co.il": "Kdusha",
    "shilav.co.il": "Shilav",
    "baby-star.co.il": "Baby Star",
}
_HEBREW_RE = re.compile(r"[֐-׿]")
LOOKUP_LIMIT = 20          # pasted-link lookups per couple per LOOKUP_PER seconds
LOOKUP_PER = 600


def _link_host(url):
    try:
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def store_name_for(host, site_name=""):
    """A friendly store name: the known-store table, else the page's own site name, else the
    host's main label capitalised ("shop.example.co.il" -> "Example")."""
    host = (host or "").lower()
    for dom, label in STORE_NAMES.items():
        if host == dom or host.endswith("." + dom):
            return label
    parts = host.split(".")
    if "amazon" in parts[-3:-1]:
        return "Amazon"
    site_name = " ".join((site_name or "").split())[:120]
    if site_name:
        return site_name
    labels = [p for p in parts[:-1] if p]
    while len(labels) > 1 and labels[-1] in ("co", "com", "org", "net", "gov", "ac"):
        labels.pop()
    return labels[-1].capitalize() if labels else ""


def clean_image_url(raw):
    """A picture link we keep: https only, the app's URL check, at most 500 chars; else ''."""
    raw = (raw or "").strip()
    return raw if raw.startswith("https://") and len(raw) <= 500 and valid_http_url(raw) else ""


def _lookup_price(info):
    """(whole shekels or None, original price text or ''): ILS as is, another currency only
    when ob_money has a rate for it (then the text is shown so the couple checks it)."""
    try:
        price = Decimal(str(info.get("price")).replace(",", ""))
    except (InvalidOperation, TypeError, ValueError):
        return None, ""
    cur = (info.get("currency") or "").upper()
    cur = "ILS" if cur == "NIS" else cur
    if not price.is_finite() or price <= 0:
        return None, ""
    original = ""
    if cur == "ILS":
        ils = price
    elif cur and ob_money.RATES.get(cur):
        ils = price * Decimal(str(ob_money.RATES[cur]))
        try:
            original = ob_money.fmt_minor(ob_money.to_minor(price, cur), cur)
        except ValueError:
            return None, ""
    else:
        return None, ""
    whole = int(ils.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return (whole, original) if 0 < whole <= 99999 else (None, "")


def link_prefill(link, info):
    """Turn a lookup() result into the custom-form prefill dict (+ a `status` for the note).
    status: ok | unread (we kept what we could) | bad (nothing usable at all)."""
    if info.get("error") in ("bad_url", "blocked_host"):
        return {"status": "bad"}
    url = ""
    pasted = link.strip()
    if pasted and not pasted.startswith("http"):
        pasted = "https://" + pasted
    for cand in (info.get("url"), pasted):
        if cand and valid_http_url(cand):
            url = cand
            break
    host = _link_host(url) or _link_host(info.get("url") or "") or (info.get("host") or "")
    out = {"status": "ok" if info.get("ok") and url else "unread", "url": url, "host": host,
           "store": store_name_for(host, info.get("site_name") if info.get("ok") else "") if host else ""}
    if out["status"] == "unread" and not url:
        out["store"] = ""
    if info.get("ok"):
        name = " ".join((info.get("name") or "").split())[:200]
        out["name"] = name
        out["name_he"] = name if _HEBREW_RE.search(name) else ""
        out["image"] = clean_image_url(info.get("image"))
        price, original = _lookup_price(info)
        if price:
            out["price_nis"] = price
            out["converted_from"] = original
    return out


@app.route("/registry/items/lookup", methods=["POST"])
@login_required
def items_lookup():
    """Fetch the pasted store link once, stash the prefill in the session and redirect, so a
    refresh of the items page never fetches again. Nothing is saved until the couple presses Add."""
    if not user_registry():
        return redirect(url_for("registry_new"))
    return _lookup_link((request.form.get("link") or "").strip()[:2000])


def _lookup_link(link):
    if ob_security.rate_limited(get_db(), "lookup", f"u{session.get('uid')}", LOOKUP_LIMIT, LOOKUP_PER):
        session["link_prefill"] = {"status": "limited"}
    elif not link:
        session["link_prefill"] = {"status": "bad"}
    else:
        session["link_prefill"] = link_prefill(link, ob_linkinfo.lookup(link))
    return redirect(url_for("items_manage", _anchor="custom"))


_SHARE_URL_RE = re.compile(r"https?://[^\s<>\"'`]+", re.I)
_WHOLE_URL_RE = re.compile(r"https?://\S+", re.I)


def link_from_share(url="", text="", title=""):
    """The product link from /add's query: `url` when it is one web address on its own, else the
    first http(s) address inside `url`/`text`/`title` (Android share sheets often put the link in
    `text` with words around it). '' when there is none. It is only ever shown escaped and carried
    in a hidden field; the fetch (and its SSRF checks) happens in ob_linkinfo on the POST."""
    url = (url or "").strip()
    if len(url) <= 2000 and _WHOLE_URL_RE.fullmatch(url):
        return url
    for part in (url, text, title):
        m = _SHARE_URL_RE.search((part or "")[:4000])
        if m:
            return m.group(0).rstrip(".,;:!?")[:2000]
    return ""


@app.route("/add")
def add_from_link():
    """Landing page for the "Add to OurBayis" bookmarklet and the phone share sheet. GET only
    shows a confirmation (nothing is fetched here); its button POSTs the link to items_lookup.
    The link rides through login / signup / registry creation in session['pending_link']
    (login_required's `next` keeps only the path, not the query)."""
    link = link_from_share(request.args.get("url"), request.args.get("text"), request.args.get("title"))
    if not link and current_user() and session.get("pending_link"):
        return redirect(url_for("add_from_link", url=session.pop("pending_link")))
    if not current_user():
        if link:
            session["pending_link"] = link
        return redirect(url_for("login", next=url_for("add_from_link")))
    session.pop("pending_link", None)
    if not user_registry():
        if link:
            session["pending_link"] = link
        return redirect(url_for("registry_new"))
    return render_template("add_link.html", link=link)


def bookmarklet_href():
    """javascript: bookmark that opens /add for the page being viewed, in a new tab. Percent-encoded
    so it is a valid href; dragged to the bookmarks bar, a browser stores the decoded script."""
    code = ("(function(){window.open('" + ext_url("add_from_link") +
            "?url='+encodeURIComponent(location.href),'_blank','noopener')})()")
    return "javascript:" + quote(code, safe="(){}'+/:.?=,;_-")


app.jinja_env.globals["bookmarklet_href"] = bookmarklet_href


def _catalog_stock_news(db, items, have_ids=()):
    """{registry_item_id: {"alt": catalog row or None}} for items whose catalog product is now marked
    unavailable while the couple's copy is not (2026-11-28). "alt" is the in-stock member of the same option
    group closest in price that is not on the registry yet; the items page offers to add it."""
    news = {}
    for m in items:
        if not m["catalog_id"] or (m["availability"] or "") == "unavailable":
            continue
        c = db.execute("SELECT * FROM catalog_items WHERE id=? AND active=1", (m["catalog_id"],)).fetchone()
        if c and (c["availability"] or "") == "unavailable":
            news[m["id"]] = {"alt": in_stock_alternative(db, c, exclude_ids=set(have_ids))}
    return news


def _catalog_price_news(db, items):
    """{registry_item_id: catalog row} for items whose catalog product (same link) has a newer
    checked price than the one on the couple's list. The registry price is the couple's
    snapshot and refresh-registry-links leaves it alone, so the items page offers it instead.
    Skipped when the couple typed their own price (`price_nis` in overrides)."""
    news = {}
    for m in items:
        if not m["catalog_id"] or "price_nis" in (m["overrides"] or "").split(","):
            continue
        c = db.execute("SELECT id, url, price_nis, price_status, price_checked_at FROM catalog_items"
                       " WHERE id=? AND active=1", (m["catalog_id"],)).fetchone()
        if (c and c["price_status"] == "verified" and c["price_nis"] and c["url"]
                and c["url"] == m["url"] and c["price_nis"] != m["price_nis"]
                and (c["price_checked_at"] or "") > (m["price_checked_at"] or "")):
            news[m["id"]] = c
    return news


PRICE_DROP_MIN_PCT = 5       # guests see "lower now" only for a real drop: at least 5% ...
PRICE_DROP_MIN_NIS = 10      # ... and at least 10 shekels,
PRICE_DROP_MAX_AGE_DAYS = 45  # ... on a store price checked within the last 45 days


def _price_drops(db, items):
    """{registry_item_id: catalog row} for items whose catalog product (same link, couple did not type their
    own price) is verifiably cheaper now. Uses _catalog_price_news for identity, then the guest thresholds.
    A price that went up shows nothing; chip-in gifts keep their goal price."""
    cand = [m for m in items if m["catalog_id"] and not m["chip_in"] and m["price_nis"]]
    cutoff = (_today() - timedelta(days=PRICE_DROP_MAX_AGE_DAYS)).isoformat()
    out = {}
    for mid, c in _catalog_price_news(db, cand).items():
        m = next(i for i in cand if i["id"] == mid)
        diff = m["price_nis"] - c["price_nis"]
        if (diff >= PRICE_DROP_MIN_NIS and diff * 100 >= PRICE_DROP_MIN_PCT * m["price_nis"]
                and (c["price_checked_at"] or "")[:10] >= cutoff):
            out[mid] = c
    return out


def _with_price_drops(db, items):
    """(items, any_drop): dropped items become dicts showing the catalog's price (`price_nis`), with the
    couple's old one in `was_price`. Nothing is written; the couple still decides on /registry/items."""
    drops = _price_drops(db, items)
    if not drops:
        return items, False
    out = []
    for m in items:
        c = drops.get(m["id"])
        if c:
            m = dict(m)
            m.update(was_price=m["price_nis"], price_nis=c["price_nis"], price_status="verified",
                     price_checked_at=c["price_checked_at"])
        out.append(m)
    return out, True


PICK_MAX = 50   # gifts a visitor can pick before opening a registry (session["pending_add"])
PICK_PAGES = {"index", "search_page", "catalog_page", "catalog_item", "gift_ideas", "gift_category", "gift_type", "collection_page", "compare_group"}


def pick_ids():
    """Catalog ids a visitor has picked with "+" and not saved yet; None for someone who already has a registry
    (their "+" adds straight to it)."""
    if user_registry():
        return None
    return [i for i in (session.get("pending_add") or []) if isinstance(i, int)]


def picked_rows(limit=6):
    """The picked gifts themselves, newest first, for the sign-up and log-in pages: (rows, how many in all)."""
    ids = pick_ids() or []
    if not ids:
        return [], 0
    db = get_db()
    rows = {r["id"]: r for r in db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND id IN (%s)" % ",".join("?" * len(ids)), ids)}
    found = [rows[i] for i in reversed(ids) if i in rows]
    return found[:limit], len(found)


def _row_id(raw):
    """A row id typed into a form or a link, 0 for anything else. Not isdigit(): it takes "²", which int() refuses, and
    numbers too long for SQLite."""
    raw = (raw or "").strip()
    return int(raw) if re.fullmatch(r"[0-9]{1,12}", raw) else 0


def _shared_picks(raw):
    """Catalog ids from a shared "?g=12-45-78" link, in its order."""
    return list(dict.fromkeys(filter(None, map(_row_id, (raw or "")[:600].split("-")))))[:PICK_MAX]


@app.route("/picks", methods=["GET", "POST"])
def picks_page():
    """What a visitor has picked with "+" before opening a registry: see it, total it, take gifts off, show it to someone
    (?g=12-45-78 opens the same gifts for them, to add to their own). Adding and removing are the POST."""
    db = get_db()
    lang = current_lang()
    mine = pick_ids()           # None: they have a registry, so gifts go straight onto it
    if request.method == "POST":
        ids = _shared_picks(request.form.get("g"))
        if request.form.get("off"):
            gone = _shared_picks(request.form.get("off"))
            if mine is not None:
                session["pending_add"] = [i for i in mine if i not in gone]
            return redirect(url_for("picks_page"))
        if mine is None:
            reg = user_registry()
            with ob_db.write_txn(db):
                added = _apply_pending_add(db, reg["id"], ids)
                if added:
                    _maybe_track_first_gifts(db, reg["id"], added)
            flash(tf("picks_added", lang, n=added) if added else _t("picks_had", lang), "ok")
            return redirect(url_for("items_manage", _anchor="mine"))
        known = {r["id"] for r in db.execute("SELECT id FROM catalog_items WHERE active=1")}
        both = list(dict.fromkeys(mine + [i for i in ids if i in known]))
        if len(both) > PICK_MAX:
            flash(tf("pick_full", lang, n=PICK_MAX), "err")
        session["pending_add"] = both[:PICK_MAX]
        return redirect(url_for("picks_page"))
    shared = _shared_picks(request.args.get("g"))
    if mine is None and not shared:
        return redirect(url_for("items_manage"))
    ids = shared or list(reversed(mine))
    rows = {r["id"]: r for r in db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND id IN (%s)" % ",".join("?" * len(ids)), ids)} if ids else {}
    items = [rows[i] for i in ids if i in rows]
    g_ids = "-".join(str(i["id"]) for i in items)
    return render_template("picks.html", items=items, shared=bool(shared), g_ids=g_ids, has_reg=mine is None,
                           total=sum(i["price_nis"] or 0 for i in items),
                           link=ext_url("picks_page", g=g_ids, **({"lang": "he"} if lang == "he" else {})))


def _pick_json(db, cat_id, off=False):
    """"+" pressed by a visitor with no registry yet (static/app.js): keep the gift in their session, or take it
    off again. It goes onto the registry they open, or the one they log in to."""
    lang = current_lang()
    c = db.execute("SELECT * FROM catalog_items WHERE id=? AND active=1", (cat_id,)).fetchone()
    if not c:
        return jsonify(ok=False, message=_t("form_error", lang)), 404
    ids = pick_ids()
    if off:
        ids = [i for i in ids if i != c["id"]]
    elif c["id"] not in ids:
        if len(ids) >= PICK_MAX:
            return jsonify(ok=False, message=tf("pick_full", lang, n=PICK_MAX)), 409
        ids.append(c["id"])
    session["pending_add"] = ids
    return jsonify(ok=True, on=not off, n=len(ids), bar=tf("pick_n", lang, n=len(ids)) if ids else "",
                   message=tf("pick_off_note" if off else "pick_on_note", lang, item=pick(c, "name", lang)))


@app.route("/registry/items/add", methods=["POST"])
def items_add():
    """Logged in: add straight away. Logged out (catalog "Add" button before
    signup): queue the catalog_id in session['pending_add'] and send them to
    signup — applied to the registry once they create one (SPEC_V3
    "Onboarding" -> pending_add). Not @login_required: it handles the
    anonymous case itself instead of bouncing through login."""
    user = current_user()
    f = request.form
    cat_id = f.get("catalog_id")
    if wants_json() and pick_ids() is not None:
        return _pick_json(get_db(), cat_id, off=f.get("off") == "1")
    if not user:
        if not _row_id(cat_id):
            _stale_page("login")      # a gift typed on the couple's own page, after their login ended
        pending = session.get("pending_add") or []
        if _row_id(cat_id) not in pending:
            pending.append(_row_id(cat_id))
        session["pending_add"] = pending[-PICK_MAX:]
        flash(_t("pending_add_signup", current_lang()), "ok")
        return redirect(url_for("signup"))
    reg = user_registry()
    if not reg:
        if not _row_id(cat_id):
            abort(400)
        # an account with no registry yet: keep the gift for the one they're about to open
        session["pending_add"] = ([i for i in pick_ids() if i != _row_id(cat_id)] + [_row_id(cat_id)])[-PICK_MAX:]
        return redirect(url_for("registry_new"))
    db = get_db()
    if cat_id:
        c = db.execute("SELECT * FROM catalog_items WHERE id=? AND active=1", (cat_id,)).fetchone()
        if not c:
            abort(404)
        exists = db.execute(
            "SELECT 1 FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id=?",
            (reg["id"], c["id"])).fetchone()
        if not exists:
            _insert_registry_item_from_catalog(db, reg["id"], c)
            _maybe_track_first_gifts(db, reg["id"])
        if wants_json():
            item = db.execute("SELECT * FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id=?"
                              " ORDER BY id DESC LIMIT 1", (reg["id"], c["id"])).fetchone()
            return _row_json(db, reg, item, tf("added_note", current_lang(), item=pick(c, "name", current_lang())))
    else:
        name = (f.get("name") or "").strip()[:200]
        url = link_in(f.get("url"))[:500]
        if url and not url.startswith("http"):
            url = "https://" + url
        url_dropped = bool(url) and not valid_http_url(url)
        if url_dropped:
            url = ""
        price = form_price(f.get("price_nis"))
        duplicate = name and db.execute(
            "SELECT 1 FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NULL"
            " AND name=? AND url=? AND price_nis=?", (reg["id"], name, url, price)).fetchone()
        if url_dropped:
            flash(_t("custom_url_dropped", current_lang()), "err")
        if name and not duplicate:
            db.execute(
                "INSERT INTO registry_items (registry_id, name, name_he, category,"
                " price_nis, store, url, kind, image) VALUES (?,?,?,?,?,?,?,?,?)",
                (reg["id"], name, (f.get("name_he") or "").strip()[:200],
                 f.get("category") if f.get("category") in CATEGORIES else "home",
                 price, (f.get("store") or "").strip()[:120], url,
                 "product" if url else "idea", clean_image_url(f.get("image"))))
            _maybe_track_first_gifts(db, reg["id"])
            if wants_json():
                item = db.execute("SELECT * FROM registry_items WHERE registry_id=? ORDER BY id DESC LIMIT 1", (reg["id"],)).fetchone()
                return _row_json(db, reg, item, tf("added_note", current_lang(), item=name))
        elif not name:
            flash(_t("form_error", current_lang()), "err")
    if request.args.get("back") == "check":
        return redirect(url_for("registry_check") + "#" + (request.args.get("sec") or "budgets")[:20])
    if request.args.get("back") == "item":
        # back to a catalog item page; the slug is looked up, never used as a redirect target
        here = _catalog_by_slug(db, request.args.get("slug") or "")
        if here:
            return redirect(url_for("catalog_item", slug=catalog_slug(here)))
    if request.args.get("back") == "compare":
        # back to a comparison page; the group must exist (>= 2 active items), never used as a raw target
        grp = request.args.get("grp") or ""
        if grp in compare_groups(db):
            return redirect(url_for("compare_group", slug=grp))
    if request.args.get("back") == "cat" and request.args.get("cat_slug") in GIFT_CATS:
        kind = request.args.get("type_slug") or ""   # added from the type's page: back to it
        cat = request.args["cat_slug"]
        return redirect((url_for("gift_type", cat_slug=cat, type_slug=kind) if (GIFT_CATS[cat], kind) in ob_types.NAMES
                         else url_for("gift_category", cat_slug=cat))
                        + (f"#c-{cat_id}" if cat_id else ""))
    if request.args.get("back") == "coll" and request.args.get("coll_slug") in ob_collections.BY_SLUG:
        return redirect(url_for("collection_page", slug=request.args["coll_slug"])
                        + (f"#c-{cat_id}" if cat_id else ""))
    if request.args.get("back") == "catalog":
        keep ={k: request.args.get(k) for k in ("cat", "q", "price", "kind", "sort", "tier", "page")
                if request.args.get(k)}
        return redirect(url_for("catalog_page", **keep) + (f"#c-{cat_id}" if cat_id else ""))
    # back to the same page of the catalog, at the card just added
    page = request.args.get("page", "")
    return redirect(url_for("items_manage", cat=request.args.get("cat") or None, q=request.args.get("q") or None,
                            page=page if page.isdigit() and page != "1" else None)
                    + (f"#c-{c['id']}" if cat_id else "#mine"))


FUND_MIN, FUND_MAX = 100, 99999  # shekels: the goal of a cash fund


@app.route("/registry/items/fund", methods=["POST"])
@login_required
def items_fund():
    """A cash fund ("Sefarim fund"): a custom registry item with no store link that guests chip in
    toward (chip_in=1, qty 1, price = the goal). It needs a way to send money, as every chip-in does.
    The note is stored in `variant`, the field guests see as the couple's request."""
    lang = current_lang()
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    if not reg_cash_ok(reg):
        flash(_t("fund_need_pay", lang), "err")
        return redirect(url_for("registry_edit", _anchor="rf-payment"))
    f = request.form
    name = " ".join((f.get("name") or "").split())[:200]
    raw = (f.get("goal") or "").strip()
    if not name:
        flash(_t("fund_need_name", lang), "err")
        return redirect(url_for("items_manage", _anchor="fund"))
    if not re.fullmatch(r"[0-9]{1,6}", raw) or not FUND_MIN <= int(raw) <= FUND_MAX:
        flash(tf("fund_bad_goal", lang, lo="{:,}".format(FUND_MIN), hi="{:,}".format(FUND_MAX)), "err")
        return redirect(url_for("items_manage", _anchor="fund"))
    db = get_db()
    with ob_db.write_txn(db):
        dup = db.execute("SELECT 1 FROM registry_items WHERE registry_id=? AND archived=0 AND chip_in=1"
                         " AND catalog_id IS NULL AND name=? AND price_nis=?",
                         (reg["id"], name, int(raw))).fetchone()
        if not dup:
            db.execute(
                "INSERT INTO registry_items (registry_id, name, name_he, category, price_nis, store, url,"
                " kind, image, qty_wanted, chip_in, variant, price_status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (reg["id"], name, name if re.search("[֐-׿]", name) else "", "home", int(raw),
                 "", "", "idea", "", 1, 1, (f.get("note") or "").strip()[:120], ""))
            _maybe_track_first_gifts(db, reg["id"])
    flash(_t("fund_added", lang), "ok")
    return redirect(url_for("items_manage") + "#mine")


# ---------------------------------------------------------------- list check
CHECK_ROOMS = ("kitchen", "salon", "bedroom", "entry")   # rooms a category can put a gift in
CHECK_FEW = 3       # fewer open gifts than this in a guest budget = "only a few left"
CHECK_SUGGEST = 3   # catalog suggestions per gap


def _band_of(price):
    for key, (lo, hi) in CATALOG_PRICE_BANDS.items():
        if price >= lo and (hi is None or price < hi):
            return key
    return None


def _check_suggestions(db, have, band=None, room=None):
    """Catalog gifts not on the list yet for one gap: starter-pack staples first, then featured."""
    sql = "SELECT * FROM catalog_items WHERE active=1 AND price_nis > 0"
    params = []
    if band:
        lo, hi = CATALOG_PRICE_BANDS[band]
        sql += " AND price_nis >= ?" + (" AND price_nis < ?" if hi is not None else "")
        params += [lo] + ([hi] if hi is not None else [])
    if room:
        cats = [c for c, r in ROOM_FOR_CATEGORY.items() if r == room]
        sql += " AND category IN (%s)" % ",".join("?" * len(cats))
        params += cats
    if have:
        sql += " AND id NOT IN (%s)" % ",".join("?" * len(have))
        params += sorted(have)
    sql += " ORDER BY (starter_group != '') DESC, featured DESC, sort, id LIMIT ?"
    return db.execute(sql, params + [CHECK_SUGGEST]).fetchall()


def list_check(db, reg):
    """What a guest finds on the list right now, gap by gap. Counts are open gift units
    (qty still wanted minus what's reserved, on its way or received)."""
    items = db.execute("SELECT * FROM registry_items WHERE registry_id=? AND archived=0"
                       " ORDER BY priority DESC, price_nis, id", (reg["id"],)).fetchall()
    committed = {k: v["committed"] for k, v in item_claim_breakdown(reg["id"]).items()}
    have = {r["catalog_id"] for r in items if r["catalog_id"]}
    pay = reg_cash_ok(reg)   # chip-in and funds need a way to send money too
    bands = {k: {"open": 0, "total": 0} for k in CATALOG_PRICE_BANDS}
    rooms = {k: {"open": 0, "total": 0} for k in CHECK_ROOMS}
    no_price, cant_give, chip_suggest, dear = [], [], None, None
    for r in items:
        left = max(r["qty_wanted"] - committed.get(r["id"], 0), 0)
        if (chip_suggest is None and pay and left and r["qty_wanted"] == 1 and not r["chip_in"]
                and (r["price_nis"] or 0) >= CHIP_SUGGEST_FROM):
            chip_suggest = r  # a big open gift guests could share
        room = rooms[room_of(r["category"])]
        room["total"] += r["qty_wanted"]
        room["open"] += left
        if not r["url"] and not pay:
            cant_give.append(r)
        if dear is None and not pay and left and dear_delivery(r):
            dear = dict(store=r["store"].strip(), fee=dear_delivery(r))
        if not r["price_nis"]:
            no_price.append(r)
            continue
        b = bands[_band_of(r["price_nis"])]
        b["total"] += r["qty_wanted"]
        b["open"] += left
    for key, b in bands.items():
        # the top band can be empty on purpose; the three guest budgets shouldn't be
        b["status"] = ("good" if b["open"] >= CHECK_FEW else "few" if b["open"] else
                       "none" if key != "1500plus" else "quiet")
        b["suggest"] = _check_suggestions(db, have, band=key) if b["status"] in ("few", "none") else []
    for key, rm in rooms.items():
        rm["status"] = "listed" if rm["total"] else "empty"
        rm["suggest"] = _check_suggestions(db, have, room=key) if not rm["total"] else []
    return dict(
        items=len(items), open=sum(b["open"] for b in bands.values()),
        bands=bands, rooms=rooms, no_price=no_price, cant_give=cant_give, pay=pay, chip_suggest=chip_suggest, dear=dear,
        fund_suggest=pay and not any(r["chip_in"] for r in items),
    )


@app.route("/registry/check")
@login_required
def registry_check():
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    return render_template("list_check.html", reg=reg, check=list_check(get_db(), reg))


STARTER_GROUPS_ORDER = ["first_week", "kitchen", "shabbos", "bedbath", "furniture", "appliances", "baby"]
# the baby pack is offered only to a baby / bris registry (first on its starter page), never in a SETUP_PRESETS start
NON_SETUP_GROUPS = ("baby",)


def starter_order(reg):
    """The starter lists offered to this registry, first to last."""
    order = [g_ for g_ in STARTER_GROUPS_ORDER if g_ != "baby"]
    return ["baby"] + order if reg["event_type"] == "baby" else order


@app.route("/registry/items/starter", methods=["GET", "POST"])
@login_required
def items_starter():
    """Grouped starter-pack picker (First Week / Kitchen Basics / Shabbos
    Hosting / Bedding & Bath / Appliances) — replaces the old one-click
    "add all featured" (featured is promotional catalog/home-page placement,
    not a curated starter list; see CHANGELOG_AI.md "Decisions"). GET shows
    a checkbox preview per group with already-added items pre-unchecked and
    labelled; POST adds whichever boxes were checked, at the chosen qty."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    have_catalog_ids = {r["catalog_id"] for r in db.execute(
        "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
        (reg["id"],))}
    if request.method == "POST":
        added = 0
        with ob_db.write_txn(db):
            for key, val in request.form.items():
                if not key.startswith("add_"):
                    continue
                try:
                    cid = int(key[len("add_"):])
                except ValueError:
                    continue
                c = db.execute("SELECT * FROM catalog_items WHERE id=? AND active=1", (cid,)).fetchone()
                if not c or cid in have_catalog_ids:
                    continue
                try:
                    qty = max(1, min(int(request.form.get(f"qty_{cid}", 1)), 99))
                except ValueError:
                    qty = 1
                _insert_registry_item_from_catalog(db, reg["id"], c)
                if qty > 1:
                    db.execute("UPDATE registry_items SET qty_wanted=? WHERE registry_id=? AND catalog_id=?",
                              (qty, reg["id"], cid))
                added += 1
            if added:
                _maybe_track_first_gifts(db, reg["id"], added)
        flash(tf("starter_added", current_lang(), n=added), "ok")
        return redirect(url_for("items_manage") + "#mine")
    groups = starter_groups(db)
    return render_template("items_starter.html", reg=reg, groups=groups,
                           group_order=starter_order(reg), have=have_catalog_ids)


PASTE_LIMIT, PASTE_PER = 20, 600     # pasted lists per account per PASTE_PER seconds
PASTE_NAME_MAX = 200


ADD_MATCHES = 6


@app.route("/registry/add", methods=["GET", "POST"])
@login_required
def quick_add():
    """The one box on the gifts page: a gift's name, a link from any store, or a whole list. GET ?q= gives the matches
    under the box while typing (an HTML fragment, app.js)."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    if request.method == "GET":
        q = (request.args.get("q") or "").strip()[:SEARCH_MAX]
        if request.headers.get("X-Requested-With") != "fetch":   # opened as a page: the language button on a pasted list
            return redirect(url_for("items_manage", q=q or None, _anchor="add-more"))
        return render_template("_add_matches.html", q=q, matches=_add_matches(get_db(), q) if q else [],
                               have={r[0] for r in get_db().execute("SELECT catalog_id FROM registry_items WHERE registry_id=?"
                                                                    " AND archived=0", (reg["id"],))})
    text = ob_match.chat_text(ob_security.plain(request.form.get("text") or "")[:20000]).strip()[:4000]
    link = _SHARE_URL_RE.search(text)
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if link:   # also when a phone's Share button put the product's name before it
        if len(_SHARE_URL_RE.findall(text)) > 1:
            flash(_t("add_one_link", current_lang()), "ok")
        return _lookup_link(link.group(0))
    if len(lines) > 1:
        return _paste_review(text)
    return redirect(url_for("items_manage", q=text[:SEARCH_MAX] or None, _anchor="add-more"))


def _add_matches(db, q):
    """The catalog's best few for what's in the add box, ones a store can't sell now last."""
    clause, params = ob_search.search_clause(q)
    rank, rank_params = ob_search.rank_expr(q)
    out = db.execute("SELECT * FROM catalog_items WHERE active=1" + clause + " ORDER BY " + (rank + ", " if rank else "")
                     + CATALOG_SORTS[""] + " LIMIT ?",
                     params + rank_params + [ADD_MATCHES]).fetchall()
    if len(out) < 3:
        pool = db.execute("SELECT * FROM catalog_items WHERE active=1").fetchall()
        by_id, seen = {r["id"]: r for r in pool}, {r["id"] for r in out}
        out = out + [by_id[i] for i in ob_match.ranked(q, pool, limit=ADD_MATCHES) if i not in seen][:ADD_MATCHES - len(out)]
    return out


@app.route("/registry/items/paste", methods=["POST"])
@login_required
def items_paste():
    """Paste a list (notes app, WhatsApp, spreadsheet): match every line to the catalog and show the review
    page. Nothing is stored here; the review form carries the lines (SPEC_PASTE_LIST.md)."""
    return _paste_review(request.form.get("list") or "")


def _paste_review(text):
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    lang = current_lang()
    back = url_for("items_manage", _anchor="add-more")
    if ob_security.rate_limited(db, "paste", f"u{session.get('uid')}", PASTE_LIMIT, PASTE_PER):
        flash(_t("paste_limited", lang), "err")
        return redirect(back)
    lines = ob_match.parse_lines(text)
    if not lines:
        flash(_t("paste_empty", lang), "err")
        return redirect(back)
    rows = db.execute("SELECT * FROM catalog_items WHERE active=1").fetchall()
    index = ob_match.build_index(rows)
    by_id = {r["id"]: r for r in rows}
    review = []
    for i, ln in enumerate(lines):
        res = ob_match.match(ln["text"], index, lang)
        review.append(dict(
            i=i, text=ln["text"], qty=ln["qty"],
            best=by_id.get(res["best"]["id"]) if res["best"] else None,
            alts=[by_id[a["id"]] for a in res["alternatives"] if a["id"] in by_id]))
    have = {r["catalog_id"] for r in db.execute(
        "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
        (reg["id"],))}
    return render_template("items_paste.html", reg=reg, rows=review, have=have,
                           truncated=len(lines) >= ob_match.MAX_LINES, max_lines=ob_match.MAX_LINES)


@app.route("/registry/items/paste/confirm", methods=["POST"])
@login_required
def items_paste_confirm():
    """Add what the couple confirmed on the review page. Catalog items are read from the database by id
    (a name or price in the form is never used); an own idea is only the pasted text."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    lang = current_lang()
    f_ = request.form
    try:
        n = max(0, min(int(f_.get("n", "0")), ob_match.MAX_LINES))
    except ValueError:
        n = 0
    added = dupes = 0
    with ob_db.write_txn(db):
        have = {r["catalog_id"] for r in db.execute(
            "SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NOT NULL",
            (reg["id"],))}
        for i in range(n):
            choice = f_.get(f"choice_{i}", "")
            text = " ".join((f_.get(f"text_{i}") or "").split())[:PASTE_NAME_MAX]
            try:
                qty = max(1, min(int(f_.get(f"qty_{i}", 1)), ob_match.MAX_QTY))
            except ValueError:
                qty = 1
            if choice.startswith("c:"):
                try:
                    cid = int(choice[2:])
                except ValueError:
                    continue
                c = db.execute("SELECT * FROM catalog_items WHERE id=? AND active=1", (cid,)).fetchone()
                if not c:
                    continue
                if cid in have:
                    dupes += 1
                    continue
                _insert_registry_item_from_catalog(db, reg["id"], c)
                have.add(cid)
                if qty > 1:
                    db.execute("UPDATE registry_items SET qty_wanted=? WHERE registry_id=? AND catalog_id=?",
                               (qty, reg["id"], cid))
                added += 1
            elif choice == "idea" and len(text) >= 2:
                if db.execute("SELECT 1 FROM registry_items WHERE registry_id=? AND archived=0 AND catalog_id IS NULL"
                              " AND name=? AND url=''", (reg["id"], text)).fetchone():
                    dupes += 1
                    continue
                cur = db.execute(
                    "INSERT INTO registry_items (registry_id, name, name_he, category, price_nis, store, url, kind, image)"
                    " VALUES (?,?,?,?,?,?,?,?,?)",
                    (reg["id"], text, text if _HEBREW_RE.search(text) else "", "home", 0, "", "", "idea", ""))
                if qty > 1:
                    db.execute("UPDATE registry_items SET qty_wanted=? WHERE id=?", (qty, cur.lastrowid))
                added += 1
        if added:
            _maybe_track_first_gifts(db, reg["id"], added)
    msg = tf("paste_done", lang, n=added) if added else _t("paste_none_added", lang)
    if dupes:
        msg += " " + tf("paste_dupes", lang, n=dupes)
    flash(msg, "ok" if added else "err")
    return redirect(url_for("items_manage") + "#mine")


def ready_lists(db, reg):
    """[(group, catalog rows)]: the starter lists an empty registry begins with, in this registry's order."""
    ready = starter_groups(db)
    return [(k, ready[k]) for k in starter_order(reg) if ready.get(k)]


def starter_groups(db):
    """{group: [catalog rows]} for every starter group, in STARTER_GROUPS_ORDER (shared by the
    starter picker). An out-of-stock starter item is shown as its
    in-stock stand-in (see `in_stock_stand_in`), so a pack never adds something the store can't sell."""
    return {g: [in_stock_stand_in(db, r) for r in db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND starter_group=? ORDER BY sort", (g,)).fetchall()]
        for g in STARTER_GROUPS_ORDER}


def in_stock_alternative(db, row, starters_ok=True, exclude_ids=()):
    """The available, linked member of `row`'s option group closest in price to it (ties: the cheaper, then
    the lower id), or None. `starters_ok=False` skips starter items; `exclude_ids` skips those catalog ids."""
    if not row["option_group"]:
        return None
    sql = ("SELECT * FROM catalog_items WHERE active=1 AND option_group=? AND id != ? AND url != ''"
           " AND COALESCE(availability, '') != 'unavailable'")
    if not starters_ok:
        sql += " AND COALESCE(starter_group, '') = ''"
    alts = [a for a in db.execute(sql, (row["option_group"], row["id"])).fetchall() if a["id"] not in exclude_ids]
    if not alts:
        return None
    base = row["price_nis"] or 0
    return min(alts, key=lambda a: (abs((a["price_nis"] or 0) - base), a["price_nis"] or 0, a["id"]))


def in_stock_stand_in(db, row):
    """`row` itself, unless it is marked unavailable and its option group has an available, linked member
    that is not itself a starter item (it would be listed and totalled twice): then that member.
    2026-11-25 — KSP had six starter items "not available right now"; when the store restocks, the seed
    flips them back."""
    if (row["availability"] or "") != "unavailable":
        return row
    return in_stock_alternative(db, row, starters_ok=False) or row


# ---------------------------------------------------------------- what a first home needs, and what it costs
SETUP_PRESETS = {  # /checklist?start=<key> -> the starter groups whose lines are ticked
    "minimum": ("first_week",),
    "home": ("first_week", "kitchen", "shabbos", "bedbath"),
    "everything": tuple(g_ for g_ in STARTER_GROUPS_ORDER if g_ not in NON_SETUP_GROUPS),
}


def _moved(ep, anchor=None, **kw):
    """A page that became part of another: its old address leads there for good, in the same language."""
    if request.args.get("lang") in ("en", "he"):
        kw["lang"] = request.args["lang"]
    return redirect(url_for(ep, _anchor=anchor, **kw), 301)


@app.route("/setup-cost")
def setup_cost():
    """What a first apartment costs is on the checklist since 2026-12-26."""
    start = request.args.get("start")
    return _moved("checklist_page", start=start if start in SETUP_PRESETS else "home")


def _setup_ticked_ids(db, cap):
    """Ids of the ACTIVE catalog items ticked on a planning form (ascii-digit `add_<id>` keys
    only), in form order, at most `cap`."""
    wanted = []
    for key in request.form:
        if (key.startswith("add_") and len(key) <= 13 and key[4:].isascii() and key[4:].isdigit()
                and int(key[4:]) not in wanted):  # ≤ 9 digits: fits SQLite's integer, as the item-<id> slugs do
            wanted.append(int(key[4:]))
            if len(wanted) >= 200:  # far more than the page offers; bounds the query below
                break
    if not wanted:
        return []
    ok = {r[0] for r in db.execute(
        "SELECT id FROM catalog_items WHERE active=1 AND id IN (%s)" % ",".join("?" * len(wanted)),
        wanted)}
    return [i for i in wanted if i in ok][:cap]


# ---------------------------------------------------------------- new home checklist (2026-12-11)
# /checklist: one public, printable, tick-off page of product TYPES by room (ob_checklist.LINES).
# Ticks live in the visitor's localStorage only; the form posts the ticked lines' catalog ids to
# /checklist/start, which queues them in session['pending_add'] until there's a registry.
def _checklist_start_item(rows):
    """The catalog row a ticked line adds to the registry: the cheapest available standard-tier item,
    else a starter item, else the middle-priced one."""
    ok = [r for r in rows if (r["availability"] or "") != "unavailable"] or list(rows)
    std = [r for r in ok if r["tier"] == "standard"]
    if std:
        return min(std, key=lambda r: (r["price_nis"] or 0, r["id"]))
    starter = [r for r in ok if r["starter_group"]]
    if starter:
        return starter[0]
    ok = sorted(ok, key=lambda r: (r["price_nis"] or 0, r["id"]))
    return ok[len(ok) // 2]


def checklist_sections(db, lang):
    """Page data for /checklist: [{id, label, collapsed, lines: [{id, name, price, href, link_kind,
    starter, start_id}]}] in ob_checklist.SECTION_ORDER. Lines whose catalog items are all gone are
    dropped (a retired type simply leaves the page)."""
    specs = [sp for sec in ob_checklist.SECTION_ORDER for sp in ob_checklist.LINES[sec]]
    groups = sorted({sp[1] for sp in specs if sp[0] == "g"})
    seeds = sorted({k for sp in specs if sp[0] == "h" for k in sp[2]})
    rows = db.execute(
        "SELECT * FROM catalog_items WHERE active=1 AND (option_group IN (%s) OR seed_key IN (%s))"
        % (",".join("?" * len(groups)), ",".join("?" * len(seeds))), groups + seeds).fetchall()
    by_group, by_seed = {}, {}
    for r in rows:
        if r["option_group"] in groups:
            by_group.setdefault(r["option_group"], []).append(r)
        if r["seed_key"] in seeds:
            by_seed[r["seed_key"]] = r
    cmp = compare_groups(db)
    sections = []
    for sec in ob_checklist.SECTION_ORDER:
        lines = []
        for sp in ob_checklist.LINES[sec]:
            if sp[0] == "g":
                items = by_group.get(sp[1], [])
                if not items:
                    continue
                name = compare_name(sp[1], lang)
                if sp[1] in cmp:
                    href, kind = url_for("compare_group", slug=sp[1]), "compare"
                else:
                    href, kind = url_for("catalog_page", cat=compare_cat(items)), "catalog"
                start = _checklist_start_item(items)
            else:
                items = [by_seed[k] for k in sp[2] if k in by_seed]
                if not items:
                    continue
                name = _t("ckl_" + sp[1], lang)
                if len(sp) > 4 and sp[4][0] == "collection":
                    href, kind = url_for("collection_page", slug=sp[4][1]), "collection"
                else:
                    href, kind = url_for("catalog_page", q=sp[3]), "catalog"
                start = next((by_seed[k] for k in sp[2] if k in by_seed
                              and (by_seed[k]["availability"] or "") != "unavailable"), items[0])
            prices = [r["price_nis"] for r in items if r["price_nis"]]
            lo, hi = (min(prices), max(prices)) if prices else (0, 0)
            price = ("" if not prices else "₪{:,}".format(lo) if lo == hi
                     else "₪{:,}–₪{:,}".format(lo, hi))
            groups_in = {r["starter_group"] for r in items} if sec != "baby" else ()
            lines.append({
                "group": next((g_ for g_ in STARTER_GROUPS_ORDER if g_ in groups_in and g_ not in NON_SETUP_GROUPS), ""),
                "nis": start["price_nis"] or 0,
                "id": ob_checklist.line_id(sp), "name": name, "price": price, "href": href, "kind": kind,
                "start_id": start["id"]})
        if lines:
            sections.append({"id": sec, "label": _t("ck_sec_" + sec, lang), "lines": lines,
                             "collapsed": sec in ob_checklist.COLLAPSED})
    return sections


@app.route("/checklist")
def checklist_page():
    """What a first home needs, by room, and what it comes to: ticks kept in the browser, price ranges from the catalog, each
    linked to its comparison page. `?start=` ticks a starting point (SETUP_PRESETS); app.js does the same in place."""
    sections = checklist_sections(get_db(), current_lang())
    start = request.args.get("start")
    start = start if start in SETUP_PRESETS else ""
    ticked = [ln for s_ in sections for ln in s_["lines"] if start and ln["group"] in SETUP_PRESETS[start]]
    est_rate, est_sym = _estimate_rate()
    return render_template("checklist.html", sections=sections, start=start, presets=SETUP_PRESETS,
                           ticked={ln["id"] for ln in ticked}, sum=sum(ln["nis"] for ln in ticked), est_rate=est_rate, est_sym=est_sym)


@app.route("/checklist/start", methods=["POST"])
def checklist_start():
    """"Turn this into my registry": the ticked lines' catalog ids (`add_<id>` fields, active ids only,
    at most ob_checklist.START_CAP) go onto the couple's list, or into session['pending_add'] until
    they sign up and create one."""
    if rate_limited("checklist_start", limit=20, per=600):
        abort(429)
    if is_spam():
        return redirect(url_for("checklist_page"))
    lang = current_lang()
    db = get_db()
    ids = _setup_ticked_ids(db, ob_checklist.START_CAP)
    if not ids:
        flash(_t("setup_none_selected", lang), "err")
        return redirect(url_for("checklist_page"))
    track("checklist_start")
    return _start_registry_from_ids(db, ids, lang, cap=ob_checklist.START_CAP)


def _start_registry_from_ids(db, ids, lang, qtys=None, cap=50):
    """Shared by /build-my-list/start and /checklist/start: ids straight onto the
    couple's list (no duplicates) when they have a registry, else queued in session['pending_add']
    (cap 50, as items_add; the checklist passes 60) until they sign up and create one. `qtys`
    {id: n} (n > 1) is applied the same way."""
    qtys = {str(i): q for i, q in (qtys or {}).items() if i in ids and isinstance(q, int) and 1 < q < 100}
    reg = user_registry() if current_user() else None
    if reg:
        session["pending_qty"] = qtys
        try:
            with ob_db.write_txn(db):
                added = _apply_pending_add(db, reg["id"], ids)
                if added:
                    _maybe_track_first_gifts(db, reg["id"], added)
        finally:
            session.pop("pending_qty", None)
        flash(tf("starter_added", lang, n=added) if added else _t("setup_nothing_new", lang), "ok")
        return redirect(url_for("items_manage") + "#mine")
    pending = [i for i in (session.get("pending_add") or []) if i not in ids] + ids
    session["pending_add"] = pending[-cap:]
    if qtys:
        session["pending_qty"] = {**(session.get("pending_qty") or {}), **qtys}
    flash(_t("pending_add_signup", lang), "ok")
    return redirect(url_for("registry_new") if current_user() else url_for("signup"))


def _estimate_rate():
    """(shekels per display-currency unit, its symbol) for the '≈ $X' estimate line, or (None, "")."""
    cur = (session.get("cur") or getattr(g, "display_currency", None)
           or ("USD" if "USD" in ob_money.CURRENCIES else "ILS"))
    rate = ob_money.RATES.get(cur) if cur != "ILS" else None
    return rate, (ob_money.CURRENCY_SYMBOLS.get(cur, cur + " ") if rate else "")


# ---------------------------------------------------------------- "Build my list" quiz
quiz_pick = ob_quiz.quiz_pick


@app.route("/build-my-list")
def list_quiz():
    """Six radio questions in one GET form; with any answer in the query string the same page
    renders the draft list below (ob_quiz decides the items). Noindex with args comes from the
    generic 'any non-lang query arg' rule; canonical drops the query."""
    db = get_db()
    answers = ob_quiz.normalise(request.args)
    submitted = any(k in request.args for k in ob_quiz.ANSWER_KEYS)
    ctx = dict(answers=answers, questions=ob_quiz.QUESTIONS, submitted=submitted)
    if submitted:
        built = ob_quiz.quiz_build(db, answers)
        rows, qty = built["rows"], built["qty"]
        total = sum((r["price_nis"] or 0) * qty[r["id"]] for r in rows)
        sig = "|".join(answers[k] for k in ob_quiz.ANSWER_KEYS)
        seen = session.get("quiz_seen") or []
        if sig not in seen:
            track("list_quiz_done")
            session["quiz_seen"] = (seen + [sig])[-10:]
        cats = []
        for r in rows:
            if not cats or cats[-1][0] != r["category"]:
                cats.append((r["category"], []))
            cats[-1][1].append(r)
        rate, sym = _estimate_rate()
        ctx.update(rows=rows, qty=qty, total=total, n_items=len(rows), notes=built["notes"], cats=cats,
                   est_rate=rate, est_sym=sym)
    return render_template("list_quiz.html", **ctx)


@app.route("/build-my-list/start", methods=["POST"])
def list_quiz_start():
    """"Start my registry with these": the ticked quiz items (and their quantities) onto the list."""
    if rate_limited("quiz_start", limit=20, per=600):
        abort(429)
    if is_spam():
        return redirect(url_for("list_quiz"))
    lang = current_lang()
    db = get_db()
    ids = _setup_ticked_ids(db, 50)
    if not ids:
        flash(_t("setup_none_selected", lang), "err")
        # keep their six answers, so the draft comes back instead of an empty quiz
        kept = ob_quiz.normalise({k: request.form.get("a_" + k) for k in ob_quiz.ANSWER_KEYS})
        return redirect(url_for("list_quiz", **kept))
    qtys = {}
    for i in ids:
        raw = request.form.get(f"qty_{i}", "")
        if raw.isascii() and raw.isdigit() and 1 <= int(raw) <= 99:
            qtys[i] = int(raw)
    track("list_quiz_start")
    return _start_registry_from_ids(db, ids, lang, qtys)


@app.route("/registry/items/<int:item_id>/update", methods=["POST"])
@login_required
def items_update(item_id):
    """One gift's quantity / "most wanted", its removal, or the catalog's newer price. The page's script sends the
    same form by fetch and gets JSON back; without it this answers with a redirect, as it always did."""
    reg = user_registry()
    db = get_db()
    item = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=?",
                      (item_id, reg["id"] if reg else -1)).fetchone()
    if not item or (item["archived"] and not request.form.get("delete")):   # removed meanwhile, in another tab
        abort(404)
    lang = current_lang()
    here = url_for("items_manage", _anchor=f"item-{item_id}")
    # same write lock as the guest claim route, so a reservation landing at this
    # moment can't slip past the quantity check or collide with the delete
    with ob_db.write_txn(db):
        if request.form.get("use_catalog_price"):
            # the price is re-read from the catalog here, never taken from the form
            c = _catalog_price_news(db, [item]).get(item_id)
            funded = (item_claim_breakdown(reg["id"]).get(item_id) or _blank_breakdown())["chip_minor"]
            if c and (c["price_nis"] or 0) * 100 < funded:
                flash(tf("chip_price_locked", lang, amount=ob_money.fmt_minor(funded, "ILS", lang)), "err")
            elif c:
                db.execute("UPDATE registry_items SET price_nis=?, price_status=?, price_checked_at=?"
                           " WHERE id=?", (c["price_nis"], c["price_status"], c["price_checked_at"], item_id))
                flash(_t("price_news_done", lang), "ok")
            return redirect(here)
        if request.form.get("delete"):
            has_claims = db.execute("SELECT 1 FROM claims WHERE item_id=? LIMIT 1", (item_id,)).fetchone()
            # kept either way so it can be put back: 1 = its guests' gifts still point at it, 2 = nobody
            # reserved it, deleted for good an hour later (items_manage)
            db.execute("UPDATE registry_items SET archived=?, removed_at=datetime('now') WHERE id=? AND archived=0",
                       (1 if has_claims else 2, item_id))
            held = [c["guest_name"] for c in holds_in_doubt(db, reg) if c["item_id"] == item_id]
            _removed_but_paid(db, item_id)
            note = tf("removed_held" if held else "removed_note", lang, item=pick(item, "name", lang), names=", ".join(dict.fromkeys(held)))
            if wants_json():
                return jsonify(ok=True, removed=True, message=note)
            flash(note if held else _t("item_removed", lang), "ok")
            return redirect(url_for("items_manage", _anchor="mine"))
        try:
            qty = max(1, min(int(request.form.get("qty_wanted", 1)), 99))
        except ValueError:
            qty = 1
        committed = item_claim_counts(reg["id"]).get(item_id, 0)
        refused = (tf("qty_below_committed", lang, n=committed) if qty < committed
                   else _t("chip_qty_locked", lang) if qty > 1 and item["chip_in"] else "")
        if refused:
            if wants_json():   # with what is really stored, so the page can put it back
                return jsonify(ok=False, message=refused, qty=item["qty_wanted"], priority=bool(item["priority"])), 409
            flash(refused, "err")
            return redirect(here)
        priority = 1 if request.form.get("priority") else 0
        db.execute("UPDATE registry_items SET qty_wanted=?, priority=? WHERE id=?", (qty, priority, item_id))
    if wants_json():
        return jsonify(ok=True, message=_t("saved_note", lang), qty=qty, priority=bool(priority))
    flash(_t("item_updated", lang), "ok")
    return redirect(here)


def wants_json():
    """The gifts page's own fetch calls (static/app.js) ask for JSON; every form also works without them."""
    return request.headers.get("X-Requested-With") == "fetch"


def _row_json(db, reg, item, message):
    """JSON for a gift that has just come (back) on the registry, with its ready-made row for the gifts page."""
    count = db.execute("SELECT COUNT(*) FROM registry_items WHERE registry_id=? AND archived=0",
                       (reg["id"],)).fetchone()[0]
    row = render_template("_mine_row.html", m=item, reg=reg, breakdown=item_claim_breakdown(reg["id"]), price_news={},
                          stock_news={})
    return jsonify(ok=True, message=message, id=item["id"], count=count, row=row)


def swap_options(db, reg, item):
    """[(catalog row, price difference in shekels, already on the registry)] : the other models of a registry gift that
    came from the catalog, basic to premium. Models no store can sell now are left out."""
    if not item["catalog_id"]:
        return []
    now = db.execute("SELECT * FROM catalog_items WHERE id=?", (item["catalog_id"],)).fetchone()
    if not now or not now["option_group"]:
        return []
    rows = db.execute("SELECT * FROM catalog_items WHERE active=1 AND option_group=? AND id != ? AND url != ''"
                      " AND COALESCE(availability, '') != 'unavailable'", (now["option_group"], now["id"])).fetchall()
    rows.sort(key=lambda r: (_TIER_RANK.get(r["tier"], 1), r["price_nis"] or 0, r["id"]))
    have = {r[0] for r in db.execute("SELECT catalog_id FROM registry_items WHERE registry_id=? AND archived=0", (reg["id"],))}
    return [(r, (r["price_nis"] or 0) - (item["price_nis"] or 0) if r["price_nis"] and item["price_nis"] else None,
             r["id"] in have) for r in rows]


@app.route("/registry/items/<int:item_id>/swap", methods=["GET", "POST"])
@login_required
def item_swap(item_id):
    """Another model in place of this one: the quantity, "most wanted", the couple's note and its place in the order
    stay. Not once a guest has reserved it or chipped in: their gift is this model."""
    reg = user_registry()
    db = get_db()
    lang = current_lang()

    def _item():
        row = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=? AND archived=0",
                         (item_id, reg["id"] if reg else -1)).fetchone()
        if not row:
            abort(404)
        b = item_claim_breakdown(reg["id"]).get(item_id) or _blank_breakdown()
        return row, bool(b["committed"] or b["chip_count"])

    item, taken = _item()
    if request.method == "POST":
        with ob_db.write_txn(db):
            item, taken = _item()     # again, under the lock: a guest may be reserving it right now
            pick_id = request.form.get("catalog_id") or ""
            new = next((r for r, _d, on in swap_options(db, reg, item) if str(r["id"]) == pick_id and not on), None)
            if new and not taken:
                # a new row, never the old one rewritten: a guest's cancelled reservation keeps naming what it was for
                had = db.execute("SELECT 1 FROM claims WHERE item_id=? LIMIT 1", (item_id,)).fetchone()
                db.execute("UPDATE registry_items SET archived=?, removed_at=datetime('now') WHERE id=?",
                           (1 if had else 2, item_id))
                new_id = _insert_registry_item_from_catalog(db, reg["id"], new)
                chip = 1 if item["chip_in"] and new["price_nis"] and reg_cash_ok(reg) else 0
                db.execute("UPDATE registry_items SET qty_wanted=?, priority=?, position=?, note=?, note_he=?, variant=?,"
                           " chip_in=? WHERE id=?", (item["qty_wanted"], item["priority"], item["position"], item["note"],
                                                     item["note_he"], item["variant"], chip, new_id))
        if new and not taken:
            flash(tf("swap_done", lang, item=pick(new, "name", lang)), "ok")
            if item["variant"]:
                flash(tf("swap_check_variant", lang, want=item["variant"]), "ok")
            return redirect(url_for("items_manage", _anchor=f"item-{new_id}"))
        flash(_t("swap_taken" if taken else "swap_gone", lang), "err")
        return redirect(url_for("item_swap", item_id=item_id))
    return render_template("item_swap.html", reg=reg, item=item, taken=taken, options=swap_options(db, reg, item))


def sold_out_gifts(db, reg):
    """Registry gifts a guest could still pick but the store can't sell now, by our last check: [(row, can it be swapped)].
    A store link the couple put in themselves isn't one we check."""
    breakdown = item_claim_breakdown(reg["id"])
    out = []
    for m in db.execute("SELECT ri.*, c.availability AS now_av FROM registry_items ri LEFT JOIN catalog_items c"
                        " ON c.id = ri.catalog_id AND c.active=1 WHERE ri.registry_id=? AND ri.archived=0 AND ri.catalog_id"
                        " IS NOT NULL ORDER BY ri.priority DESC, ri.id", (reg["id"],)).fetchall():
        if (m["now_av"] or m["availability"]) != "unavailable" or "url" in (m["overrides"] or "").split(","):
            continue
        b = breakdown.get(m["id"]) or _blank_breakdown()
        if gift_status(m, breakdown)["left"] > 0:
            free = not (b["committed"] or b["chip_count"])
            out.append((m, free and any(not on for _r, _d, on in swap_options(db, reg, m))))
    return out


def is_fund(item):
    """Money toward something, made with "Ask for a fund" (`items_fund`), not a gift anyone buys at a store. A gift of
    the couple's own with no link and chip-in turned on is not one: `price_status` is empty only on a fund."""
    return bool(item["chip_in"] and not item["url"] and not item["catalog_id"] and not item["price_status"])


def gifts_left(db, reg):
    """What nobody has given yet, by store: [dict(store, rows=[dict(item, left, cost)], total, free_from)], the store with
    most to buy first and gifts with no store last. `cost` is None without a price; of a gift guests chipped in on,
    only the rest counts. Funds aren't bought, so they are left out."""
    breakdown = item_claim_breakdown(reg["id"])
    stores = {}
    for m in db.execute("SELECT * FROM registry_items WHERE registry_id=? AND archived=0 AND kind != 'cash_need'"
                        + item_order(reg), (reg["id"],)):
        st = gift_status(m, breakdown)
        if st["left"] <= 0 or is_fund(m):
            continue
        cost = (m["price_nis"] or 0) * st["left"]
        if st["chip"] and cost:
            cost = -(-st["chip"]["remaining_minor"] // 100)
        stores.setdefault((m["store"] or "").strip() if m["url"] else "", []).append(
            dict(item=m, left=st["left"], cost=cost or None, chip=st["chip"]))
    out = [dict(store=s, rows=rows, total=sum(r["cost"] or 0 for r in rows), free_from=ob_delivery.free_from(s) if s else None)
           for s, rows in stores.items()]
    out.sort(key=lambda g_: (not g_["store"], -g_["total"], g_["store"]))
    return out


@app.route("/registry/left")
@login_required
def registry_left():
    """The couple's own shopping list: every gift still open, by store, with what it comes to."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    groups = gifts_left(db, reg)
    n_all = sum(1 for m in db.execute("SELECT * FROM registry_items WHERE registry_id=? AND archived=0 AND kind != 'cash_need'",
                                      (reg["id"],)) if not is_fund(m))
    rows = [r for grp in groups for r in grp["rows"]]
    return render_template("left.html", reg=reg, groups=groups, n_left=len(rows), n_all=n_all, bought=bought_rows(db, reg),
                           can_order=bool(_left_orders(db, reg)), ordering=_own_orders(db, reg),
                           total=sum(grp["total"] for grp in groups), unpriced=sum(1 for r in rows if not r["cost"]))


# ---- the couple has us order what's left (2026-12-24, m64)
def _left_orders(db, reg):
    """What's left on the registry that we can order for the couple: gifts_left rows with `order` (what we'd order) and
    `qty` (all that is still open of it), in the same order. Not a gift guests are chipping in on."""
    out = []
    for grp in gifts_left(db, reg) if CONCIERGE_ON else []:
        for r in grp["rows"]:
            what = concierge_ritem(db, r["item"])
            if what is not None:
                out.append(dict(r, order=what, qty=r["left"]))
    return out


def _own_orders(db, reg):
    """The couple's own orders with us that haven't arrived: [dict(name, step, url)], newest first."""
    lang = current_lang()
    out = []
    for r in db.execute("SELECT q.* FROM concierge_requests q JOIN home_records h ON h.id=q.record_id WHERE h.registry_id=?"
                        " AND q.status NOT IN ('delivered', 'cancelled') ORDER BY q.id DESC", (reg["id"],)).fetchall():
        item = _concierge_item_row(db, r)
        store = ((item["store"] if item is not None else "") or "").strip() or _t("the_store", lang)
        out.append(dict(name=_concierge_item_name(r, item, lang), step=tf("conc_track_step_" + r["status"], lang, store=store),
                        url=url_for("concierge_track", token=concierge_track_token(r["id"]))))
    return out


def _being_ordered(db, reg_id):
    """Ids of the registry's gifts we are ordering, or have ordered, for the couple: not to be put back by hand."""
    return {r[0] for r in db.execute("SELECT h.item_id FROM home_records h JOIN concierge_requests q ON q.record_id=h.id"
                                     " WHERE h.registry_id=? AND h.item_id IS NOT NULL", (reg_id,))}


def _own_order_back(db, row):
    """The couple's own order was cancelled: the gift goes back on their registry, unless they took it off themselves
    since. Inside the caller's write transaction."""
    rec = row["record_id"] and db.execute("SELECT * FROM home_records WHERE id=?", (row["record_id"],)).fetchone()
    if not rec:
        return
    db.execute("DELETE FROM home_records WHERE id=?", (rec["id"],))
    item = rec["item_id"] and db.execute("SELECT * FROM registry_items WHERE id=?", (rec["item_id"],)).fetchone()
    if not item:
        return
    if not item["archived"]:   # guests give some of it (or the couple asked for it again): only ours comes back
        db.execute("UPDATE registry_items SET qty_wanted=MIN(99, qty_wanted + ?) WHERE id=?", (rec["qty"], item["id"]))
    elif rec["created_at"] >= (item["removed_at"] or ""):
        _put_back(db, {"id": rec["registry_id"]}, item)


@app.route("/registry/left/order", methods=["GET", "POST"])
@login_required
def left_order():
    """The couple has us order what nobody gave: first which gifts, then the full price and where it goes, as for a guest's
    basket. Sending it takes the gifts off the registry, so no guest gives them too; cancelling puts them back."""
    if not CONCIERGE_ON:
        abort(404)
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    lang = current_lang()
    ids = {int(v) for v in request.form.getlist("item") if re.fullmatch(r"[0-9]{1,12}", v)}
    rows = _left_orders(db, reg)
    chosen = [r for r in rows if r["item"]["id"] in ids]

    def choose(status=200, picked=ids):
        return render_template("left_order.html", reg=reg, rows=rows, picked=picked), status

    if request.method == "GET":
        if not rows:
            return redirect(url_for("registry_left"))
        return choose(picked={r["item"]["id"] for r in rows} if request.args.get("all") else set())
    if request.form.get("back"):
        return choose()
    form_key = sent_key()
    was = _sent_before(db, form_key)
    if was:
        return _basket_done(was)   # the same form sent twice
    gone = len(chosen) < len(ids)   # a guest was quicker, or it can't be ordered any more
    if gone:
        flash(_t("left_order_gone", lang), "err")
    if not chosen:
        if not gone:
            flash(_t("left_order_pick", lang), "err")
        return choose(400) if rows else redirect(url_for("registry_left"))
    caps = dict(guest_name=120, guest_email=200, guest_phone=40, guest_country=80, recipient_name=160, street=160, apt=80,
                city=80, recipient_phone=40, note=CONCIERGE_NOTE_MAX)
    sending = request.form.get("step") == "order"
    if sending:
        form = {k: (request.form.get(k) or "").strip()[:n] for k, n in caps.items()}
    else:
        me = current_user()
        form = dict(guest_name=me["name"] or "", guest_email=me["email"], city=reg["city"] or "",
                    recipient_name=pick(reg, "couple_names", lang) or "")

    def order_page(status=200):
        return render_template("basket_order.html", reg=reg, own=True, lines=[], rest_names=[], form=form,
                               note0=form.get("note", ""), consent=bool(request.form.get("consent")), noindex=True,
                               **_concierge_sum_page(chosen)), status

    if not sending or gone:
        return order_page(409 if gone else 200)
    if is_spam():
        return redirect(url_for("registry_left"))
    if rate_limited("concierge", limit=5, per=600):
        abort(429)
    bad = ("form_error" if not all(form[k] for k in ("guest_name", "recipient_name", "street", "city")) else
           "conc_err_email" if not ob_security.valid_email(form["guest_email"]) else
           "conc_err_need" if _need_by() is None else "conc_err_consent" if not request.form.get("consent") else None)
    if bad:
        flash(_t(bad, lang), "err")
        return order_page(400)
    form["currency"] = _concierge_currency()
    made = []
    with ob_db.write_txn(db):
        _once(db, form_key)
        rows = _left_orders(db, reg)   # read again inside the transaction
        still = [r for r in rows if r["item"]["id"] in ids]
        if [(r["item"]["id"], r["qty"]) for r in still] == [(r["item"]["id"], r["qty"]) for r in chosen]:
            for r, figures in zip(still, _concierge_figures([(r["order"], r["qty"]) for r in still])):
                rec = _take_off(db, reg, r["item"], r["qty"], got_on="")
                made.append(_concierge_insert(db, r["order"], figures, r["qty"], dict(form, note="" if made else form["note"]),
                                              lang, record_id=rec, together=made[0] if made else 0, form_key=form_key))
            if len(made) > 1:
                db.execute("UPDATE concierge_requests SET together=? WHERE id=?", (made[0], made[0]))
    if not made:
        flash(_t("left_order_gone", lang), "err")
        chosen = still
        return order_page(409) if chosen else redirect(url_for("registry_left"))
    if len(made) > 1:
        _concierge_mails_many(db, made[0], None)
    else:
        row = db.execute("SELECT * FROM concierge_requests WHERE id=?", (made[0],)).fetchone()
        _concierge_mails(db, made[0], _concierge_item_row(db, row), None)
    for _ in made:
        track("concierge_request")
    track("concierge_own_order")
    session.pop("conc_rest", None)
    return _order_sent(made[0])


def _take_off(db, reg, item, n, got_on):
    """`n` of a gift, all that is still open of it, leave the registry because the couple gets them: it stays with what
    guests give, or goes off whole. Adds its line for "Receipts and warranties" and returns that line's id."""
    given = item_claim_counts(reg["id"]).get(item["id"], 0)
    if given:
        db.execute("UPDATE registry_items SET qty_wanted=? WHERE id=?", (given, item["id"]))
    else:
        db.execute("UPDATE registry_items SET archived=1, removed_at=datetime('now') WHERE id=?", (item["id"],))
    return db.execute("INSERT INTO home_records (registry_id, item_id, name, store, got_on, qty) VALUES (?,?,?,?,?,?)",
                      (reg["id"], item["id"], item["name"], item["store"] or "", got_on, n)).lastrowid


def bought_rows(db, reg):
    """What "We bought it" took off the registry and can still be put back, newest first: registry rows with `rec_id` and
    `bought` (how many). Not once a warranty or receipt is written on it, nor a gift they removed later for another reason."""
    return db.execute(
        "SELECT i.*, h.id AS rec_id, h.qty AS bought FROM home_records h JOIN registry_items i ON i.id = h.item_id"
        " WHERE h.registry_id=? AND h.claim_id IS NULL AND h.note='' AND h.warranty_until=''"
        " AND NOT EXISTS (SELECT 1 FROM concierge_requests q WHERE q.record_id=h.id)"
        " AND (i.archived=0 OR h.created_at >= i.removed_at) ORDER BY h.id DESC", (reg["id"],)).fetchall()


@app.route("/registry/left/<int:rec_id>/back", methods=["POST"])
@login_required
def bought_back(rec_id):
    """"We bought it" pressed by mistake, or sent back to the store: guests are asked for as many as before."""
    reg = user_registry()
    db = get_db()
    lang = current_lang()
    with ob_db.write_txn(db):
        item = next((r for r in bought_rows(db, reg) if r["rec_id"] == rec_id), None) if reg else None
        if not item:
            abort(404)
        if item["archived"]:
            _put_back(db, reg, item)
        else:      # guests had given some of it: only the rest was bought
            db.execute("UPDATE registry_items SET qty_wanted=MIN(99, qty_wanted + ?) WHERE id=?", (item["bought"], item["id"]))
        db.execute("DELETE FROM home_records WHERE id=?", (rec_id,))
    flash(tf("restored_note", lang, item=pick(item, "name", lang)), "ok")
    return redirect(url_for("registry_left"))


@app.route("/registry/items/<int:item_id>/bought", methods=["POST"])
@login_required
def item_bought(item_id):
    """"We bought it ourselves": what's still open of this gift leaves the registry, so no guest gives it too. What guests
    already gave stays. Kept with the removed gifts, to put back."""
    reg = user_registry()
    db = get_db()
    lang = current_lang()
    with ob_db.write_txn(db):
        item = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=? AND archived=0",
                          (item_id, reg["id"] if reg else -1)).fetchone()
        if not item:
            abort(404)
        given = item_claim_counts(reg["id"]).get(item_id, 0)
        if given >= item["qty_wanted"]:     # a guest was quicker
            flash(tf("left_taken", lang, item=pick(item, "name", lang)), "err")
        else:
            _take_off(db, reg, item, item["qty_wanted"] - given, date.today().isoformat())
            flash(tf("left_done_some" if given else "left_done", lang, item=pick(item, "name", lang), n=given), "ok")
    return redirect(url_for("registry_left"))


def _put_back(db, reg, item):
    """A removed gift back on the registry; its row there now. Inside the caller's write transaction."""
    if not item["archived"]:      # an old tab's "Undo"
        return item
    twin = item["catalog_id"] and db.execute(
        "SELECT * FROM registry_items WHERE registry_id=? AND catalog_id=? AND archived=0 AND id != ?",
        (reg["id"], item["catalog_id"], item["id"])).fetchone()
    if twin:       # added again meanwhile: that one is it
        return twin
    # "We bought it" taken back: its receipt line goes too, unless they wrote something on it. A line from before the
    # gift was removed stays: those they did buy.
    db.execute("DELETE FROM home_records WHERE item_id=? AND note='' AND warranty_until='' AND created_at >= ?",
               (item["id"], item["removed_at"] or ""))
    db.execute("UPDATE registry_items SET archived=0, removed_at=NULL WHERE id=?", (item["id"],))
    return db.execute("SELECT * FROM registry_items WHERE id=?", (item["id"],)).fetchone()


@app.route("/registry/items/<int:item_id>/restore", methods=["POST"])
@login_required
def items_restore(item_id):
    """"Undo" after removing a gift, or "Put it back" from the removed ones."""
    reg = user_registry()
    db = get_db()
    lang = current_lang()
    with ob_db.write_txn(db):
        item = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=?",
                          (item_id, reg["id"] if reg else -1)).fetchone()
        if not item or (item["archived"] and item_id in _being_ordered(db, reg["id"])):   # another registry's, the
            # hour is up, or we're ordering it for them (cancelling the order puts it back)
            if wants_json():
                return jsonify(ok=False, message=_t("restore_gone", lang)), 404
            flash(_t("restore_gone", lang), "err")
            return redirect(url_for("items_manage", _anchor="mine"))
        item = _put_back(db, reg, item)
    if wants_json():
        return _row_json(db, reg, item, tf("restored_note", lang, item=pick(item, "name", lang)))
    flash(tf("restored_note", lang, item=pick(item, "name", lang)), "ok")
    return redirect(url_for("items_manage", _anchor=f"item-{item['id']}"))


@app.route("/registry/items/order", methods=["POST"])
@login_required
def items_order():
    """The couple's own order: `ids` = this registry's gifts, first to last. Ids that aren't theirs are ignored, gifts
    left out go last. `reset` goes back to most wanted first."""
    reg = user_registry()
    if not reg:
        abort(404)
    db = get_db()
    lang = current_lang()
    if request.form.get("reset"):
        with ob_db.write_txn(db):
            db.execute("UPDATE registries SET own_order=0 WHERE id=?", (reg["id"],))
            db.execute("UPDATE registry_items SET position=NULL WHERE registry_id=?", (reg["id"],))
        flash(_t("order_reset_done", lang), "ok")
        return redirect(url_for("items_manage", _anchor="mine"))
    wanted = list(dict.fromkeys(int(x) for x in (request.form.get("ids") or "").split(",")
                                if re.fullmatch(r"[0-9]{1,12}", x)))[:2000]
    with ob_db.write_txn(db):
        ours = {r["id"] for r in db.execute("SELECT id FROM registry_items WHERE registry_id=? AND archived=0",
                                            (reg["id"],))}
        ids = [i for i in wanted if i in ours]
        if ids:
            db.execute("UPDATE registry_items SET position=NULL WHERE registry_id=?", (reg["id"],))
            db.executemany("UPDATE registry_items SET position=? WHERE id=?", [(n, i) for n, i in enumerate(ids, 1)])
            db.execute("UPDATE registries SET own_order=1 WHERE id=?", (reg["id"],))
    if wants_json():
        return jsonify(ok=bool(ids), message=_t("order_saved" if ids else "save_failed", lang)), 200 if ids else 400
    return redirect(url_for("items_manage", _anchor="mine"))


_OVERRIDABLE_FIELDS = ("url", "image", "store", "brand", "name", "price_nis")
# the boxes of the gift's edit page and their labels (see only_changed)
ITEM_NAMES = dict(name="custom_name", name_he="custom_name", brand="item_brand", variant="item_variant", kind="item_kind", url="custom_url",
                  image="custom_image", store="custom_store", price_nis="custom_price", qty_wanted="qty", priority="priority",
                  note="item_note", chip_in="chip_edit_legend")


@app.route("/registry/items/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def item_edit(item_id):
    """Full edit of one registry item (SPEC_V3 "Items management"). Editing a
    field that's normally inherited from the catalog (url/image/store/brand/
    name) records it in `overrides` so a later `refresh-registry-links` never
    clobbers the couple's own edit."""
    reg = user_registry()
    db = get_db()
    item = db.execute("SELECT * FROM registry_items WHERE id=? AND registry_id=?",
                      (item_id, reg["id"] if reg else -1)).fetchone()
    if not item:
        abort(404)
    lang = current_lang()
    committed = item_claim_counts(reg["id"]).get(item_id, 0)
    has_swap = bool(swap_options(db, reg, item))
    chip = _chip_edit_state(reg, item)
    shown = {k: item[k] for k in ITEM_NAMES if k != "chip_in" or chip["can"]}
    shown["priority"] = "on" if item["priority"] else ""
    if "chip_in" in shown:
        shown["chip_in"] = "1" if item["chip_in"] else ""
    f, kept, over = only_changed(request.form, shown)

    def _again():
        # re-show the form with what the couple typed, not the stored values
        typed = dict(item)
        typed.update({k: v for k, v in f.items() if k in typed and k != "id"})
        typed["priority"] = 1 if f.get("priority") else 0
        typed["chip_in"] = 1 if f.get("chip_in") or item["chip_in"] else 0
        return render_template("item_edit.html", reg=reg, item=typed, committed=committed,
                               chip=_chip_edit_state(reg, item), has_swap=has_swap, seen=f["seen"])

    if request.method == "POST":
        name = (f.get("name") or "").strip()[:200]
        if not name:
            flash(_t("form_error", lang), "err")
            return _again()
        url = link_in(f.get("url"))[:500]
        if url and not url.startswith("http"):
            url = "https://" + url
        url_ok = (not url) or valid_http_url(url)
        if url and not url_ok:
            flash(_t("bad_url", lang), "err")
            return _again()
        price = form_price(f.get("price_nis"))
        try:
            qty = max(1, min(int(f.get("qty_wanted", 1)), 99))
        except ValueError:
            qty = 1
        store = (f.get("store") or "").strip()[:120]
        brand = (f.get("brand") or "").strip()[:80]
        image = item["image"] or ""
        if "image" in f and (f.get("image") or "").strip() != image:
            image = clean_image_url(f.get("image"))     # https only; anything else is dropped
        new_vals = dict(name=name, url=url, store=store, brand=brand, price_nis=price, image=image)
        overrides = set(x for x in (item["overrides"] or "").split(",") if x)
        for field in _OVERRIDABLE_FIELDS:
            old = item[field] if field in item.keys() else ""
            if new_vals.get(field, old) != old:
                overrides.add(field)
        with ob_db.write_txn(db):
            committed = item_claim_counts(reg["id"]).get(item_id, 0)
            if qty < committed:
                flash(tf("qty_below_committed", lang, n=committed), "err")
                return _again()
            chip_in = _chip_in_for_save(reg, item, price, qty, bool(f.get("chip_in")), lang)
            if chip_in is None:
                return _again()
            held = _note_change(db, reg, item, dict(new_vals, variant=(f.get("variant") or "").strip()[:120]))
            db.execute(
                "UPDATE registry_items SET name=?, name_he=?, brand=?, price_nis=?, url=?, store=?,"
                " qty_wanted=?, priority=?, note=?, note_he=?, variant=?,"
                " kind=?, overrides=?, chip_in=?, image=? WHERE id=?",
                (name, (f.get("name_he") or "").strip()[:200], brand, price, url, store, qty,
                 1 if f.get("priority") else 0, (f.get("note") or "").strip()[:1000],
                 # note_he left the form (the note is private); keep whatever an older form saved
                 ((f.get("note_he") if "note_he" in f else item["note_he"]) or "").strip()[:1000],
                 (f.get("variant") or "").strip()[:120],
                 f.get("kind") if f.get("kind") in ("product", "idea", "cash_need") else item["kind"],
                 ",".join(sorted(overrides)), chip_in, image, item_id))
        flash(_t("item_updated", lang) + ("" if not held else ". " + tf("edit_held", lang, names=", ".join(held))), "ok")
        _flash_both(kept, over, ITEM_NAMES, lang)
        return redirect(url_for("items_manage", _anchor=f"item-{item_id}"))
    return render_template("item_edit.html", reg=reg, item=item, committed=committed, chip=chip, has_swap=has_swap, seen=seen_marks(shown))


def _chip_edit_state(reg, item):
    """What the item edit page shows for the "let guests chip in" box: can it be ticked, why not,
    and whether guests already chipped in (then it stays on)."""
    br = item_claim_breakdown(reg["id"]).get(item["id"]) or _blank_breakdown()
    reason = ""
    if br["chip_count"]:
        reason = "locked"
    elif not reg_cash_ok(reg):
        reason = "paylink"
    elif not int(item["price_nis"] or 0) > 0:
        reason = "price"
    elif item["qty_wanted"] != 1:
        reason = "qty"
    return dict(can=not reason, reason=reason, count=br["chip_count"], funded_minor=br["chip_minor"])


def _chip_in_for_save(reg, item, price, qty, want, lang):
    """The chip_in value to store when the couple saves the item form (inside the write txn, so a
    contribution landing now is counted), or None after flashing why the save is refused: chip-in
    needs a way to send money, a price and a quantity of 1; it can't be switched off, nor the price
    dropped below what's given, nor the quantity raised, while guests have chipped in."""
    br = item_claim_breakdown(reg["id"]).get(item["id"]) or _blank_breakdown()
    if br["chip_count"]:
        if qty != 1:
            flash(_t("chip_qty_locked", lang), "err")
            return None
        if price * 100 < br["chip_minor"]:
            flash(tf("chip_price_locked", lang, amount=ob_money.fmt_minor(br["chip_minor"], "ILS", lang)), "err")
            return None
        return 1
    if not want:
        return 0
    if not reg_cash_ok(reg) or price <= 0 or qty != 1:
        flash(_t("chip_cant", lang), "err")
        return None
    return 1


def _mark_came_with(db, reg, gifts):
    """`came_with` on the first of the gifts someone gave together that wait for "It arrived", so one press does them all."""
    keys, sets = gave_together(db, reg["id"]), {}
    for gft in gifts:
        gft["came_with"] = []
        if gft["id"] in keys and _can_arrive_with(gft["status"], gft["order"]):
            sets.setdefault((keys[gft["id"]], gft["status"]), []).append(gft)
    for first, *rest in sets.values():
        first["came_with"] = rest


def _can_arrive_with(status, order_status):
    """Can this gift be marked as arrived along with others? Not one we were asked to order and haven't yet: marking it closes
    the order and deletes the address."""
    return status in ("reported", "reserved") and order_status not in CONCIERGE_UNPAID + ("paid",)


def _arrived_with(db, c, ids):
    """Of the claims `ids`, the rows that came together with `c` and can be marked as arrived with it."""
    keys = gave_together(db, c["registry_id"])
    if not ids or c["id"] not in keys:
        return []
    out = []
    for r in db.execute("SELECT * FROM claims WHERE registry_id=? AND id != ? ORDER BY id", (c["registry_id"], c["id"])):
        if r["id"] in ids and keys.get(r["id"]) == keys[c["id"]] and not hold_over(r):
            order = concierge_of_claim(db, r["id"])
            if _can_arrive_with(r["status"], order["status"] if order is not None else ""):
                out.append(r)
    return out


def _owned_claim(claim_id):
    reg = user_registry()
    return get_db().execute("SELECT * FROM claims WHERE id=? AND registry_id=?",
                            (claim_id, reg["id"] if reg else -1)).fetchone()


@app.route("/claim/<int:claim_id>/confirm", methods=["POST"])
@login_required
def claim_confirm(claim_id):
    """"It arrived", for one gift, or with `with` for the ones that came together with it (one email to the guest)."""
    db = get_db()
    with ob_db.write_txn(db):
        c = _owned_claim(claim_id)
        if not c:
            abort(404)
        # 'expired' too: the gift can still arrive after the hold lapsed (guests can report late)
        came = [c] if c["status"] in ("reported", "reserved", "expired") else []   # (marked already, on the other one's phone)
        came += _arrived_with(db, c, {_row_id(x) for x in request.form.getlist("with")})
        if came:
            now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
            for one in came:
                db.execute("UPDATE claims SET status='received', confirmed_at=? WHERE id=?", (now, one["id"]))
                _log_claim_event(db, one["id"], "received", "owner", "late" if one["status"] == "expired" else "")
                track("receipt_confirmed")
            told = notify_guest(db, came[0], "mail_guest_received", more=len(came) - 1)
            order = concierge_of_claim(db, came[0]["id"])
            if order is not None and order["status"] in CONCIERGE_UNPAID:
                _concierge_log(db, order["id"], "registry", "The couple marked the gift as arrived, though it isn't paid for")
                _tell_operator("Concierge #%d: marked as arrived" % order["id"],
                               ("The couple marked #%d as arrived, and we haven't ordered it. %s says they paid us for it: see if"
                                " it came in, and write to both before you order.\n\n%s" if order["paid_said"] else
                                "The couple marked #%d as arrived, but it hasn't been paid for here. %s may have bought it"
                                " themselves: ask before you send or chase a payment link.\n\n%s") % (
                                   order["id"], order["guest_name"], ext_url("admin_concierge_detail", req_id=order["id"])),
                               reply_to=order["guest_email"])
            for one in came:
                _concierge_claim_received(db, one["id"])
            lang = current_lang()
            flash(tf("claim_confirmed_many" + ("_told" if told else ""), lang, n=len(came), name=c["guest_name"]) if len(came) > 1
                  else tf("claim_confirmed_told", lang, name=c["guest_name"]) if told
                  else _t("claim_confirmed_ok", lang), "ok")
    return redirect(url_for("dashboard", _anchor=f"claim-{claim_id}"))


def can_unconfirm(claim, order):
    """Can the couple take "It arrived" back? Until they mark the guest as thanked. Not a gift we ordered:
    confirming it closed that order and removed its address. (One nobody has paid us for is still open.)"""
    return (claim["status"] == "received" and not claim["thanked"]
            and (order is None or order["status"] in CONCIERGE_UNPAID))


def _unconfirmed_note(status, until, page, lang):
    """What the guest should do now: nothing when they had said it's on its way. Otherwise say so if they bought it, or
    not buy it any more when someone else has it."""
    if status == "reported":
        return _t("mail_guest_unconfirmed_reported", lang)
    held = (_t("mail_guest_unconfirmed_gone", lang) if status == "expired"
            else _t("mail_guest_unconfirmed_held", lang).format(date=format_date(until[:10], lang)) if until else "")
    return held + _t("mail_guest_unconfirmed_page", lang).format(page=page)


@app.route("/claim/<int:claim_id>/not-arrived", methods=["POST"])
@login_required
def claim_unconfirm(claim_id):
    """The couple pressed "It arrived" by mistake: the gift goes back to what it was, on its way or reserved. The
    guest was told it arrived, so they hear that it hasn't."""
    if rate_limited("claim_unconfirm", limit=10, per=3600):
        abort(429)
    db = get_db()
    lang = current_lang()
    with ob_db.write_txn(db):
        c = _owned_claim(claim_id)
        if not c:
            abort(404)
        order = concierge_of_claim(db, claim_id)
        if can_unconfirm(c, order):
            # a general cash gift is recorded as sent from the start and has no reported_at
            status, until = "reported", c["expires_at"]
            if c["item_id"] and not c["reported_at"]:
                # its hold may have run out while it was marked as received (rows from before v3 have no end date)
                status, until = _back_to_hold(db, c) if until else ("reserved", None)
            db.execute("UPDATE claims SET status=?, expires_at=?, confirmed_at=NULL WHERE id=?",
                       (status, until, claim_id))
            _log_claim_event(db, claim_id, "unconfirmed", "owner")
            told = notify_guest(db, c, "mail_guest_unconfirmed", lambda lg, page: (
                _unconfirmed_note(status, until, page, lg) if order is None
                else _t("mail_guest_unconfirmed_order", lg).format(page=page)))
            flash(tf("claim_unconfirmed_told", lang, name=c["guest_name"]) if told
                  else _t("claim_unconfirmed_ok", lang), "ok")
    return redirect(url_for("dashboard", _anchor=f"claim-{claim_id}"))


@app.route("/claim/<int:claim_id>/release", methods=["POST"])
@app.route("/claim/<int:claim_id>/cancel", methods=["POST"])
@login_required
def claim_cancel(claim_id):
    """Owner cancels/frees a claim (guest changed their mind / never bought it).
    /release is kept as an alias to this same handler. An order the guest asked us for is cancelled with it, or, once
    it's paid for (or the guest says it is), keeps the reservation."""
    db = get_db()
    with ob_db.write_txn(db):
        c = _owned_claim(claim_id)
        if not c:
            abort(404)
        order = concierge_of_claim(db, claim_id)
        # only open claims — a stale form (second tab) must never undo a received gift
        if c["status"] in ("reserved", "reported") and order is not None and paid_or_says(order):
            flash(tf("claim_order_said", current_lang(), name=order["guest_name"]) if order["status"] in CONCIERGE_UNPAID
                  else _t("claim_order_paid", current_lang()), "err")
        elif c["status"] in ("reserved", "reported") and order is not None and order["status"] != "cancelled":
            _concierge_couple_off(db, c, order)
            flash(tf("claim_order_off", current_lang(), name=c["guest_name"]), "ok")
        elif c["status"] in ("reserved", "reported"):
            _cancel_claim_row(db, claim_id, "owner")
            told = _tell_released(db, [c])
            lang = current_lang()
            item = db.execute("SELECT archived FROM registry_items WHERE id=?", (c["item_id"],)).fetchone()
            flash(tf("claim_released_told", lang, name=c["guest_name"]) if told
                  else _t("claim_released_off" if item is None or item["archived"] else "claim_released_ok", lang), "ok")
            if not told and c["status"] == "reserved" and c["expires_at"] and not hold_over(c):   # (not one the couple wrote down: gift_told)
                flash(tf("address_changed_noemail", lang, names=c["guest_name"]), "ok")
    return redirect(url_for("dashboard", _anchor=f"claim-{claim_id}"))


def gave_together(db, reg_id):
    """{claim id: key} for the gifts on a registry that came together, from one basket or in one order placed through us. They
    get one thank-you note."""
    out = {r["claim_id"]: "o%d" % r["together"] for r in db.execute(
        "SELECT claim_id, together FROM concierge_requests WHERE registry_id=? AND claim_id IS NOT NULL AND together != 0", (reg_id,))}
    out.update({r["id"]: "b%d" % r["group_id"] for r in db.execute(
        "SELECT id, group_id FROM claims WHERE registry_id=? AND group_id IS NOT NULL", (reg_id,))})
    out.update({r["id"]: "w%d" % r["given_with"] for r in db.execute(   # a basket with gifts of both kinds
        "SELECT id, given_with FROM claims WHERE registry_id=? AND given_with IS NOT NULL", (reg_id,))})
    return out


def notes_to_write(db, reg_id):
    """How many thank-you notes are waiting to be written: as many as the thank-you page shows."""
    keys = gave_together(db, reg_id)
    ids = [r["id"] for r in db.execute("SELECT id FROM claims WHERE registry_id=? AND status IN ('reported', 'received') AND thanked=0", (reg_id,))]
    return (len({keys.get(i, i) for i in ids})
            + db.execute("SELECT COUNT(*) FROM outside_gifts WHERE registry_id=? AND thanked=0", (reg_id,)).fetchone()[0])


def _thanked_with(db, c, ids=()):
    """Ids of the gifts that go along with `c` when it's marked, taken back or its note is changed: of those that came together
    with it and stand as it does, the ones the form names (`ids`) and the ones with the same note."""
    keys = gave_together(db, c["registry_id"])
    if c["id"] not in keys:
        return []
    return [r["id"] for r in db.execute(
        "SELECT id, thanks_note FROM claims WHERE registry_id=? AND id != ? AND thanked=? AND status IN ('reported', 'received')",
        (c["registry_id"], c["id"], c["thanked"])) if keys.get(r["id"]) == keys[c["id"]]
        and (r["id"] in ids or (c["thanked"] and c["thanks_note"] and r["thanks_note"] == c["thanks_note"]))]


@app.route("/claim/<int:claim_id>/thanked", methods=["POST"])
@login_required
def claim_thanked(claim_id):
    """Mark a gift as thanked for, with the note for the guest's page or without one; `do=undo` takes it back. The buttons say
    which: the page may be open on both their phones, and the second press isn't a change of mind."""
    db, lang, note = get_db(), current_lang(), ""
    undo = request.form.get("do") == "undo"
    if request.form.get("send"):
        note = (request.form.get("note") or "").strip()[:THANKS_NOTE_MAX]
    with ob_db.write_txn(db):
        c = _owned_claim(claim_id)
        if not c:
            abort(404)
        done = bool(c["thanked"]) == undo and (undo or c["status"] in ("reported", "received"))
        rest = _thanked_with(db, c, {_row_id(x) for x in request.form.getlist("with")}) if done else []
        for i in [claim_id] + rest if done else []:
            if undo:   # off the guest's page too, where it's only shown while `thanked` is on. The words stay for the next try
                db.execute("UPDATE claims SET thanked=0 WHERE id=?", (i,))
            else:
                db.execute("UPDATE claims SET thanked=1, thanks_note=? WHERE id=?", (note, i))
    if done and undo and c["thanks_note"]:
        flash(tf("thanks_note_off", lang, name=c["guest_name"]), "ok")
    elif done and note:
        mailed = (ob_mail.configured() and c["guest_email"]
                  and not ob_security.rate_limited(db, "thanks_mail", str(claim_id), 3, 3600)
                  and notify_guest(db, c, "mail_thanked", note=lambda lang, page: page, more=len(rest)))
        flash(tf("thanks_put_mailed" if mailed else "thanks_put_done", lang, name=c["guest_name"]), "ok")
    elif note and c["thanked"] and note != c["thanks_note"]:
        flash(tf("thanks_already", lang, name=c["guest_name"]), "err")
    if request.form.get("back") == "thanks":
        return redirect(url_for("dashboard_thanks", _anchor=f"thanks-{claim_id}"))
    return redirect(url_for("dashboard", _anchor=f"claim-{claim_id}"))


@app.route("/claim/<int:claim_id>/note", methods=["POST"])
@login_required
def claim_note(claim_id):
    """Correct a thank-you note that's already on the guest's page. No second email: they have the link."""
    db = get_db()
    lang = current_lang()
    with ob_db.write_txn(db):
        c = _owned_claim(claim_id)
        if not c or not c["thanked"] or not c["thanks_note"]:
            abort(404)
        note = (request.form.get("note") or "").strip()[:THANKS_NOTE_MAX]
        for i in [claim_id] + _thanked_with(db, c) if note else []:
            db.execute("UPDATE claims SET thanks_note=? WHERE id=?", (note, i))
    flash(tf("thanks_note_saved", lang, name=c["guest_name"]) if note else _t("form_error", lang), "ok" if note else "err")
    return redirect(url_for("dashboard_thanks", _anchor=f"thanks-{claim_id}"))


THANKS_NOTE_MAX = 2000
# words that stay capitalised mid-sentence in an English note
_KEEP_CAPS = ("Shabbos", "Kiddush", "Havdalah", "Pesach", "Chanukah", "Sukkos", "Shavuos", "Yom Tov", "Seder",
              "Netilas", "Challah")


def _said_name(name):
    """A gift the way people say it: "Wall shelf — 60×20 cm, solid oak (IKEA)" is "Wall shelf"."""
    return re.sub(r"\s*\([^()]*\)\s*$", "", (name or "").split(" — ")[0]).strip() or (name or "")


def _thank_item(gift, lang):
    """What a thank-you note thanks a chip-in guest for: "chipping in toward the fridge"."""
    name = _said_name(pick(gift, "item_name", lang))
    if lang == "en":
        keep = name[1:2].isupper() or name.startswith(_KEEP_CAPS)
        name = "the " + (name if keep else name[:1].lower() + name[1:])
    return tf("dash_thank_item_chip", lang, item=name)


def _thanked_for(gift, lang):
    """A gift inside the sentence that thanks for it: "the electric kettle"."""
    name = pick(gift, "item_name", lang) or ""
    if gift["kind"] != "outside":   # (that one's in the couple's own words)
        name = _said_name(name)
    if gift["kind"] == "cash" or not name:
        return _t("dash_thank_item_cash", lang)
    if gift["kind"] == "chip":
        return _thank_item(gift, lang)
    if lang == "he":
        return name
    if gift["kind"] == "outside" and re.match(r"(a|an|the|your|our|some)\s", name, re.I):
        return name[:1].lower() + name[1:]
    # keep "KitchenAid" / "LED" / "Shabbos" as written
    keep = name[1:2].isupper() or name.startswith(_KEEP_CAPS)
    return "the " + (name if keep else name[:1].lower() + name[1:])


THANKS_NAMES = 4   # more gifts than this in one note are "all the gifts"


def _thanks_note(reg, gift, lang):
    """A thank-you note already started for one gift, or for all that came with it, in `lang`: {subject, body}. The couple edits
    it, then puts it on the guest's own gift page or sends it themselves (copy / WhatsApp / their own mail app)."""
    items = list(dict.fromkeys(_thanked_for(x, lang) for x in sorted(gift.get("all") or [gift], key=lambda x: x["kind"] == "cash")))
    item = _join_names(items, lang) if len(items) <= THANKS_NAMES else _t("dash_thank_item_all", lang)
    who = _givers_text(gift["givers"], lang) if gift.get("givers") else gift["guest_name"] or ""
    if lang == "en" and who[:4].lower() == "the " and len(who) > 4:
        who = who[4:]  # "Dear Friedman family", not "Dear The Friedman family"
    return dict(subject=tf("dash_thank_mail_subj", lang, item=item),
                body=tf("dash_thank_mail_body", lang, name=who, item=item,
                        couple=pick(reg, "couple_names", lang) or ""))


def _thanks_gifts(db, reg):
    """The gifts on the thank-you page that came through the registry. What came together, and is or isn't thanked for with the
    same note, is one entry: the first gift, with all of them in `all`."""
    ui, givers, keys, out = current_lang(), registry_givers(db, reg["id"]), gave_together(db, reg["id"]), {}
    for row in db.execute(
            "SELECT c.*, ri.name AS item_name, ri.name_he AS item_name_he FROM claims c"
            " LEFT JOIN registry_items ri ON ri.id = c.item_id"
            " WHERE c.registry_id=? AND c.status IN ('reported', 'received') ORDER BY c.id", (reg["id"],)):
        gft = dict(row, anchor=str(row["id"]), toggle_url=url_for("claim_thanked", claim_id=row["id"]))
        gft["amount_label"] = (ob_money.fmt_minor(gft["amount_minor"], gft["currency"] or "ILS", ui)
                               if gft["amount_minor"] is not None and gft["kind"] == "cash" else "")
        gft["givers"] = givers.get(row["id"]) or []
        gft["from"] = _givers_text(gft["givers"], ui) if gft["givers"] else gft["guest_name"]
        if gft["kind"] == "chip":
            gft["chip_label"] = chip_label(gft["amount_minor"], gft["item_name"], gft["item_name_he"], ui)
        out.setdefault((keys.get(row["id"], row["id"]), row["thanked"], row["thanked"] and row["thanks_note"]), []).append(gft)
    told = lambda gifts, field: list(dict.fromkeys(x[field] for x in gifts if x[field]))  # noqa: E731
    return [dict(gifts[0], all=gifts, message="\n".join(told(gifts, "message")), report_note="\n".join(told(gifts, "report_note")),
                 thanks_note=(told(gifts, "thanks_note") or [""])[0],
                 status="received" if all(x["status"] == "received" for x in gifts) else "reported") for gifts in out.values()]


@app.route("/dashboard/thanks")
@login_required
def dashboard_thanks():
    """Thank-you studio: everyone who reported or delivered a gift — and the gifts the couple noted
    from outside the list — with their message and a note already started in their language."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("dashboard"))
    ui = current_lang()
    db = get_db()
    gifts = _thanks_gifts(db, reg)
    for row in db.execute("SELECT * FROM outside_gifts WHERE registry_id=?", (reg["id"],)):
        gifts.append(dict(row, **{"from": row["giver_name"]}, kind="outside", status="outside", guest_name=row["giver_name"],
                          guest_email=row["email"], item_name=row["gift"], item_name_he=None, report_note="",
                          qty=1, amount_label="", anchor=f"o{row['id']}",
                          toggle_url=url_for("outside_thanked", gift_id=row["id"])))
    for gft in gifts:
        gft["note_lang"] = gft["lang"] if gft["lang"] in ("en", "he") else ui
        gft["notes"] = {lang: _thanks_note(reg, gft, lang) for lang in ("en", "he")}
        if gft.get("thanks_note") and not gft["thanked"]:   # taken back with "Undo": go on from what they wrote
            gft["note_lang"] = "he" if _HEBREW.search(gft["thanks_note"]) else "en"
            gft["notes"][gft["note_lang"]]["body"] = gft["thanks_note"]
    gifts.sort(key=lambda gft: (gft["created_at"] or "", gft["anchor"]), reverse=True)
    brachos = db.execute("SELECT * FROM brachos WHERE registry_id=? ORDER BY created_at DESC, id DESC",
                         (reg["id"],)).fetchall()
    return render_template("thanks.html", reg=reg, outside_max=OUTSIDE_MAX, brachos=brachos, can_email=ob_mail.configured(),
                           note_max=THANKS_NOTE_MAX,
                           to_thank=[g for g in gifts if not g["thanked"]],
                           thanked=[g for g in gifts if g["thanked"]])


# gifts from outside the list: noted by the couple, seen only on their thank-you page and keepsake
OUTSIDE_MAX = 600         # per registry: a big wedding's envelopes, with room to spare
OUTSIDE_PASTE_MAX = 200   # lines per paste
_HEBREW = re.compile("[א-ת]")
_OUTSIDE_SEPS = ("\t", " — ", " – ", " - ", ",", "،")


def _outside_split(line):
    """'Cohen family - salad bowl' -> ('Cohen family', 'salad bowl'); a bare name -> (name, '')."""
    for sep in _OUTSIDE_SEPS:
        if sep in line:
            name, gift = line.split(sep, 1)
            return name.strip(), gift.strip()
    return line.strip(), ""


def _owned_outside(gift_id):
    reg = user_registry()
    row = get_db().execute("SELECT * FROM outside_gifts WHERE id=?", (gift_id,)).fetchone()
    if not reg or not row or row["registry_id"] != reg["id"]:
        abort(404)
    return row


@app.route("/dashboard/thanks/outside", methods=["POST"])
@login_required
def outside_add():
    """One gift from the form, or a pasted list (one 'name - gift' per line)."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("dashboard"))
    ui = current_lang()
    if rate_limited("outside_add", limit=60, per=600):
        abort(429)
    db = get_db()
    room = OUTSIDE_MAX - db.execute("SELECT COUNT(*) FROM outside_gifts WHERE registry_id=?",
                                    (reg["id"],)).fetchone()[0]
    f = request.form
    if "lines" in f:
        rows = [_outside_split(ln) for ln in f.get("lines", "").splitlines() if ln.strip()]
        rows = [(n[:80], gft[:120]) for n, gft in rows if n]
        if not rows:
            flash(_t("outside_err_paste", ui), "err")
            return redirect(url_for("dashboard_thanks", _anchor="outside-add"))
        cut = len(rows) > min(OUTSIDE_PASTE_MAX, room)
        rows = rows[:max(0, min(OUTSIDE_PASTE_MAX, room))]
        if not rows:
            flash(tf("outside_err_full", ui, n=OUTSIDE_MAX), "err")
            return redirect(url_for("dashboard_thanks"))
        with ob_db.write_txn(db):
            for n, gft in rows:  # a line written in Hebrew starts its note in Hebrew, and vice versa
                note_lang = "he" if _HEBREW.search(n + gft) else "en" if re.search(r"[A-Za-z]", n + gft) else ui
                db.execute("INSERT INTO outside_gifts (registry_id, giver_name, gift, lang, created_by)"
                           " VALUES (?,?,?,?,?)", (reg["id"], n, gft, note_lang, session["uid"]))
        flash(tf("outside_added_n", ui, n=len(rows)) + (" " + tf("outside_paste_cut", ui, n=len(rows)) if cut else ""),
              "ok")
        return redirect(url_for("dashboard_thanks"))
    name = (f.get("giver_name") or "").strip()[:80]
    email = (f.get("email") or "").strip()
    lang = f.get("lang") if f.get("lang") in ("en", "he") else ui
    if not name:
        flash(_t("outside_err_name", ui), "err")
        return redirect(url_for("dashboard_thanks", _anchor="outside-add"))
    if email and not ob_security.valid_email(email):
        flash(_t("outside_err_email", ui), "err")
        return redirect(url_for("dashboard_thanks", _anchor="outside-add"))
    if room <= 0:
        flash(tf("outside_err_full", ui, n=OUTSIDE_MAX), "err")
        return redirect(url_for("dashboard_thanks"))
    cur = db.execute(
        "INSERT INTO outside_gifts (registry_id, giver_name, gift, message, email, lang, created_by)"
        " VALUES (?,?,?,?,?,?,?)", (reg["id"], name, (f.get("gift") or "").strip()[:120],
                                    (f.get("message") or "").strip()[:1000], email, lang, session["uid"]))
    flash(tf("outside_added", ui, name=name), "ok")
    return redirect(url_for("dashboard_thanks", _anchor=f"thanks-o{cur.lastrowid}"))


@app.route("/dashboard/thanks/outside/<int:gift_id>/thanked", methods=["POST"])
@login_required
def outside_thanked(gift_id):
    _owned_outside(gift_id)
    get_db().execute("UPDATE outside_gifts SET thanked=? WHERE id=?", (0 if request.form.get("do") == "undo" else 1, gift_id))
    return redirect(url_for("dashboard_thanks", _anchor=f"thanks-o{gift_id}"))


@app.route("/dashboard/brachos/<int:bracha_id>/delete", methods=["POST"])
@login_required
def bracha_delete(bracha_id):
    reg = user_registry()
    row = get_db().execute("SELECT registry_id FROM brachos WHERE id=?", (bracha_id,)).fetchone()
    if not reg or not row or row["registry_id"] != reg["id"]:
        abort(404)
    get_db().execute("DELETE FROM brachos WHERE id=?", (bracha_id,))
    flash(_t("brachos_removed", current_lang()), "ok")
    return redirect(url_for("dashboard_thanks", _anchor="brachos"))


@app.route("/dashboard/thanks/outside/<int:gift_id>/delete", methods=["POST"])
@login_required
def outside_delete(gift_id):
    _owned_outside(gift_id)
    get_db().execute("DELETE FROM outside_gifts WHERE id=?", (gift_id,))
    flash(_t("outside_removed", current_lang()), "ok")
    return redirect(url_for("dashboard_thanks"))


@app.route("/dashboard/keepsake")
@login_required
def dashboard_keepsake():
    """Every message guests left with their gifts, set as a printable keepsake."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("dashboard"))
    givers = registry_givers(get_db(), reg["id"])
    notes = get_db().execute(
        "SELECT c.id, c.guest_name, c.message, c.kind, c.created_at, ri.name AS item_name, ri.name_he AS item_name_he"
        " FROM claims c LEFT JOIN registry_items ri ON ri.id = c.item_id"
        " WHERE c.registry_id=? AND c.status IN ('reserved', 'reported', 'received') AND TRIM(c.message) != ''"
        " UNION ALL SELECT 0, giver_name, message, 'outside', created_at, gift, NULL FROM outside_gifts"
        " WHERE registry_id=? AND TRIM(message) != ''"
        " UNION ALL SELECT 0, guest_name, message, 'bracha', created_at, NULL, NULL FROM brachos WHERE registry_id=?"
        " ORDER BY 5", (reg["id"], reg["id"], reg["id"])).fetchall()
    notes = [dict(n, givers=_givers_text(givers[n["id"]], current_lang()) if givers.get(n["id"]) else n["guest_name"]) for n in notes]
    return render_template("keepsake.html", reg=reg, notes=notes)


# ---------------------------------------------------------------- receipts and warranties (2026-12-24)
HOME_RECORDS_MAX = 400
WARRANTY_SOON_DAYS = 30


def _iso_day(text):
    """An ISO date from a form, or "" when empty or not a date in a sensible year."""
    try:
        day = date.fromisoformat((text or "").strip()[:10])
    except ValueError:
        return ""
    return day.isoformat() if 2000 <= day.year <= 2100 else ""


def home_rows(db, reg, lang):
    """What has come into the home, newest first: gifts the couple marked as arrived (from the registry), what they
    bought themselves and what they wrote down. {claim_id, id, name, giver, store, got_on, warranty_until, note, said, category, name_en,
    side, tevila}."""
    rows = []
    for r in db.execute(
            "SELECT c.id AS claim_id, c.guest_name AS giver, c.qty, c.report_note AS said, i.name, i.name_he, i.store,"
            " substr(COALESCE(c.confirmed_at, c.reported_at, c.created_at), 1, 10) AS arrived,"
            " h.id, h.got_on, h.warranty_until, h.note, i.category, i.name AS name_en, COALESCE(h.side, '') AS side,"
            " COALESCE(h.tevila, '') AS tevila"
            " FROM claims c JOIN registry_items i ON i.id = c.item_id LEFT JOIN home_records h ON h.claim_id = c.id"
            " WHERE c.registry_id=? AND c.status='received' AND c.kind NOT IN ('cash', 'chip')", (reg["id"],)):
        rows.append(dict(r, name=pick(r, "name", lang) + (f" ×{r['qty']}" if (r["qty"] or 1) > 1 else ""),
                         got_on=r["got_on"] or r["arrived"], warranty_until=r["warranty_until"] or "", note=r["note"] or ""))
    for r in db.execute("SELECT h.*, i.name_he, i.category, i.name AS name_en FROM home_records h LEFT JOIN registry_items i ON i.id = h.item_id"
                        " WHERE h.registry_id=? AND h.claim_id IS NULL AND NOT EXISTS (SELECT 1 FROM concierge_requests q"
                        " WHERE q.record_id=h.id AND q.status != 'delivered')", (reg["id"],)):
        rows.append(dict(r, name=pick(r, "name", lang)
                         + (f" ×{r['qty']}" if r["qty"] > 1 else ""), said=""))
    rows.sort(key=lambda r: (r["got_on"] or "", r["id"] or 0), reverse=True)
    return rows


def warranties_ending(db, reg, lang):
    """The rows whose warranty ends within WARRANTY_SOON_DAYS, soonest first."""
    today = date.today()
    last = (today + timedelta(days=WARRANTY_SOON_DAYS)).isoformat()
    return sorted((r for r in home_rows(db, reg, lang)
                   if today.isoformat() <= (r["warranty_until"] or "") <= last), key=lambda r: r["warranty_until"])


@app.route("/registry/receipts", methods=["GET", "POST"])
@login_required
def home_receipts():
    """Receipts and warranties: what arrived, from whom and where, when its warranty ends, and where the receipt is."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db = get_db()
    lang = current_lang()
    if request.method == "POST":
        f = request.form
        note = " ".join((f.get("note") or "").split())[:300]
        got, until = _iso_day(f.get("got_on")), _iso_day(f.get("warranty_until"))
        claim_id, rec_id, anchor = _row_id(f.get("claim_id")), _row_id(f.get("id")), "add"
        with ob_db.write_txn(db):
            if claim_id:
                if not db.execute("SELECT 1 FROM claims WHERE id=? AND registry_id=? AND status='received' AND item_id IS NOT NULL",
                                  (claim_id, reg["id"])).fetchone():
                    abort(404)
                db.execute("INSERT INTO home_records (registry_id, claim_id, got_on, warranty_until, note) VALUES (?,?,?,?,?)"
                           " ON CONFLICT(claim_id) DO UPDATE SET got_on=excluded.got_on,"
                           " warranty_until=excluded.warranty_until, note=excluded.note",
                           (reg["id"], claim_id, got, until, note))
                anchor = f"c{claim_id}"
            elif rec_id:
                if not db.execute("SELECT 1 FROM home_records WHERE id=? AND registry_id=? AND claim_id IS NULL",
                                  (rec_id, reg["id"])).fetchone():
                    abort(404)
                if f.get("remove"):
                    db.execute("DELETE FROM home_records WHERE id=?", (rec_id,))
                else:
                    db.execute("UPDATE home_records SET got_on=?, warranty_until=?, note=? WHERE id=?",
                               (got, until, note, rec_id))
                    anchor = f"r{rec_id}"
            else:
                name = " ".join((f.get("name") or "").split())[:160]
                full = db.execute("SELECT COUNT(*) FROM home_records WHERE registry_id=?",
                                  (reg["id"],)).fetchone()[0] >= HOME_RECORDS_MAX
                if not name or full:
                    flash(_t("form_error" if not name else "papers_full", lang), "err")
                    return redirect(url_for("home_receipts", _anchor="add"))
                db.execute("INSERT INTO home_records (registry_id, name, giver, store, got_on, warranty_until, note)"
                           " VALUES (?,?,?,?,?,?,?)",
                           (reg["id"], name, " ".join((f.get("giver") or "").split())[:NAMES_MAX],
                            " ".join((f.get("store") or "").split())[:80], got, until, note))
        flash(_t("papers_removed" if f.get("remove") else "papers_saved", lang), "ok")
        return redirect(url_for("home_receipts", _anchor=anchor))
    today = date.today()
    return render_template("receipts.html", reg=reg, rows=home_rows(db, reg, lang), today=today.isoformat(),
                           soon=(today + timedelta(days=WARRANTY_SOON_DAYS)).isoformat())


# ---------------------------------------------------------------- keilim (2026-12-25)
KEILIM = {   # category -> the types (ob_types) that can be keilim; the couple says which of them don't need toiveling
    "kitchen": ("pots-and-pans", "knives-and-boards", "baking", "tools", "storage"),
    "dining": ("plates-and-cutlery", "serving", "glasses-and-jugs"),
    "appliances": ("for-shabbos", "kettles-and-coffee", "mixers-and-processors", "small-ovens-and-cookers"),
}
KEILIM_JUDAICA = re.compile(r"kiddush|challah (board|tray|knife)|eliyahu|honey|seder plate", re.I)   # what touches food
KEILIM_SIDES = ("milchig", "fleishig", "pareve")
KEILIM_TEVILA = ("", "done", "no")


def keilim_rows(db, reg, lang):
    """What has come into the home and may be keilim, as home_rows plus `key`: first what is still to toivel, then the rest.
    What the couple wrote down themselves is always here, since we can't tell what it is."""
    rows = []
    for r in home_rows(db, reg, lang):
        cat, name = r["category"], r["name_en"] or ""
        if cat and not (KEILIM_JUDAICA.search(name) if cat == "judaica" else
                        ob_types.type_of(dict(category=cat, name=name)) in KEILIM.get(cat, ())):
            continue
        rows.append(dict(r, key="c%d" % r["claim_id"] if r["claim_id"] else "r%d" % r["id"]))
    rows.sort(key=lambda r: KEILIM_TEVILA.index(r["tevila"]))
    return rows


@app.route("/registry/keilim", methods=["GET", "POST"])
@login_required
def home_keilim():
    """The couple's keilim: milchig, fleishig or pareve, and what still has to be toiveled. We rule on nothing: which of
    them need it is a question for their rav. With the script each tap saves itself (JSON); without it, one button."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    db, lang = get_db(), current_lang()
    if request.method == "POST":
        with ob_db.write_txn(db):
            for r in keilim_rows(db, reg, lang):
                side, tevila = request.form.get("side_" + r["key"], r["side"]), request.form.get("tevila_" + r["key"], r["tevila"])
                if side not in KEILIM_SIDES + ("",) or tevila not in KEILIM_TEVILA or (side, tevila) == (r["side"], r["tevila"]):
                    continue
                if r["claim_id"]:
                    db.execute("INSERT INTO home_records (registry_id, claim_id, side, tevila) VALUES (?,?,?,?)"
                               " ON CONFLICT(claim_id) DO UPDATE SET side=excluded.side, tevila=excluded.tevila",
                               (reg["id"], r["claim_id"], side, tevila))
                else:
                    db.execute("UPDATE home_records SET side=?, tevila=? WHERE id=?", (side, tevila, r["id"]))
        if request.headers.get("X-Requested-With") == "fetch":
            n = sum(1 for r in keilim_rows(db, reg, lang) if not r["tevila"])
            return jsonify(ok=True, left=tf("keilim_left", lang, n=n) if n else _t("keilim_none_left", lang))
        flash(_t("papers_saved", lang), "ok")
        return redirect(url_for("home_keilim"))
    return render_template("keilim.html", reg=reg, rows=keilim_rows(db, reg, lang), sides=KEILIM_SIDES, states=KEILIM_TEVILA)


# ---------------------------------------------------------------- managing it together
MAX_HELPERS = 4      # people besides the owner: helpers plus invites still open
INVITE_DAYS = 7


def _utc_stamp(delta=None):
    t = datetime.now(timezone.utc).replace(tzinfo=None)
    return (t + delta if delta else t).strftime("%Y-%m-%d %H:%M:%S")


def _people(reg):
    """(owner, helpers) — users rows; helpers in the order they joined."""
    db = get_db()
    owner = db.execute("SELECT id, name, email, created_at FROM users WHERE id=?", (reg["user_id"],)).fetchone()
    helpers = db.execute(
        "SELECT u.id, u.name, u.email, m.added_at, m.notify FROM registry_members m JOIN users u ON u.id = m.user_id"
        " WHERE m.registry_id=? ORDER BY m.added_at, u.id", (reg["id"],)).fetchall()
    return owner, helpers


def _open_invites(reg):
    return get_db().execute(
        "SELECT * FROM registry_invites WHERE registry_id=? AND used_at IS NULL AND revoked_at IS NULL"
        " AND expires_at > ? ORDER BY id", (reg["id"], _utc_stamp())).fetchall()


def _owned_registry_or_403():
    reg = user_registry()
    if not reg or not is_reg_owner(reg):
        abort(403)
    return reg


@app.route("/registry/people")
@login_required
def registry_people():
    """Who manages this registry: the owner, helpers, open invites — and a fresh invite link,
    shown once right after it's made (only its hash is stored)."""
    reg = user_registry()
    if not reg:
        return redirect(url_for("registry_new"))
    owner, helpers = _people(reg)
    invites = _open_invites(reg) if is_reg_owner(reg) else []
    new = session.pop("new_invite", None)
    new_link = None
    if new and is_reg_owner(reg):
        made = [i for i in invites if i["id"] == new.get("id")]
        if made:
            new_link = dict(id=made[0]["id"], label=made[0]["label"],
                            url=ext_url("join_registry", token=new.get("token", "")))
    return render_template("people.html", reg=reg, owner=owner, helpers=helpers, invites=invites,
                           new_link=new_link, max_helpers=MAX_HELPERS,
                           room_left=MAX_HELPERS - len(helpers) - len(invites))


@app.route("/registry/people/invite", methods=["POST"])
@login_required
def people_invite():
    reg = _owned_registry_or_403()
    if rate_limited("invite", limit=10, per=3600):
        abort(429)
    lang = current_lang()
    db = get_db()
    token = ob_security.new_token()
    with ob_db.write_txn(db):
        _owner, helpers = _people(reg)
        if len(helpers) + len(_open_invites(reg)) >= MAX_HELPERS:
            flash(tf("people_invite_full", lang, n=MAX_HELPERS), "err")
            return redirect(url_for("registry_people"))
        cur = db.execute(
            "INSERT INTO registry_invites (registry_id, token_hash, label, created_by, expires_at)"
            " VALUES (?,?,?,?,?)",
            (reg["id"], ob_security.hash_token(token), (request.form.get("label") or "").strip()[:60],
             session["uid"], _utc_stamp(timedelta(days=INVITE_DAYS))))
    session["new_invite"] = {"id": cur.lastrowid, "token": token}
    track("helper_invited")
    flash(_t("people_invite_made", lang), "ok")
    return redirect(url_for("registry_people", _anchor="new-invite"))


@app.route("/registry/people/invite/<int:invite_id>/revoke", methods=["POST"])
@login_required
def people_invite_revoke(invite_id):
    reg = _owned_registry_or_403()
    get_db().execute(
        "UPDATE registry_invites SET revoked_at=? WHERE id=? AND registry_id=? AND used_at IS NULL"
        " AND revoked_at IS NULL", (_utc_stamp(), invite_id, reg["id"]))
    flash(_t("people_revoked", current_lang()), "ok")
    return redirect(url_for("registry_people"))


@app.route("/registry/people/<int:user_id>/remove", methods=["POST"])
@login_required
def people_remove(user_id):
    reg = _owned_registry_or_403()
    db = get_db()
    row = db.execute("SELECT u.name FROM registry_members m JOIN users u ON u.id = m.user_id"
                     " WHERE m.registry_id=? AND m.user_id=?", (reg["id"], user_id)).fetchone()
    if not row:
        abort(404)
    db.execute("DELETE FROM registry_members WHERE registry_id=? AND user_id=?", (reg["id"], user_id))
    flash(tf("people_removed", current_lang(), name=row["name"]), "ok")
    return redirect(url_for("registry_people"))


@app.route("/registry/people/<int:user_id>/owner", methods=["POST"])
@login_required
def people_make_owner(user_id):
    """Hand the registry to a helper (they take over the payment links; the old owner stays on as a
    helper) — so one of them can delete their account without deleting the registry."""
    reg = _owned_registry_or_403()
    if rate_limited("pay_reauth", limit=8, per=900):
        abort(429)
    lang = current_lang()
    me = current_user()
    if not check_password_hash(me["pw_hash"], request.form.get("current_password") or ""):
        flash(_t("reauth_required", lang), "err")
        return redirect(url_for("registry_people", _anchor=f"person-{user_id}"))
    db = get_db()
    with ob_db.write_txn(db):
        row = db.execute("SELECT u.name FROM registry_members m JOIN users u ON u.id = m.user_id"
                         " WHERE m.registry_id=? AND m.user_id=?", (reg["id"], user_id)).fetchone()
        if not row:
            abort(404)
        db.execute("DELETE FROM registry_members WHERE registry_id=? AND user_id=?", (reg["id"], user_id))
        db.execute("UPDATE registries SET user_id=? WHERE id=?", (user_id, reg["id"]))
        db.execute("INSERT INTO registry_members (registry_id, user_id, added_at) VALUES (?,?,?)",
                   (reg["id"], me["id"], _utc_stamp()))
        notify_owner(db, dict(reg, user_id=user_id), "mail_owner_moved", lang, name=me["name"])
    flash(tf("people_owner_moved", lang, name=row["name"]), "ok")
    return redirect(url_for("registry_people"))


@app.route("/registry/people/leave", methods=["POST"])
@login_required
def people_leave():
    reg = user_registry()
    if not reg or is_reg_owner(reg):
        abort(403)  # the owner hands it over or deletes their account instead
    get_db().execute("DELETE FROM registry_members WHERE registry_id=? AND user_id=?",
                     (reg["id"], session["uid"]))
    flash(_t("people_left", current_lang()), "ok")
    return redirect(url_for("dashboard"))


@app.route("/registry/people/notify", methods=["POST"])
@login_required
def people_notify():
    """A helper turns the gift emails on or off for themselves (never for anyone else)."""
    reg = user_registry()
    if not reg or is_reg_owner(reg):
        abort(403)  # the owner always gets them
    on = request.form.get("notify") == "1"
    get_db().execute("UPDATE registry_members SET notify=? WHERE registry_id=? AND user_id=?",
                     (1 if on else 0, reg["id"], session["uid"]))
    flash(_t("people_notify_saved_on" if on else "people_notify_saved_off", current_lang()), "ok")
    return redirect(url_for("registry_people", _anchor="gift-emails"))


def _live_invite(db, token):
    if not token or len(token) > 100:
        return None
    return db.execute(
        "SELECT i.*, r.title, r.title_he, r.user_id AS owner_id, u.name AS inviter"
        " FROM registry_invites i JOIN registries r ON r.id = i.registry_id JOIN users u ON u.id = r.user_id"
        " WHERE i.token_hash=? AND i.used_at IS NULL AND i.revoked_at IS NULL AND i.expires_at > ?",
        (ob_security.hash_token(token), _utc_stamp())).fetchone()


def _join_state(db, inv, user):
    """bad | signin | already | ok (an account can own or help with several registries)"""
    if not inv:
        return "bad"
    if not user:
        return "signin"
    if user["id"] == inv["owner_id"] or db.execute(
            "SELECT 1 FROM registry_members WHERE registry_id=? AND user_id=?",
            (inv["registry_id"], user["id"])).fetchone():
        return "already"
    return "ok"


@app.route("/join/<token>", methods=["GET", "POST"])
def join_registry(token):
    """An invite to help manage a registry. Logged out: the token waits in the session through
    signup/login, which bring them back here to accept explicitly."""
    db = get_db()
    lang = current_lang()
    user = current_user()
    if request.method == "POST":
        if not user:
            return redirect(url_for("login"))
        if rate_limited("join", limit=20, per=600):
            abort(429)
        with ob_db.write_txn(db):
            inv = _live_invite(db, token)
            state = _join_state(db, inv, user)
            if state == "ok":
                db.execute("INSERT INTO registry_members (registry_id, user_id, added_at) VALUES (?,?,?)",
                           (inv["registry_id"], user["id"], _utc_stamp()))
                db.execute("UPDATE registry_invites SET used_at=?, used_by=? WHERE id=?",
                           (_utc_stamp(), user["id"], inv["id"]))
                reg = db.execute("SELECT * FROM registries WHERE id=?", (inv["registry_id"],)).fetchone()
                # tells the owner straight away — if they didn't send this link, they'll want to know
                notify_owner(db, reg, "mail_member_joined", lang, name=user["name"], email=user["email"])
        if state == "ok":
            session.pop("pending_join", None)
            _make_active(inv["registry_id"])
            track("helper_joined")
            flash(tf("join_done", lang, title=pick(inv, "title", lang), name=inv["inviter"]), "ok")
            return redirect(url_for("dashboard"))
    else:
        inv = _live_invite(db, token)
        state = _join_state(db, inv, user)
    if state == "signin":
        session["pending_join"] = token
    elif state != "ok":
        session.pop("pending_join", None)
    return render_template("join.html", state=state, inv=inv, user=user, token=token)


@app.route("/dashboard/claims.csv")
@login_required
def dashboard_claims_csv():
    """Every gift as a table for Excel or Google Sheets, in the couple's language: the guests' gifts and the ones the
    couple noted from outside the registry, newest first, with the messages and who was thanked."""
    reg = user_registry()
    if not reg:
        abort(404)
    lang = current_lang()
    db = get_db()
    yes_no = (_t("csv_no", lang), _t("csv_yes", lang))
    rows, givers = [], registry_givers(db, reg["id"])
    for r in db.execute(
            "SELECT c.*, ri.name AS item_name, ri.name_he AS item_name_he FROM claims c"
            " LEFT JOIN registry_items ri ON ri.id=c.item_id WHERE c.registry_id=?", (reg["id"],)):
        gift = (r["item_name_he"] if lang == "he" and r["item_name_he"] else r["item_name"]) or _t("gift_cash", lang)
        paid = r["amount_minor"] is not None and r["kind"] in ("cash", "chip")
        # rows from before the money columns hold only the text the guest typed
        amount = ("%.2f" % (r["amount_minor"] / 100)).replace(".00", "") if paid else r["amount"]
        status = "expired" if hold_over(r) else r["status"]
        rows.append((r["created_at"], [
            _join_names(givers.get(r["id"]) or [r["guest_name"]], lang), r["guest_email"], gift, "" if r["kind"] == "chip" else r["qty"],
            _t("csv_kind_" + (r["kind"] if r["kind"] in ("cash", "chip") else "item"), lang),
            amount, (r["currency"] or "ILS") if paid else "", _t("csv_status_" + status, lang),
            yes_no[bool(r["thanked"])], r["message"], r["report_note"]]))
    for r in db.execute("SELECT * FROM outside_gifts WHERE registry_id=?", (reg["id"],)):
        rows.append((r["created_at"], [
            r["giver_name"], r["email"], r["gift"] or _t("outside_gift_some", lang), "", _t("outside_stamp", lang), "", "",
            _t("csv_status_received", lang), yes_no[bool(r["thanked"])], r["message"], ""]))
    rows.sort(key=lambda row: row[0] or "", reverse=True)
    buf = io.StringIO()
    buf.write("\ufeff")   # without it Excel shows Hebrew names as gibberish
    w = csv.writer(buf)
    w.writerow([_t("csv_h_" + h, lang) for h in ("date", "name", "email", "gift", "qty", "kind", "amount", "currency",
                                                "status", "thanked", "message", "note")])
    for created, cells in rows:
        w.writerow([csv_safe(cell) for cell in [(created or "")[:10]] + cells])
    resp = app.response_class(buf.getvalue(), mimetype="text/csv")
    resp.headers["Content-Disposition"] = "attachment; filename=gifts.csv"
    resp.headers["Cache-Control"] = "no-store"
    return resp


# ---------------------------------------------------------------- account (data export/deletion)
@app.route("/account")
@login_required
def account():
    reg = user_registry()
    owner, helpers = _people(reg) if reg else (None, [])
    owned = [r for r in user_registries() if r["role"] == "owner"]
    return render_template("account.html", reg=reg, reg_owner=owner, helpers=helpers, me=current_user(), now_utc=_utc_stamp(),
                           owned=owned, can_add=len(owned) < MAX_REGISTRIES,
                           held=sum(len(holds_in_doubt(get_db(), r, gone=True)) for r in owned))


# ---------------------------------------------------------------- the weekly summary
DIGEST_EVERY = timedelta(days=7) - timedelta(hours=12)  # a daily job lands on the same weekday
DIGEST_SOON_DAYS = 60   # list gaps are worth an email of their own only this close to the event
DIGEST_SAME = timedelta(days=28) - timedelta(hours=12)   # with nothing new, a summary that would say what the last one said waits this long
DIGEST_QUIET_DAYS = 90   # and once the simcha is over and nothing has come in for three months, there's nothing to remind of


def _digest_signer():
    return URLSafeSerializer(app.secret_key, salt="digest-off")


def digest_off_url(uid, lang):
    """The signed link that turns off an account's weekly summary and nudges."""
    return mail_url("digest_off", lang, token=_digest_signer().dumps(uid))


def digest_lines(db, reg, lang, since):
    """The weekly summary's bullet lines for one registry, in `lang` — [] when there's nothing to say.
    New gifts and brachos since `since`; gifts to confirm and to thank; and, close to the event, guest
    budgets with nothing left to choose (from the list check)."""
    rid = reg["id"]
    one = lambda sql: db.execute(sql, (rid,)).fetchone()[0]  # noqa: E731
    new_gifts = db.execute("SELECT COUNT(*) FROM claims WHERE registry_id=? AND created_at > ?"
                           " AND status IN ('reserved', 'reported', 'received')", (rid, since)).fetchone()[0]
    new_brachos = db.execute("SELECT COUNT(*) FROM brachos WHERE registry_id=? AND created_at > ?",
                             (rid, since)).fetchone()[0]
    confirm = one("SELECT COUNT(*) FROM claims WHERE registry_id=? AND status='reported'")
    thank = notes_to_write(db, rid)
    asked = one("SELECT COUNT(*) FROM questions WHERE registry_id=? AND answer=''")
    fresh = bool(new_gifts or new_brachos or db.execute("SELECT 1 FROM questions WHERE registry_id=? AND answer='' AND created_at > ?",
                                                        (rid, since)).fetchone())
    lines = []
    for key, n in (("digest_new_gifts", new_gifts), ("digest_brachos", new_brachos), ("digest_asked", asked),
                   ("digest_confirm", confirm), ("digest_thank", thank)):
        if n:
            lines.append(_t(key + "_one", lang) if n == 1 else tf(key, lang, n=n))
    try:
        days = (date.fromisoformat(reg["event_date"]) - date.today()).days
    except (TypeError, ValueError):
        days = None
    if days is not None and 0 < days <= DIGEST_SOON_DAYS and _reg_open(reg):   # (nobody else can open it: no guests to choose)
        check = list_check(db, reg)
        empty = [_t("price_band_" + k, lang) for k, b in check["bands"].items() if b["status"] == "none"]
        if check["items"] and empty:
            bands = empty[0] if len(empty) == 1 else ", ".join(empty[:-1]) + _t("digest_or", lang) + empty[-1]
            lines.append(tf("digest_gap", lang, bands=bands,
                            link=couple_url(reg, "registry_check", lang)))
    # a warranty with a month left: said once, in the summary after the day it came within a month
    seen = (date.fromisoformat(since[:10]) + timedelta(days=WARRANTY_SOON_DAYS)).isoformat()
    for r in warranties_ending(db, reg, lang):
        if r["warranty_until"] > seen:
            fresh = True
            lines.append(tf("digest_warranty", lang, item=r["name"], date=format_date(r["warranty_until"], lang),
                            link=couple_url(reg, "home_receipts", lang)))
    if lines:      # never a reason to write by itself: it would come back every week
        n = len(sold_out_gifts(db, reg))
        if n:
            lines.append(tf("digest_soldout" if n > 1 else "digest_soldout_one", lang, n=n,
                            link=couple_url(reg, "dashboard", lang)))
    return lines, days, fresh


def _digest_quiet(db, reg, now):
    """Has nothing come in for this registry lately?"""
    last = db.execute("SELECT MAX(at) FROM (SELECT created_at AS at FROM claims WHERE registry_id=? UNION ALL SELECT created_at FROM brachos"
                      " WHERE registry_id=? UNION ALL SELECT created_at FROM questions WHERE registry_id=? UNION ALL SELECT created_at"
                      " FROM outside_gifts WHERE registry_id=?)", (reg["id"],) * 4).fetchone()[0]
    return (last or "") < (now - timedelta(days=DIGEST_QUIET_DAYS)).strftime("%Y-%m-%d %H:%M:%S")


def digest_mail(db, user, regs, now):
    """(subject, text body, html) of one person's weekly summary, or None when there's nothing to say.
    `regs` is one registry or a list: with several that have news the one email has a section for each."""
    made = _digest(db, user, regs, now)
    return made and made[:3]


def _digest(db, user, regs, now):
    """digest_mail and, fourth, the mark of what it says (users.digest_said). What only waits is said a week later, and after that once in
    four weeks: a couple who ticked nothing after the simcha got the same email every week."""
    regs = [regs] if hasattr(regs, "keys") else list(regs)
    lang = user["lang"] if user["lang"] in ("en", "he") else "en"
    week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
    since = max(user["digest_at"] or week_ago, week_ago)
    sections, fresh = [], False
    for reg in regs:
        lines, days, new = digest_lines(db, reg, lang, since)
        if lines and (new or (days or 0) > 0 or not _digest_quiet(db, reg, now)):
            sections.append((reg, lines, days))
            fresh = fresh or new
    said = hashlib.sha256("\n".join(ln for _reg, lines, _days in sections for ln in lines).encode("utf-8")).hexdigest()[:16]
    if not sections or not fresh and said == user["digest_said"] and (user["digest_at"] or "") > (now - DIGEST_SAME).strftime("%Y-%m-%d %H:%M:%S"):
        return None
    head = _t("digest_intro" if fresh else "digest_intro_wait", lang)
    soon = lambda days: days is not None and 0 < days <= DIGEST_SOON_DAYS  # noqa: E731
    days_text = lambda days: _t("digest_days_one", lang) if days == 1 else tf("digest_days", lang, n=days)  # noqa: E731
    if len(sections) == 1:
        reg, lines, days = sections[0]
        title = reg["title_he"] if lang == "he" and reg["title_he"] else reg["title"]
        if soon(days):
            head = head + " " + days_text(days) if fresh else days_text(days) + " " + head
        subject = tf("digest_subj", lang, title=title)
        blocks = ["\n".join("• " + ln for ln in lines)]
        dash, thanks = couple_url(reg, "dashboard", lang), couple_url(reg, "dashboard_thanks", lang)
        links = [tf("digest_links", lang, dashboard=dash, thanks=thanks)]
        buttons = [(_t("mail_btn_dashboard", lang), dash), (_t("mail_btn_thanks", lang), thanks)]
    else:
        head = _t("digest_intro_many" if fresh else "digest_intro_wait_many", lang)
        subject = tf("digest_subj_many" if fresh else "digest_subj_wait_many", lang, n=len(sections))
        blocks, links, buttons = [], [], []
        titles = [reg["title_he"] if lang == "he" and reg["title_he"] else reg["title"] for reg, _lines, _days in sections]
        for (reg, lines, days), title in zip(sections, titles):
            if titles.count(title) > 1:   # both still have the ready one, "Our new home"
                title = "%s (%s)" % (title, reg["couple_names_he"] if lang == "he" and reg["couple_names_he"] else reg["couple_names"])
            sec_head = title + (" — " + days_text(days) if soon(days) else "")
            blocks.append(sec_head + "\n" + "\n".join("• " + ln for ln in lines))
            buttons.append((tf("digest_open", lang, title=title), couple_url(reg, "dashboard", lang)))
        links = ["\n".join("%s: %s" % b for b in buttons)]
    off = tf("digest_off", lang, link=digest_off_url(user["id"], lang))
    body = "\n".join([head, ""] + ["\n\n".join(blocks)] + [
        ""] + links + ["", off])
    # the links ("Your dashboard / Thank-you notes", or one to each registry) become the buttons, so the paragraphs skip that block
    html = ob_mailhtml.safe_html(lang, [head] + blocks, button=buttons, footer=off)
    return subject, body, html, said


def send_digests(db, now=None):
    """Queue the weekly summary for everyone who is due one and has something to read: each owner, and
    each helper who turned on the gift emails, unless they turned the summary off. Returns the count."""
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    due = (now - DIGEST_EVERY).strftime("%Y-%m-%d %H:%M:%S")
    people = db.execute(
        "SELECT u.*, r.id AS reg_id FROM users u JOIN registries r ON r.user_id = u.id"
        " WHERE u.digest=1 AND (u.digest_at IS NULL OR u.digest_at <= ?)"
        " UNION ALL SELECT u.*, m.registry_id FROM users u JOIN registry_members m ON m.user_id = u.id"
        " WHERE m.notify=1 AND u.digest=1 AND (u.digest_at IS NULL OR u.digest_at <= ?)",
        (due, due)).fetchall()
    sent = 0
    by_person = {}   # one email per account, a section for each registry it owns or helps with
    for person in people:
        by_person.setdefault(person["id"], (person, []))[1].append(person["reg_id"])
    for person, reg_ids in by_person.values():
        regs = [r for r in (db.execute("SELECT * FROM registries WHERE id=?", (i,)).fetchone()
                            for i in sorted(set(reg_ids))) if r]
        mail = _digest(db, person, regs, now) if regs and person["email"] else None
        if not mail:
            continue
        with ob_db.write_txn(db):  # mark first, then queue: a crash loses one summary, never repeats it
            db.execute("UPDATE users SET digest_at=?, digest_said=? WHERE id=?", (now.strftime("%Y-%m-%d %H:%M:%S"), mail[3], person["id"]))
            ob_mail.enqueue(db, person["email"], mail[0], mail[1], html=mail[2], unsub=digest_off_url(person["id"], ""))
        sent += 1
    return sent


NUDGE_GAP = timedelta(days=7)
# the words of each short email and the page it leads to. `none` and `draft` are `gifts` and `share` for a registry with nothing
# on it, and for one only the couple can open
NUDGES = {"start": ("registry_new", None), "gifts": ("items_manage", None), "none": ("items_manage", None),
          "share": ("registry_share", None), "draft": ("registry_edit", "rf-visibility")}


def nudge_for(db, user):
    """Which short email would help this person on, or "": no registry two days after signing up; fewer than five gifts after
    three days; five or more and nobody ever saw it. Never while they're at it, and never long after. Returns (kind, its
    words in NUDGES)."""
    had = user["nudged"].split(",")
    reg = db.execute("SELECT * FROM registries WHERE user_id=? ORDER BY id DESC LIMIT 1", (user["id"],)).fetchone()
    if reg is None:
        helps = db.execute("SELECT 1 FROM registry_members WHERE user_id=?", (user["id"],)).fetchone()
        return ("start", "start") if not helps and 2 <= _days_since(user["created_at"]) <= 14 and "start" not in had else ("", "")
    day, age = _event_day(reg["event_date"]), _days_since(reg["created_at"])
    if reg["closed_at"] or (day and day <= _today()) or not 3 <= age <= 45:
        return "", ""
    n, last = db.execute("SELECT COUNT(*), MAX(created_at) FROM registry_items WHERE registry_id=? AND archived=0", (reg["id"],)).fetchone()
    if last and _days_since(last) < 2:
        return "", ""
    if n < 5:
        kind, words = "gifts", "gifts" if n else "none"
    elif reg["visibility"] == "draft":
        kind, words = "share", "draft"
    else:
        kind = words = "" if (reg["views"] or 0) > 0 or _prefs(reg).get("shared_at") else "share"
    return (kind, words) if kind not in had else ("", "")


def nudge_couples(db):
    """Email the people nudge_for finds, a week apart at least and each kind once. They can turn it off with the weekly summary
    (same link). Not on Shabbos or Yom Tov. `manage.py nudge-couples`, part of `daily`. Returns how many."""
    if il_rest_day(il_now().date()):
        return 0
    sent = 0
    for user in db.execute("SELECT * FROM users WHERE digest=1 AND email != '' AND created_at >= datetime('now', '-60 days')"
                           " AND (nudged_at='' OR nudged_at <= ?)", (_utc_stamp(-NUDGE_GAP),)).fetchall():
        kind, words = nudge_for(db, user)
        if not kind:
            continue
        lang = user["lang"] if user["lang"] in ("en", "he") else "en"
        page, part = NUDGES[words]
        reg = db.execute("SELECT * FROM registries WHERE user_id=? ORDER BY id DESC LIMIT 1", (user["id"],)).fetchone()   # (as in nudge_for)
        link = couple_url(reg, page, lang, _anchor=part) if reg else mail_url(page, lang)
        off = tf("nudge_off", lang, link=digest_off_url(user["id"], lang))
        body = tf("nudge_%s_body" % words, lang, name=user["name"], link=link) + "\n\n" + off
        with ob_db.write_txn(db):
            db.execute("UPDATE users SET nudged=?, nudged_at=? WHERE id=?",
                       (",".join(filter(None, [user["nudged"], kind])), _utc_stamp(), user["id"]))
            ob_mail.enqueue(db, user["email"], _t("nudge_%s_subj" % words, lang), body,
                            html=mail_html(lang, body, button=(_t("nudge_%s_btn" % words, lang), link), footer=off, typed=(user["name"],)),
                            unsub=digest_off_url(user["id"], ""))
        sent += 1
    return sent


def _reauthed(user):
    """Is the password typed with this change the account's own? Says so when it isn't."""
    if rate_limited("acct_reauth", limit=8, per=900):
        abort(429)
    if check_password_hash(user["pw_hash"], request.form.get("current_password") or ""):
        return True
    flash(_t("reauth_required", current_lang()), "err")
    return False


@app.route("/account/name", methods=["POST"])
@login_required
def account_name():
    name = " ".join((request.form.get("name") or "").split())[:120]
    if name:
        get_db().execute("UPDATE users SET name=? WHERE id=?", (name, session["uid"]))
    flash(_t("acct_name_done" if name else "form_error", current_lang()), "ok" if name else "err")
    return redirect(url_for("account", _anchor="sign-in"))


@app.route("/account/password", methods=["POST"])
@login_required
def account_password():
    """A new password: every other device is signed out, and any reset link still out there stops working."""
    user, lang, db = current_user(), current_lang(), get_db()
    pw = request.form.get("password") or ""
    back = redirect(url_for("account", _anchor="sign-in"))
    if not _reauthed(user):
        return back
    if len(pw) < 8:
        flash(_t("pw_short", lang), "err")
        return back
    pw_hash = generate_password_hash(pw)
    with ob_db.write_txn(db):
        db.execute("UPDATE users SET pw_hash=?, session_ver=session_ver+1 WHERE id=?", (pw_hash, user["id"]))
        db.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL", (_utc_stamp(), user["id"]))
        session["sv"] = db.execute("SELECT session_ver FROM users WHERE id=?", (user["id"],)).fetchone()[0]
    if ob_mail.configured() and _mail_host_trusted():
        body = _t("mail_pw_changed_body", lang).format(link=mail_url("forgot", lang))
        send_mail(user["email"], _t("mail_pw_changed_subj", lang), body, html=mail_html(lang, body))
    flash(_t("acct_pw_done", lang), "ok")
    return back


def _set_email(db, user, email):
    """The account's sign-in email becomes `email`; False when another account has it. The old address is told."""
    try:
        with ob_db.write_txn(db):
            db.execute("UPDATE users SET email=?, new_email='', new_email_hash='', new_email_until='' WHERE id=?",
                       (email, user["id"]))
            db.execute("UPDATE password_resets SET used_at=? WHERE user_id=? AND used_at IS NULL", (_utc_stamp(), user["id"]))
    except sqlite3.IntegrityError:
        return False
    if ob_mail.configured() and _mail_host_trusted():
        lang = user["lang"] if user["lang"] in ("en", "he") else current_lang()
        body = _t("mail_email_changed_body", lang).format(link=mail_url("contact", lang))
        send_mail(user["email"], _t("mail_email_changed_subj", lang), body, html=mail_html(lang, body))
    return True


@app.route("/account/email", methods=["POST"])
@login_required
def account_email():
    """Ask for another sign-in email. It changes when the link sent to the new address is opened while signed in, so a
    typing mistake can't lock anyone out or hand the account to a stranger. Without outgoing mail it changes at once."""
    user, lang, db = current_user(), current_lang(), get_db()
    back = redirect(url_for("account", _anchor="sign-in"))
    email = (request.form.get("email") or "").strip().lower()[:200]
    if not _reauthed(user):
        return back
    if not ob_security.valid_email(email):
        flash(_t("conc_err_email", lang), "err")
    elif email == user["email"]:
        flash(_t("acct_email_same", lang), "err")
    elif db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
        flash(_t("email_taken", lang), "err")
    elif not ob_mail.configured() or not _mail_host_trusted():
        ok = _set_email(db, user, email)
        flash(tf("acct_email_done", lang, email=email) if ok else _t("email_taken", lang), "ok" if ok else "err")
    else:
        if rate_limited("acct_email", limit=5, per=3600):
            abort(429)
        token = ob_security.new_token()
        db.execute("UPDATE users SET new_email=?, new_email_hash=?, new_email_until=? WHERE id=?",
                   (email, ob_security.hash_token(token), _utc_stamp(timedelta(days=2)), user["id"]))
        link = mail_url("account_email_confirm", lang, token=token)
        body = _t("mail_new_email_body", lang).format(link=link)
        send_mail(email, _t("mail_new_email_subj", lang), body,
                  html=mail_html(lang, body, button=(_t("mail_btn_new_email", lang), link)))
        flash(tf("acct_email_sent", lang, email=email), "ok")
    return back


@app.route("/account/email/<token>")
@login_required
def account_email_confirm(token):
    user, lang = current_user(), current_lang()
    if not (user["new_email"] and user["new_email_hash"] == ob_security.hash_token(token)
            and user["new_email_until"] >= _utc_stamp()):
        flash(_t("acct_email_bad", lang), "err")
    elif _set_email(get_db(), user, user["new_email"]):
        flash(tf("acct_email_done", lang, email=user["new_email"]), "ok")
    else:
        flash(_t("email_taken", lang), "err")
    return redirect(url_for("account", _anchor="sign-in"))


@app.route("/account/digest", methods=["POST"])
@login_required
def account_digest():
    on = request.form.get("digest") == "1"
    get_db().execute("UPDATE users SET digest=? WHERE id=?", (1 if on else 0, session["uid"]))
    flash(_t("digest_saved_on" if on else "digest_saved_off", current_lang()), "ok")
    return redirect(url_for("account", _anchor="weekly-summary"))


@app.route("/digest/off/<token>", methods=["GET", "POST"])
def digest_off(token):
    """The email's own link: a page with one button (mail scanners open links; only a POST changes
    anything), no login needed — the signed token names the account."""
    try:
        uid = int(_digest_signer().loads(token))
    except (BadSignature, ValueError, TypeError):
        abort(404)
    db = get_db()
    user = db.execute("SELECT id, digest FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        abort(404)
    if request.method == "POST":
        db.execute("UPDATE users SET digest=0 WHERE id=?", (uid,))
        return render_template("digest_off.html", done=True)
    return render_template("digest_off.html", done=not user["digest"])


@app.route("/account/export.json")
@login_required
def account_export():
    """Own data only, no password hash / claim tokens — SPEC_V3 "Data export/deletion"."""
    db = get_db()
    user = current_user()
    reg = user_registry()
    data = dict(
        user=dict(email=user["email"], name=user["name"], created_at=user["created_at"]),
        registry=None, items=[], claims=[],
    )
    mine = user_registries()
    owned = [r for r in mine if r["role"] == "owner"]
    if reg and not is_reg_owner(reg) and not owned:
        # a helper's own data is their account and which registry they help with, not the couple's guests
        helping = [dict(title=r["title"], slug=r["slug"]) for r in mine]
        data["helping_with"] = helping if len(helping) > 1 else helping[0]
        reg = None
    elif owned:
        reg = reg if (reg and is_reg_owner(reg)) else owned[-1]
    if reg:
        def one_registry(reg):
            return dict(
                registry={k: reg[k] for k in reg.keys() if k not in ("id", "user_id", "role")},
                items=[dict(r) for r in db.execute(
                    "SELECT * FROM registry_items WHERE registry_id=? AND archived != 2", (reg["id"],))],
                # (idempotency_key: whoever has it is led to the guest's own page by /sent/<key>)
                claims=[{k: v for k, v in dict(r).items() if k not in ("token_hash", "token_created_at", "idempotency_key")}
                        for r in db.execute("SELECT * FROM claims WHERE registry_id=?", (reg["id"],))],
                outside_gifts=[
                    {k: v for k, v in dict(r).items() if k not in ("id", "registry_id", "created_by")}
                    for r in db.execute("SELECT * FROM outside_gifts WHERE registry_id=?", (reg["id"],))],
                receipts=[
                    {k: v for k, v in dict(r).items() if k not in ("id", "registry_id", "claim_id", "item_id")}
                    for r in db.execute("SELECT * FROM home_records WHERE registry_id=?", (reg["id"],))],
                questions=[{k: r[k] for k in ("guest_name", "guest_email", "body", "answer", "shown", "created_at")}
                           for r in db.execute("SELECT * FROM questions WHERE registry_id=?", (reg["id"],))],
                asked_for_the_link=[{k: r[k] for k in ("guest_name", "guest_email", "created_at")}
                                    for r in db.execute("SELECT * FROM link_asks WHERE registry_id=?", (reg["id"],))],
                brachos=[{k: r[k] for k in ("guest_name", "message", "lang", "created_at")}
                         for r in db.execute("SELECT * FROM brachos WHERE registry_id=?", (reg["id"],))])
        data.update(one_registry(reg))   # the active (or first owned) registry, as before
        if len(owned) > 1:
            data["registries"] = [one_registry(r) for r in sorted(owned, key=lambda r: r["id"])]
        helping = [dict(title=r["title"], slug=r["slug"]) for r in mine if r["role"] == "helper"]
        if helping:
            data["helping_with"] = helping if len(helping) > 1 else helping[0]
    resp = app.response_class(json.dumps(data, indent=2, default=str), mimetype="application/json")
    resp.headers["Content-Disposition"] = "attachment; filename=ourbayis-data.json"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/account/delete", methods=["POST"])
@login_required
def account_delete():
    """Deletes the registry (+ items + claims, via ON DELETE CASCADE) and the
    user row. Retention decision (documented in PROJECT_KNOWLEDGE.md): mail_outbox
    rows for this address are purged; funnel_events are aggregate, no PII, kept."""
    lang = current_lang()
    user = current_user()
    if rate_limited("acct_reauth", limit=8, per=900):
        abort(429)
    pw = request.form.get("current_password") or ""
    if not check_password_hash(user["pw_hash"], pw):
        flash(_t("reauth_required", lang), "err")
        return redirect(url_for("account"))
    db = get_db()
    with ob_db.write_txn(db):
        _concierge_registry_gone(db, user["id"])
        for reg in db.execute("SELECT * FROM registries WHERE user_id=?", (user["id"],)).fetchall():
            for rows in _by_guest(holds_in_doubt(db, reg, gone=True)):
                _tell_released(db, rows, gone=True)
        db.execute("DELETE FROM mail_outbox WHERE to_addr=?", (user["email"],))
        for row in db.execute("SELECT slug FROM registries WHERE user_id=? UNION SELECT l.slug FROM registry_links l"
                              " JOIN registries r ON r.id = l.registry_id WHERE r.user_id=?",
                              (user["id"], user["id"])).fetchall():
            db.execute("INSERT OR IGNORE INTO retired_links (slug_hash) VALUES (?)", (ob_security.hash_token(row["slug"]),))
        db.execute("DELETE FROM users WHERE id=?", (user["id"],))
    _fresh_session()
    flash(_t("account_deleted", lang), "ok")
    return redirect(url_for("index"))




@app.route("/shana-rishonah")
def shana_gone():
    """The Shana Rishonah setup service was removed (2026-12-13); old links go to the homepage."""
    return redirect(url_for("index"), code=301)


app.jinja_env.globals.update(own_link=own_link, room_of=room_of, reg_address=reg_address, seen_marks=seen_marks, settings_shown=settings_shown,
                             hdate_form=hdate_form, hnumeral=ob_hebcal.numeral,
                             is_reg_owner=is_reg_owner, registry_owner_name=registry_owner_name)


# ---------------------------------------------------------------- admin
_DUMMY_PW_HASH = generate_password_hash("not-a-real-admin-password")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    db = get_db()
    n_admins = db.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if request.method == "POST":
        if rate_limited("admin_login", limit=10, per=600, shared=1):
            abort(429)
        row = db.execute("SELECT * FROM admins WHERE username=?",
                         ((request.form.get("username") or "").strip(),)).fetchone()
        # hash-check even for an unknown username so response time doesn't reveal which exist
        ok = check_password_hash(row["pw_hash"] if row else _DUMMY_PW_HASH,
                                 request.form.get("password") or "")
        if row and ok:
            session.clear()
            session["admin"] = row["username"]
            session["admin_sv"] = row["session_ver"]
            session["admin_at"] = datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")
            return redirect(url_for("admin_home"))
        flash("Wrong credentials", "err")
    return render_template("admin_login.html", no_admins=(n_admins == 0))


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/admin")
@admin_required
def admin_home():
    """What needs someone now, then how the week went. A helper gets the orders and messages only."""
    db, owner = get_db(), admin_owner()
    n = lambda sql, *a: db.execute(sql, a).fetchone()[0]  # noqa: E731
    msgs = db.execute("SELECT * FROM messages WHERE resolved=0 ORDER BY id LIMIT 5").fetchall()
    todo = concierge_todo_rows(db)
    lines = [(n("SELECT COUNT(*) FROM product_requests WHERE status='new'"), "product someone asked for", "products people asked for",
              "admin_requests", {})]
    if owner:
        lines += [
            (ob_linkcheck.broken_count(db), "store link is broken", "store links are broken", "admin_links", dict(broken=1)),
            (sum(1 for r in ob_pricecheck.latest_checks(db) if r["status"] in ob_pricecheck.APPLICABLE and not r["applied"]),
             "price changed at the store", "prices changed at the store", "admin_prices", {}),
            (n("SELECT COUNT(*) FROM catalog_items WHERE active=1 AND " + STALE_PRICE_SQL), "price is due for a check",
             "prices are due for a check", "admin_prices", {}),
            (int(_job_late(db, "daily")), "daily task has stopped running", "", "admin_setup", {}),
            (ob_mail.waiting_long(db)[0], "email has waited for over an hour", "emails have waited for over an hour", "admin_setup", {}),
            (ob_mail.outbox_counts(db).get("failed", 0), "email couldn't be sent", "emails couldn't be sent", "admin_outbox", {})]
    week = "datetime('now', '-7 days')"
    return render_template(
        "admin.html", owner=owner, todo=todo[:ADMIN_HOME_ORDERS], todo_n=len(todo), msgs=msgs,
        msgs_n=n("SELECT COUNT(*) FROM messages WHERE resolved=0"), team=admin_team(db),
        lines=[dict(n=k, text=one if k == 1 else many, url=url_for(ep, **kw)) for k, one, many, ep, kw in lines if k],
        no_mail=owner and not ob_mail.configured(),
        week=dict(regs=n("SELECT COUNT(*) FROM registries WHERE created_at >= " + week),
                  claims=n("SELECT COUNT(*) FROM claims WHERE status != 'cancelled' AND created_at >= " + week),
                  orders=n("SELECT COUNT(*) FROM concierge_requests WHERE created_at >= " + week),
                  pools=n("SELECT COUNT(*) FROM pools p WHERE req_id=0 AND created_at >= datetime('now', '-60 days')"
                          " AND (SELECT COUNT(*) FROM pool_people WHERE pool_id=p.id) > 1")) if owner else None,
        recent=db.execute("SELECT r.*, u.name AS owner_name, u.email AS owner_email FROM registries r JOIN users u"
                          " ON u.id = r.user_id ORDER BY r.created_at DESC LIMIT 6").fetchall() if owner else [])


ADMIN_HOME_ORDERS = 8


def forget_old(db):
    """Delete what the privacy page gives a last day and nothing else is sure to delete in time: pages of friends giving together, guests
    who asked a couple for their link, links to join the admin side. `manage.py forget-old`, part of `daily`. Returns how many."""
    return sum(db.execute("DELETE FROM %s WHERE created_at < datetime('now', ?)" % table, ("-%d days" % days,)).rowcount
               for table, days in (("pools", POOL_DAYS), ("link_asks", LOOKING_DAYS), ("admin_invites", ADMIN_INVITE_DAYS)))


# ---- is the site ready to open, and is everything still running (2026-12-26)
def _job(db, name):
    return db.execute("SELECT *, (julianday('now') - julianday(at)) * 24 AS hours FROM job_runs WHERE name=?", (name,)).fetchone()


def _job_late(db, name):
    """Did a daily job run before and then stop? One that never ran is for the Setup page to say."""
    r = _job(db, name)
    return r is not None and r["hours"] > 50


def _ago(hours):
    n = int(hours)
    return "less than an hour ago" if n < 1 else "an hour ago" if n == 1 else "%d hours ago" % n if n < 48 else "%d days ago" % (n // 24)


def setup_rows(db):
    """[{ok, must, t, b, url}] for /admin/setup: what the site needs before it opens (`must`), then what's worth having. Says what
    to do in plain words and never shows a setting's value."""
    env = lambda k: os.environ.get(k, "").strip()  # noqa: E731
    out = []

    def row(ok, must, t, good, todo, ep="", **kw):
        out.append(dict(ok=bool(ok), must=must, t=t, b=good if ok else todo, url=url_for(ep, **kw) if ep else ""))

    base = env("OB_BASE_URL")
    row(base.startswith("https://") and not re.search(r"REPLACE|example\.com", base, re.I), True, "The site's address",
        "Links in emails open the site.", "Links in emails can't be made yet. Run setup-server on the server and give it the site's full address, with https.")
    row(env("OB_SECRET_KEY") and not ob_security.weak_secret(env("OB_SECRET_KEY")), True, "The site's secret key",
        "Logins and private links are signed with it.", "Run setup-server: it makes a random one.")
    row(app.config.get("SESSION_COOKIE_SECURE"), True, "Logins over https only", "On.", "Off. setup-server turns it on.")
    sent = db.execute("SELECT MAX(sent_at) FROM mail_outbox WHERE status='sent'").fetchone()[0]
    waiting, why = ob_mail.waiting_long(db)
    row(ob_mail.configured() and not waiting, True, "Sending emails", "Set up. %s" % ("The last one went out on %s." % sent[:10] if sent else "None has gone out yet: send yourself a test below."),
        "Couples and guests get no emails until this is set up. setup-server asks for the details." if not ob_mail.configured() else
        "%s waited for over an hour. %s The site keeps trying. When you've fixed it, send yourself a test below." % (
            "One email has" if waiting == 1 else "%d emails have" % waiting,
            "The mail server doesn't accept the password: give setup-server a new one." if why == "SMTPAuthenticationError"
            else "The mail server doesn't take them (%s)." % why), "admin_outbox")
    row(ob_security.valid_email(CONCIERGE_TO or NOTIFY_EMAIL), True, "Emails to you", "Orders and messages are emailed to you.",
        "Orders and messages show here, but nobody emails you about them. Give setup-server your address.")
    daily, bad = _job(db, "daily"), [r["name"] for r in db.execute("SELECT name FROM job_runs WHERE ok=0 AND name != 'daily' ORDER BY name")]
    row(daily is not None and daily["hours"] <= 50 and not bad, True, "The daily task",
        "Last ran %s: reminders, backups and exchange rates." % (_ago(daily["hours"]) if daily is not None else ""),
        "It has never run. Without it there are no reminders and no backups. Add it to the host's scheduled tasks: manage.py daily." if daily is None else
        "It last ran %s. Look at the host's scheduled tasks." % _ago(daily["hours"]) if daily["hours"] > 50 else
        "It ran, but this part of it failed: %s. The host's task log says why." % ", ".join(bad))
    row(i18n_mod.TERMS_REVIEWED, True, "Terms of use", "Reviewed.", "Still marked as a draft. Read them, then say they're reviewed in i18n.py.", "terms")
    row(env("OB_ACCESSIBILITY_CONTACT"), True, "Accessibility contact", "Shown on the accessibility page.",
        "The accessibility page names nobody to write to. It's OB_ACCESSIBILITY_CONTACT in instance/ob.env.", "accessibility")
    if CONCIERGE_ON:
        row(CONCIERGE_PAYPALME and CONCIERGE_PAY_NOW, False, "Paying right after ordering",
            "Orders up to ₪%s get your PayPal link at once, when the price was checked in the last month and the delivery charge is known. You check that the money came in, then order." % _concierge_money(CONCIERGE_PAY_NOW),
            "Guests wait for you to send the link, and some won't come back. With OB_CONCIERGE_PAY_NOW=1500 in instance/ob.env, orders up to ₪1,500 get it at once, when the price was checked in the last month and the delivery charge is known. It needs your PayPal.me name too.")
        row(CONCIERGE_PAYPALME, False, "Payment links for orders", "A PayPal link with the right amount is filled in for each quote.",
            "You type a payment link into every quote. With your PayPal.me name (OB_CONCIERGE_PAYPALME) it's filled in for you.", "admin_concierge")
    row(db.execute("SELECT 1 FROM affiliate_rules WHERE active=1 LIMIT 1").fetchone(), False, "Earning from store links", "At least one store's programme is set up.",
        "No store's affiliate programme is set up, so links to stores earn nothing.", "admin_affiliates")
    last = db.execute("SELECT julianday('now') - julianday(MAX(checked_at)) FROM link_checks").fetchone()[0]
    row(last is not None and last <= 35, False, "Store links", "Checked in the last month.", "Not checked in the last month: manage.py check-links.", "admin_links")
    stale = db.execute("SELECT COUNT(*) FROM catalog_items WHERE active=1 AND " + STALE_PRICE_SQL).fetchone()[0]
    row(not stale, False, "Prices", "All checked in the last month.", "%d not checked in the last month: manage.py check-prices." % stale, "admin_prices")
    return out


@app.route("/admin/setup", methods=["GET", "POST"])
@admin_required
def admin_setup():
    """What's ready and what isn't, with a test email to the owner's own address."""
    to = CONCIERGE_TO or NOTIFY_EMAIL
    if request.method == "POST":
        if rate_limited("setup_mail", limit=5, per=600):
            abort(429)
        try:
            text = "If you can read this, the site's emails are working."
            ob_mail.send_now(to, "A test from the site", text, html=ob_mailhtml.safe_html("en", [text]))
            flash("Sent. Look in your inbox, and in spam if it isn't there in a minute.", "ok")
        except Exception as e:  # noqa: BLE001 — whatever the mail server said
            app.logger.warning("setup test email failed: %s", e)
            flash("It couldn't be sent (%s). Check the email details with setup-server." % type(e).__name__, "err")
        return redirect(url_for("admin_setup"))
    rows = setup_rows(get_db())
    return render_template("admin_setup.html", must=[r for r in rows if not r["ok"] and r["must"]],
                           nice=[r for r in rows if not r["ok"] and not r["must"]], good=[r for r in rows if r["ok"]],
                           can_test=ob_mail.configured() and ob_security.valid_email(to))


def admin_team(db):
    """Does more than one person run the site? Until then nobody has to say who has an order."""
    return db.execute("SELECT COUNT(*) FROM admins").fetchone()[0] > 1


@app.route("/admin/messages")
@admin_required
def admin_messages():
    """What people wrote through the contact form: open ones first, the rest folded."""
    rows = get_db().execute("SELECT * FROM messages ORDER BY resolved, id DESC LIMIT 200").fetchall()
    return render_template("admin_messages.html", rows=[r for r in rows if not r["resolved"]],
                           done=[r for r in rows if r["resolved"]])


@app.route("/admin/message/<int:msg_id>/resolve", methods=["POST"])
@admin_required
def admin_msg_resolve(msg_id):
    """Done with a message, or `undo` to open it again."""
    undo = bool(request.form.get("undo"))
    get_db().execute("UPDATE messages SET resolved=?, done_by=? WHERE id=?",
                     (0 if undo else 1, "" if undo else current_admin()["username"], msg_id))
    return redirect(url_for("admin_home" if request.form.get("from") == "home" else "admin_messages"))


# ---- people who help run the site (2026-12-26)
ADMIN_INVITE_DAYS = 7


@app.route("/admin/people", methods=["GET", "POST"])
@admin_required
def admin_people():
    """Who can log in here. The owner makes a one-time link; whoever opens it picks their own name and password."""
    db, link = get_db(), ""
    db.execute("DELETE FROM admin_invites WHERE created_at < datetime('now', ?)", ("-%d days" % ADMIN_INVITE_DAYS,))
    if request.method == "POST":
        do, who = request.form.get("do"), _row_id(request.form.get("id"))
        if do == "invite":
            name = " ".join((request.form.get("name") or "").split())[:60]
            if not name:
                flash("Write their name first.", "err")
                return redirect(url_for("admin_people"))
            token = ob_security.new_token()
            db.execute("INSERT INTO admin_invites (name, token_hash) VALUES (?,?)", (name, ob_security.hash_token(token)))
            session["admin_invite"] = dict(name=name, link=ext_url("admin_join", token=token))
        elif do == "uninvite":
            db.execute("DELETE FROM admin_invites WHERE id=?", (who,))
            flash("That link no longer works.", "ok")
        elif do == "remove":
            row = db.execute("SELECT * FROM admins WHERE id=? AND role='helper'", (who,)).fetchone()
            if row:
                with ob_db.write_txn(db):
                    db.execute("UPDATE concierge_requests SET taken_by='' WHERE taken_by=?", (row["username"],))
                    db.execute("DELETE FROM admins WHERE id=?", (who,))
                flash("%s can't log in any more." % row["username"], "ok")
        return redirect(url_for("admin_people"))
    fresh = session.pop("admin_invite", None)   # the link is shown once: only its hash is kept
    return render_template("admin_people.html", fresh=fresh, days=ADMIN_INVITE_DAYS,
                           people=db.execute("SELECT * FROM admins ORDER BY role DESC, username").fetchall(),
                           invites=db.execute("SELECT * FROM admin_invites ORDER BY id").fetchall())


@app.route("/admin/join/<token>", methods=["GET", "POST"])
def admin_join(token):
    """The invited person picks a user name and a password. The link works once."""
    db = get_db()
    if rate_limited("admin_join", limit=20, per=900, shared=1):
        abort(429)
    row = db.execute("SELECT * FROM admin_invites WHERE token_hash=? AND created_at >= datetime('now', ?)",
                     (ob_security.hash_token(token), "-%d days" % ADMIN_INVITE_DAYS)).fetchone()
    if row is None:
        abort(404)
    name = (request.form.get("username") or "").strip()[:60]
    if request.method == "POST":
        pw = request.form.get("password") or ""
        if not re.fullmatch(r"[\w.-]{2,60}", name):
            flash("Use letters, digits, dots or dashes in your user name, without spaces.", "err")
        elif len(pw) < 12:
            flash("Password must be at least 12 characters", "err")
        elif db.execute("SELECT 1 FROM admins WHERE lower(username)=lower(?)", (name,)).fetchone():
            flash("That user name is taken. Pick another.", "err")
        else:
            pw_hash = generate_password_hash(pw)
            with ob_db.write_txn(db):
                if db.execute("DELETE FROM admin_invites WHERE id=?", (row["id"],)).rowcount:
                    # (a random session_ver: a cookie of someone removed can't fit a new person who picks the same name)
                    db.execute("INSERT INTO admins (username, pw_hash, role, session_ver) VALUES (?,?,'helper',?)",
                               (name, pw_hash, secrets.randbelow(10 ** 9) + 2))
            flash("You're set. Log in with the name and password you just picked.", "ok")
            return redirect(url_for("admin_login"))
    return render_template("admin_join.html", invite=row, name=name or re.sub(r"[^\w.-]+", "", row["name"]).lower())


# a "Price checked <date>" tag older than this is due for a re-check (admin queue + manage.py check)
PRICE_RECHECK_DAYS = 30
STALE_PRICE_SQL = ("price_status='verified' AND (price_checked_at IS NULL OR price_checked_at=''"
                   f" OR date(substr(price_checked_at, 1, 10)) < date('now', '-{PRICE_RECHECK_DAYS} days'))")


@app.route("/admin/catalog")
@admin_required
def admin_catalog():
    db = get_db()
    q = (request.args.get("q") or "").strip()
    cat = request.args.get("cat", "")
    missing_url = request.args.get("missing_url")
    missing_image = request.args.get("missing_image")
    price_status = request.args.get("price_status", "")
    show_inactive = request.args.get("inactive")
    stale = request.args.get("stale")
    sql = "SELECT * FROM catalog_items WHERE 1=1"
    params = []
    if not show_inactive:
        sql += " AND active=1"
    if q:
        sql += " AND (name LIKE ? OR name_he LIKE ? OR seed_key LIKE ?)"
        params += [f"%{q}%", f"%{q}%", f"%{q}%"]
    if cat in CATEGORIES:
        sql += " AND category=?"
        params.append(cat)
    if missing_url:
        sql += " AND url=''"
    if missing_image:
        sql += " AND image=''"
    if stale:
        sql += " AND " + STALE_PRICE_SQL
    if price_status in ("verified", "estimate", "unknown"):
        sql += " AND price_status=?"
        params.append(price_status)
    rows = db.execute(sql + " ORDER BY category, sort", params).fetchall()
    queue_counts = dict(
        missing_url=db.execute("SELECT COUNT(*) FROM catalog_items WHERE active=1 AND url=''").fetchone()[0],
        missing_image=db.execute("SELECT COUNT(*) FROM catalog_items WHERE active=1 AND image=''").fetchone()[0],
        unverified=db.execute(
            "SELECT COUNT(*) FROM catalog_items WHERE active=1 AND price_status!='verified'").fetchone()[0],
        stale=db.execute("SELECT COUNT(*) FROM catalog_items WHERE active=1 AND " + STALE_PRICE_SQL).fetchone()[0],
    )
    return render_template("admin_catalog.html", rows=rows, q=q, cat=cat, price_status=price_status,
                           missing_url=missing_url, missing_image=missing_image, stale=stale,
                           recheck_days=PRICE_RECHECK_DAYS,
                           show_inactive=show_inactive, queue_counts=queue_counts)


CATALOG_PRICE_STATUSES = ("verified", "estimate", "unknown")
CATALOG_KINDS = ("product", "idea")
CATALOG_AVAILABILITY = ("unknown", "in_stock", "backorder", "discontinued")


def _catalog_form_values(f):
    """Shared parse+validate for the catalog admin add/edit form. Returns
    (values_tuple, errors_list)."""
    errors = []
    price = form_price(f.get("price_nis"), 999999)
    sort = (f.get("sort") or "").strip()
    sort = int(sort) if re.fullmatch(r"-?\d{1,5}", sort) else 0
    if (f.get("price_nis") or "").strip() and not ob_money.typed_number(f.get("price_nis")):
        errors.append("Enter the price in shekels, digits only")
    url = (f.get("url") or "").strip()[:500]
    if url and not url.startswith("http"):
        url = "https://" + url
    if url and not valid_http_url(url):
        errors.append("That store link doesn't look like a valid http(s) URL")
    image = (f.get("image") or "").strip()[:500]
    if image and not image.startswith("http"):
        image = "https://" + image
    if image and not valid_http_url(image):
        errors.append("That image link doesn't look like a valid http(s) URL")
    vals = ((f.get("name") or "").strip()[:200], (f.get("name_he") or "").strip()[:200],
            (f.get("brand") or "").strip()[:80],
            f.get("category") if f.get("category") in CATEGORIES else "home",
            price, (f.get("store") or "").strip()[:120], url, image,
            1 if f.get("active") else 0, 1 if f.get("featured") else 0,
            sort,
            f.get("kind") if f.get("kind") in CATALOG_KINDS else "product",
            (f.get("model") or "").strip()[:120], (f.get("variant") or "").strip()[:120],
            (f.get("image_credit") or "").strip()[:200],
            f.get("price_status") if f.get("price_status") in CATALOG_PRICE_STATUSES else "estimate",
            (f.get("price_checked_at") or "").strip()[:20], (f.get("price_source") or "").strip()[:200],
            f.get("availability") if f.get("availability") in CATALOG_AVAILABILITY else "unknown",
            (f.get("notes") or "").strip()[:1000], (f.get("notes_he") or "").strip()[:1000],
            f.get("starter_group") or "", (f.get("model_he") or "").strip()[:160],
            re.sub(r"[^a-z0-9-]+", "-", (f.get("option_group") or "").strip().lower()).strip("-")[:60],
            f.get("tier") if f.get("tier") in ob_db.TIERS else "standard")
    if not vals[0]:
        errors.append("Name is required")
    return vals, errors


@app.route("/admin/catalog/new", methods=["GET", "POST"])
@app.route("/admin/catalog/<int:item_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_catalog_edit(item_id=None):
    db = get_db()
    row = db.execute("SELECT * FROM catalog_items WHERE id=?", (item_id,)).fetchone() if item_id else None
    if item_id and not row:
        abort(404)
    n_registry_refs = db.execute(
        "SELECT COUNT(*) FROM registry_items WHERE catalog_id=?", (item_id or -1,)).fetchone()[0]
    if request.method == "POST":
        vals, errors = _catalog_form_values(request.form)
        for e in errors:
            flash(e, "err")
        if errors:
            pass
        elif row:
            db.execute(
                "UPDATE catalog_items SET name=?, name_he=?, brand=?, category=?, price_nis=?,"
                " store=?, url=?, image=?, active=?, featured=?, sort=?, kind=?, model=?, variant=?,"
                " image_credit=?, price_status=?, price_checked_at=?, price_source=?, availability=?,"
                " notes=?, notes_he=?, starter_group=?, model_he=?, option_group=?, tier=?, updated_at=? WHERE id=?",
                vals + (datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S"), item_id))
            if n_registry_refs:
                flash("Changes here don't rewrite gifts already copied to registries — "
                      "run `manage.py refresh-registry-links` to push url/image/store/brand out.", "ok")
            return redirect(url_for("admin_catalog"))
        else:
            db.execute(
                "INSERT INTO catalog_items (name, name_he, brand, category, price_nis, store, url,"
                " image, active, featured, sort, kind, model, variant, image_credit, price_status,"
                " price_checked_at, price_source, availability, notes, notes_he, starter_group, model_he, option_group, tier, seed_key)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", vals + (None,))
            return redirect(url_for("admin_catalog"))
    return render_template("admin_catalog_form.html", row=row, n_registry_refs=n_registry_refs)


@app.route("/admin/catalog/<int:item_id>/delete", methods=["POST"])
@admin_required
def admin_catalog_delete(item_id):
    """"Retire" — soft-delete (active=0) unless nothing references it, in
    which case a hard delete is safe."""
    db = get_db()
    n_refs = db.execute("SELECT COUNT(*) FROM registry_items WHERE catalog_id=?", (item_id,)).fetchone()[0]
    if n_refs:
        db.execute("UPDATE catalog_items SET active=0 WHERE id=?", (item_id,))
    else:
        db.execute("DELETE FROM catalog_items WHERE id=?", (item_id,))
    return redirect(url_for("admin_catalog"))


@app.route("/admin/catalog.csv")
@admin_required
def admin_catalog_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    cols = ("seed_key", "id", "name", "name_he", "brand", "category", "price_nis", "store", "url",
           "image", "kind", "active", "featured", "sort", "price_status", "price_checked_at",
           "price_source", "starter_group", "option_group", "tier")
    w.writerow(cols)
    for r in get_db().execute("SELECT * FROM catalog_items ORDER BY category, sort"):
        w.writerow([csv_safe(r[c]) for c in cols])
    resp = app.response_class(buf.getvalue(), mimetype="text/csv")
    resp.headers["Content-Disposition"] = "attachment; filename=catalog.csv"
    resp.headers["Cache-Control"] = "no-store"
    return resp


_CSV_IMPORT_FIELDS = ("name", "name_he", "brand", "category", "price_nis", "store", "url", "image",
                      "kind", "active", "featured", "sort", "price_status", "price_checked_at",
                      "price_source", "starter_group", "option_group", "tier")


@app.route("/admin/catalog/import", methods=["GET", "POST"])
@admin_required
def admin_catalog_import():
    """CSV import matched by seed_key (falls back to id). Always shows a
    dry-run diff first; only writes on a second POST with mode=apply and the
    same re-uploaded file (nothing is trusted from a hidden/session payload)."""
    if request.method != "POST":
        return render_template("admin_catalog_import.html", diffs=None)
    db = get_db()
    file = request.files.get("file")
    if not file or not file.filename:
        flash("Choose a CSV file", "err")
        return render_template("admin_catalog_import.html", diffs=None)
    mode = request.form.get("mode", "preview")
    text = file.stream.read().decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    diffs, errors = _catalog_csv_diff(db, reader, write=(mode == "apply"))
    if mode == "apply":
        flash(f"Applied {len(diffs)} field change(s).", "ok")
        return redirect(url_for("admin_catalog"))
    return render_template("admin_catalog_import.html", diffs=diffs, errors=errors,
                           filename=file.filename)


def _catalog_csv_diff(db, reader, write):
    """Parse+validate a catalog CSV against the DB by seed_key (falls back to
    id). Always computes the full diff; only writes when `write` is True —
    keeps the dry-run path free of any transaction/rollback trickery."""
    diffs, errors = [], []

    def _apply(rows):
        for i, row, existing, sets, params in rows:
            if sets:
                db.execute(f"UPDATE catalog_items SET {', '.join(sets)} WHERE id=?",
                          params + [existing["id"]])

    pending = []
    for i, row in enumerate(reader, start=2):
        key = (row.get("seed_key") or "").strip()
        rid = (row.get("id") or "").strip()
        existing = None
        if key:
            existing = db.execute("SELECT * FROM catalog_items WHERE seed_key=?", (key,)).fetchone()
        elif rid:
            existing = db.execute("SELECT * FROM catalog_items WHERE id=?", (rid,)).fetchone()
        if not existing:
            errors.append(f"Row {i}: no match for seed_key={key!r} id={rid!r}")
            continue
        url = (row.get("url") or "").strip()
        if url and not valid_http_url(url):
            errors.append(f"Row {i} ({existing['name']}): invalid url {url!r}")
            continue
        sets, params = [], []
        for field in _CSV_IMPORT_FIELDS:
            if field not in row:
                continue
            new_val = row[field]
            if field in ("price_nis", "sort"):
                try:
                    new_val = int(new_val or 0)
                except ValueError:
                    continue
                if field == "price_nis" and new_val < 0:
                    errors.append(f"Row {i} ({existing['name']}): negative price {new_val} skipped")
                    continue
            elif field in ("active", "featured"):
                new_val = 1 if str(new_val).strip() in ("1", "true", "True") else 0
            elif field == "tier":
                new_val = new_val.strip().lower() if new_val.strip().lower() in ob_db.TIERS else "standard"
            elif field == "option_group":
                new_val = re.sub(r"[^a-z0-9-]+", "-", new_val.strip().lower()).strip("-")[:60]
            old_val = existing[field] if field in existing.keys() else None
            if old_val != new_val:
                diffs.append((existing["id"], existing["name"], field, old_val, new_val))
                sets.append(f"{field}=?")
                params.append(new_val)
        pending.append((i, row, existing, sets, params))
    if write:
        with ob_db.write_txn(db):
            _apply(pending)
    return diffs, errors


@app.route("/admin/ads", methods=["GET", "POST"])
@admin_required
def admin_ads():
    db = get_db()
    if request.method == "POST":
        title = (request.form.get("title") or "").strip()[:200]
        urls = {}
        for field in ("link_url", "image"):
            u = (request.form.get(field) or "").strip()[:500]
            if u and not u.startswith(("http://", "https://")):
                u = "https://" + u  # "example.com" would otherwise be a link into our own site
            if u and not valid_http_url(u):
                flash(f"That {'link' if field == 'link_url' else 'image'} URL doesn't look valid"
                      " — the ad was not saved.", "err")
                return redirect(url_for("admin_ads"))
            urls[field] = u
        if title:
            db.execute("INSERT INTO ads (title, body, image, link_url) VALUES (?,?,?,?)",
                       (title, (request.form.get("body") or "").strip()[:500],
                        urls["image"], urls["link_url"]))
        return redirect(url_for("admin_ads"))
    rows = db.execute("SELECT * FROM ads ORDER BY created_at DESC").fetchall()
    return render_template("admin_ads.html", rows=rows)


@app.route("/admin/ads/<int:ad_id>/toggle", methods=["POST"])
@admin_required
def admin_ad_toggle(ad_id):
    get_db().execute("UPDATE ads SET active = 1 - active WHERE id=?", (ad_id,))
    return redirect(url_for("admin_ads"))


@app.route("/admin/ads/<int:ad_id>/delete", methods=["POST"])
@admin_required
def admin_ad_delete(ad_id):
    get_db().execute("DELETE FROM ads WHERE id=?", (ad_id,))
    return redirect(url_for("admin_ads"))


def _outbound_click_hosts(db):
    """Outbound store clicks grouped by destination hostname (catalog + registry
    items), each with the affiliate rule that covers it, if any."""
    rules = db.execute("SELECT * FROM affiliate_rules ORDER BY active DESC, id").fetchall()
    totals = {}
    for table in ("catalog_items", "registry_items"):
        for r in db.execute(f"SELECT url, clicks FROM {table} WHERE url != '' AND clicks > 0"):
            try:
                host = (urlsplit(r["url"]).hostname or "").lower()
            except ValueError:
                continue
            if host.startswith("www."):
                host = host[4:]
            if host:
                totals[host] = totals.get(host, 0) + (r["clicks"] or 0)
    out = []
    for host, n in sorted(totals.items(), key=lambda kv: (-kv[1], kv[0])):
        rule = next((x for x in rules if ob_affiliate.host_matches(host, x["host"])), None)
        out.append(dict(host=host, clicks=n, rule=rule))
    return out


def _render_affiliates(test_url="", test_result=None):
    db = get_db()
    rows = db.execute("SELECT * FROM affiliate_rules ORDER BY active DESC, host").fetchall()
    return render_template("admin_affiliates.html", rows=rows, hosts=_outbound_click_hosts(db),
                           test_url=test_url, test_result=test_result, quick=QUICK_AFFILIATES)


def _affiliate_direct(kind):
    """The "Link directly" checkbox; only a 'param' rule can be linked directly."""
    return 1 if kind == "param" and request.form.get("direct") else 0


def _affiliate_form_values():
    return ob_affiliate.validate_rule(request.form.get("host"), request.form.get("kind"),
                                      request.form.get("param"), request.form.get("value"))


@app.route("/admin/affiliates", methods=["GET", "POST"])
@admin_required
def admin_affiliates():
    if request.method == "POST":
        db = get_db()
        try:
            host, kind, param, value = _affiliate_form_values()
        except ValueError as e:
            flash(f"Rule not saved: {e}", "err")
            return redirect(url_for("admin_affiliates"))
        label = (request.form.get("label") or "").strip()[:80]
        if db.execute("SELECT 1 FROM affiliate_rules WHERE host=?", (host,)).fetchone():
            flash(f"There is already a rule for {host}: edit it instead.", "err")
        else:
            db.execute("INSERT INTO affiliate_rules (host, kind, param, value, label, direct) VALUES (?,?,?,?,?,?)",
                       (host, kind, param, value, label, _affiliate_direct(kind)))
            flash("Rule added.", "ok")
        return redirect(url_for("admin_affiliates"))
    return _render_affiliates()


# Programs the quick form offers (host -> label). "other" takes a typed host.
QUICK_AFFILIATES = (("wise.com", "Wise (Partnerize)"), ("remitly.com", "Remitly (Impact)"),
                    ("ksp.co.il", "KSP (own program)"), ("judaicawebstore.com", "Judaica WebStore (own program)"))


@app.route("/admin/affiliates/quick", methods=["POST"])
@admin_required
def admin_affiliates_quick():
    """Paste one tracking link from a network's dashboard; the rule (and its {url} template) is built for you.
    An existing rule for that store is replaced, since pasting a new link is how you update it."""
    store = (request.form.get("store") or "").strip().lower()
    if store == "other":
        store = (request.form.get("other_host") or "").strip().lower()
    label = dict(QUICK_AFFILIATES).get(store, store)
    try:
        kind, param, value = ob_affiliate.rule_from_tracking_link(request.form.get("link"), store)
        host, kind, param, value = ob_affiliate.validate_rule(store, kind, param, value)
    except ValueError as e:
        flash(f"Link not saved: {e}", "err")
        return redirect(url_for("admin_affiliates"))
    db = get_db()
    if db.execute("SELECT 1 FROM affiliate_rules WHERE host=?", (host,)).fetchone():
        db.execute("UPDATE affiliate_rules SET kind=?, param=?, value=?, label=?, direct=0, active=1 WHERE host=?",
                   (kind, param, value, label, host))
        flash(f"Updated the rule for {host}. Try it with the tester below.", "ok")
    else:
        db.execute("INSERT INTO affiliate_rules (host, kind, param, value, label, direct) VALUES (?,?,?,?,?,0)",
                   (host, kind, param, value, label))
        flash(f"Added a rule for {host}. Try it with the tester below.", "ok")
    return redirect(url_for("admin_affiliates"))


@app.route("/admin/affiliates/test", methods=["POST"])
@admin_required
def admin_affiliates_test():
    u = (request.form.get("test_url") or "").strip()[:500]
    if u and not u.startswith(("http://", "https://")):
        u = "https://" + u
    result = None
    if u:
        if not valid_http_url(u):
            result = dict(error="That doesn't look like a valid store URL.")
        else:
            rules = get_db().execute("SELECT * FROM affiliate_rules WHERE active=1").fetchall()
            final, rule_id = ob_affiliate.tag_url(u, rules)
            if rule_id is not None and not valid_http_url(final):
                result = dict(error="The tagged URL would be invalid, so visitors get the plain link.")
            else:
                rule = next((r for r in rules if r["id"] == rule_id), None)
                result = dict(final=final, rule=rule)
    return _render_affiliates(test_url=u, test_result=result)


@app.route("/admin/affiliates/<int:rule_id>/edit", methods=["POST"])
@admin_required
def admin_affiliate_edit(rule_id):
    db = get_db()
    try:
        host, kind, param, value = _affiliate_form_values()
    except ValueError as e:
        flash(f"Rule not saved: {e}", "err")
        return redirect(url_for("admin_affiliates"))
    if db.execute("SELECT 1 FROM affiliate_rules WHERE host=? AND id!=?", (host, rule_id)).fetchone():
        flash(f"There is already a rule for {host}.", "err")
        return redirect(url_for("admin_affiliates"))
    db.execute("UPDATE affiliate_rules SET host=?, kind=?, param=?, value=?, label=?, direct=? WHERE id=?",
               (host, kind, param, value, (request.form.get("label") or "").strip()[:80],
                _affiliate_direct(kind), rule_id))
    flash("Rule saved.", "ok")
    return redirect(url_for("admin_affiliates"))


@app.route("/admin/affiliates/<int:rule_id>/toggle", methods=["POST"])
@admin_required
def admin_affiliate_toggle(rule_id):
    get_db().execute("UPDATE affiliate_rules SET active = 1 - active WHERE id=?", (rule_id,))
    return redirect(url_for("admin_affiliates"))


@app.route("/admin/affiliates/<int:rule_id>/delete", methods=["POST"])
@admin_required
def admin_affiliate_delete(rule_id):
    get_db().execute("DELETE FROM affiliate_rules WHERE id=?", (rule_id,))
    return redirect(url_for("admin_affiliates"))


# ---------------------------------------------------------------- admin insights (read-only business view)
INSIGHT_ENDPOINT_NAMES = {
    "index": "Home", "catalog_page": "Catalog", "registry": "Registry pages (guest view)",
    "sample": "Sample registry", "how": "How it works", "about": "About",
    "find": "Find a registry", "advertise": "Advertise", "privacy": "Privacy", "terms": "Terms", "accessibility": "Accessibility statement",
    "contact": "Contact", "guides": "Guides index", "guide": "Guide articles",
    "gift_ideas": "Gift ideas", "catalog_item": "Item pages", "gift_category": "Category pages", "gift_type": "Pages of one type of gift",
    "sets_index": "Gift sets", "gift_set": "Gift set pages",
    "setup_cost": "Setup cost calculator", "checklist_page": "New home checklist", "list_quiz": "Build my list quiz",
    "compare_index": "Compare index", "compare_group": "Comparison pages",
    "search_page": "Search", "card_page": "Card maker",
    "together_index": "Give with friends (landing)", "send_page": "Send a gift (landing)", "send_item": "Send a gift (item pages)",
    "collections_index": "Collections index", "collection_page": "Collection pages",
}


def insights_days(raw):
    """?days= value -> 7, 30, 90 or None (all time); anything else is 30."""
    raw = (raw or "").strip().lower()
    if raw == "all":
        return None
    return int(raw) if raw in ("7", "30", "90") else 30


def _pct(part, whole):
    """Whole-number percentage, or None when there is nothing to divide by."""
    return round(part * 100 / whole) if whole else None


def insights_data(db, days=30, today=None):
    """Everything the /admin/insights page and `manage.py insights` show. Needs only a DB handle
    (no request). days=None means all time (no previous-period figures). Daily funnel_events
    are compared with the equally long period before; table counts use created_at."""
    today = today or datetime.now(timezone.utc).date()
    since = (today - timedelta(days=days - 1)).isoformat() if days else ""
    prev_since = (today - timedelta(days=2 * days - 1)).isoformat() if days else None
    d = dict(days=days, since=since, today=today.isoformat())

    def ev(names, lo, hi=None):
        sql = f"SELECT COALESCE(SUM(n),0) FROM funnel_events WHERE name IN ({','.join('?' * len(names))})"
        args = list(names)
        if lo:
            sql += " AND day>=?"
            args.append(lo)
        if hi:
            sql += " AND day<?"
            args.append(hi)
        return db.execute(sql, args).fetchone()[0]

    def pair(*names):
        """(this period, previous period or None)"""
        return ev(names, since), (ev(names, prev_since, since) if days else None)

    def views(lo, hi=None):
        sql = "SELECT name, SUM(n) AS n FROM funnel_events WHERE name LIKE 'view:%'"
        args = []
        if lo:
            sql += " AND day>=?"
            args.append(lo)
        if hi:
            sql += " AND day<?"
            args.append(hi)
        return {r["name"][5:]: r["n"] for r in db.execute(sql + " GROUP BY name", args)}

    def made(table, extra=""):
        sql = f"SELECT COUNT(*) FROM {table} WHERE substr(created_at,1,10)>=?{extra}"
        return db.execute(sql, (since,)).fetchone()[0]

    # 1. visitors and pages
    cur_v = views(since)
    prev_v = views(prev_since, since) if days else {}
    d["views_total"] = sum(cur_v.values())
    d["views_prev"] = sum(prev_v.values()) if days else None
    d["top_pages"] = [dict(name=INSIGHT_ENDPOINT_NAMES.get(k, k), n=n, prev=(prev_v.get(k, 0) if days else None))
                      for k, n in sorted(cur_v.items(), key=lambda kv: (-kv[1], kv[0]))[:10]]
    d["key_pages"] = [dict(name=INSIGHT_ENDPOINT_NAMES[k], n=cur_v.get(k, 0), prev=(prev_v.get(k, 0) if days else None))
                      for k in ("checklist_page", "gift_ideas", "guides", "guide", "catalog_item", "gift_category")]

    # 2. couples funnel (cohorts by created_at, each step a subset of the one before)
    regs = db.execute(
        "SELECT r.id, (r.views>0 OR COALESCE(r.preferences_json,'') LIKE '%\"shared_at\"%') AS shared,"
        " (SELECT COUNT(*) FROM registry_items i WHERE i.registry_id=r.id AND i.archived=0) AS n_items,"
        " EXISTS(SELECT 1 FROM claims c WHERE c.registry_id=r.id AND c.status!='cancelled') AS has_claim"
        " FROM registries r WHERE substr(r.created_at,1,10)>=?", (since,)).fetchall()
    five = [r for r in regs if r["n_items"] >= 5]
    shared = [r for r in five if r["shared"]]
    reserved = [r for r in shared if r["has_claim"]]
    steps = [("Signed up", made("users"), pair("signup")),
             ("Created a registry", len(regs), pair("registry_created")),
             ("Has 5+ gifts", len(five), pair("first_gifts")),
             ("Shared it", len(shared), pair("share_click")),
             ("Got a first reservation", len(reserved), pair("reservation"))]
    d["funnel"] = [dict(label=label, n=n, pct=(_pct(n, steps[i - 1][1]) if i else None), ev=e[0], ev_prev=e[1])
                   for i, (label, n, e) in enumerate(steps)]

    # 3. guests
    live = "status IN ('reserved','reported','received')"
    cl = {}
    for kind in ("item", "cash", "chip"):
        row = db.execute(
            f"SELECT COUNT(*) AS n,"
            f" COALESCE(SUM(CASE WHEN status='reserved' THEN amount_minor END),0) AS pledged,"
            f" COALESCE(SUM(CASE WHEN status='reported' THEN amount_minor END),0) AS reported,"
            f" COALESCE(SUM(CASE WHEN status='received' THEN amount_minor END),0) AS received"
            f" FROM claims WHERE kind=? AND {live} AND substr(created_at,1,10)>=?"
            f" AND COALESCE(currency,'ILS')='ILS'", (kind, since)).fetchone()
        cl[kind] = dict(n=row["n"], pledged=row["pledged"] // 100, reported=row["reported"] // 100,
                        received=row["received"] // 100)
    active_regs = db.execute(
        f"SELECT COUNT(DISTINCT registry_id) FROM claims WHERE kind='item' AND {live}"
        " AND substr(created_at,1,10)>=?", (since,)).fetchone()[0]
    d["guests"] = dict(
        reservations=cl["item"]["n"], cash=cl["cash"], chip=cl["chip"], brachos=made("brachos"),
        active_registries=active_regs,
        # "Sending from the US?": how often guests pressed "Show the details", and how many couples added them
        us_shown=pair("us_details_shown"),
        us_registries=db.execute("SELECT COUNT(*) FROM registries WHERE COALESCE(us_holder,'')!=''").fetchone()[0],
        avg_per_registry=round(cl["item"]["n"] / active_regs, 1) if active_regs else 0)

    # 4. store clicks
    hosts = _outbound_click_hosts(db)
    total_c = sum(h["clicks"] for h in hosts)
    covered = sum(h["clicks"] for h in hosts if h["rule"] is not None and h["rule"]["active"])
    top_items = db.execute(
        "SELECT id, name, clicks FROM catalog_items WHERE clicks>0 ORDER BY clicks DESC, name LIMIT 10").fetchall()
    d["clicks"] = dict(
        period=pair("handoff_click"), tagged=pair("handoff_click_tagged"), transfer=pair("transfer_click"),
        transfer_couple=pair("transfer_click_couple"),
        hosts=hosts[:10], lifetime=total_c, covered=covered, covered_pct=_pct(covered, total_c),
        top_items=[dict(id=r["id"], name=r["name"], clicks=r["clicks"]) for r in top_items])

    # 5. catalog health
    def n(where):
        return db.execute(f"SELECT COUNT(*) FROM catalog_items WHERE active=1{where}").fetchone()[0]
    rules = db.execute("SELECT host FROM affiliate_rules WHERE active=1").fetchall()
    bare = set()
    for r in db.execute("SELECT url FROM catalog_items WHERE active=1 AND url!=''"):
        try:
            host = (urlsplit(r["url"]).hostname or "").lower()
        except ValueError:
            continue
        host = host[4:] if host.startswith("www.") else host
        if host and not any(ob_affiliate.host_matches(host, x["host"]) for x in rules):
            bare.add(host)
    d["catalog"] = dict(
        active=n(""), with_link=n(" AND url!=''"), verified=n(" AND price_status='verified'"),
        stale=n(" AND " + STALE_PRICE_SQL), zero_clicks=n(" AND COALESCE(clicks,0)=0"),
        hosts_without_rule=len(bare), price_check=ob_pricecheck.last_run_summary(db),
        requests_new=db.execute("SELECT COUNT(*) FROM product_requests WHERE status='new'").fetchone()[0],
        concierge_new=db.execute("SELECT COUNT(*) FROM concierge_requests WHERE status='new'").fetchone()[0])

    # 6. mail
    counts = ob_mail.outbox_counts(db)
    d["mail"] = dict(queued=counts.get("queued", 0), failed=counts.get("failed", 0),
                     smtp=ob_mail.configured())
    return d


@app.route("/admin/insights")
@admin_required
def admin_insights():
    days = insights_days(request.args.get("days"))
    return render_template("admin_insights.html", d=insights_data(get_db(), days),
                           choice=("all" if days is None else str(days)))


@app.route("/admin/links")
@admin_required
def admin_links():
    """Latest `manage.py check-links` results: broken first, then moved, refused, error. Reads the link_checks
    table only - a web request never contacts a store."""
    db = get_db()
    broken_only = request.args.get("broken") == "1"
    return render_template("admin_links.html", rows=ob_linkcheck.latest(db, broken_only=broken_only),
                           broken_only=broken_only, counts=ob_linkcheck.counts(db),
                           last=ob_linkcheck.last_run(db), no_fetch=sorted(ob_pricecheck.NO_FETCH_HOSTS))


@app.route("/admin/prices")
@admin_required
def admin_prices():
    """Results of the last `manage.py check-prices` runs. Reads the price_checks log only -
    a web request never fetches anything from a store."""
    db = get_db()
    status = request.args.get("status", "")
    store = request.args.get("store", "")
    rows = ob_pricecheck.latest_checks(db)
    stores = sorted({r["host"] for r in rows})
    shown = [r for r in rows if (not status or r["status"] == status) and (not store or r["host"] == store)]
    hosts = ob_pricecheck.active_hosts(db)
    return render_template(
        "admin_prices.html", rows=shown, status=status, store=store, stores=stores,
        statuses=ob_pricecheck.STATUSES[:-1], last=ob_pricecheck.last_run_summary(db),
        read_hosts=sorted(h for h in hosts if h not in ob_pricecheck.NO_FETCH_HOSTS),
        skipped_hosts=sorted(h for h in hosts if h in ob_pricecheck.NO_FETCH_HOSTS),
        no_fetch_why=ob_pricecheck.NO_FETCH_WHY,
        n_unchanged=sum(1 for r in rows if r["status"] in ob_pricecheck.APPLICABLE and not r["applied"]),
        today=datetime.now(timezone.utc).date().isoformat())


def _prices_flash(counts):
    msg = "Applied %d." % counts["applied"]
    skipped = counts["already"] + counts["not-applicable"] + counts["stale"]
    if skipped:
        msg += " Not applied: %d (already applied, not applicable, or the price moved since the check)." % skipped
    flash(msg, "ok" if counts["applied"] else "err")


@app.route("/admin/prices/<int:check_id>/apply", methods=["POST"])
@admin_required
def admin_prices_apply(check_id):
    counts, _ = ob_pricecheck.apply_rows(get_db(), [check_id])
    _prices_flash(counts)
    return redirect(url_for("admin_prices"))


@app.route("/admin/prices/apply-all", methods=["POST"])
@admin_required
def admin_prices_apply_all():
    db = get_db()
    ids = [r["id"] for r in ob_pricecheck.latest_checks(db)
           if r["status"] in ob_pricecheck.APPLICABLE and not r["applied"]]
    counts, _ = ob_pricecheck.apply_rows(db, ids)
    _prices_flash(counts)
    return redirect(url_for("admin_prices"))


@app.route("/admin/password", methods=["GET", "POST"])
@admin_required
def admin_password():
    admin_row = current_admin()
    if request.method == "GET":
        return render_template("admin_password.html")
    if rate_limited("admin_reauth", limit=8, per=900, shared=1):
        abort(429)
    cur_pw = request.form.get("current_password") or ""
    pw = request.form.get("password") or ""
    if not check_password_hash(admin_row["pw_hash"], cur_pw):
        flash("Current password is wrong", "err")
    elif len(pw) < 12:
        flash("Password must be at least 12 characters", "err")
    else:
        db = get_db()
        with ob_db.write_txn(db):
            db.execute("UPDATE admins SET pw_hash=?, session_ver=session_ver+1 WHERE username=?",
                      (generate_password_hash(pw), admin_row["username"]))
            session["admin_sv"] = db.execute("SELECT session_ver FROM admins WHERE username=?",
                                             (admin_row["username"],)).fetchone()[0]
        flash("Password updated", "ok")
    return redirect(url_for("admin_password"))


@app.route("/admin/outbox")
@admin_required
def admin_outbox():
    db = get_db()
    rows = db.execute("SELECT * FROM mail_outbox ORDER BY created_at DESC LIMIT 50").fetchall()
    masked = [dict(r, to_addr=_mask_email(r["to_addr"])) for r in rows]
    return render_template("admin_outbox.html", rows=masked, mail_stats=ob_mail.outbox_counts(db))


def _mask_email(addr):
    """a***@x.com — admin_outbox never shows a full address (see PROJECT_KNOWLEDGE.md)."""
    if not addr or "@" not in addr:
        return "***"
    local, _, domain = addr.partition("@")
    return (local[:1] or "*") + "***@" + domain


MAIL_PREVIEW_KINDS = [
    ("reserved_item", "Couple: a gift was reserved"), ("reserved_cash", "Couple: a gift reserved, guest will send money"),
    ("reserved_chip", "Couple: a chip-in was pledged"), ("reported", "Couple: guest says the gift is on its way"),
    ("order_sent", "Couple: we ordered a guest's gift"),
    ("cash", "Couple: a cash gift was sent"), ("bracha", "Couple: a bracha arrived"),
    ("member_joined", "Owner: a helper joined"), ("owner_moved", "New owner: ownership moved to you"),
    ("guest_manage", "Guest: reservation with a store link"), ("guest_cash", "Guest: cash gift thank-you"),
    ("guest_received", "Guest: your gift arrived"), ("guest_released", "Guest: reservation released"),
    ("remind", "Guest: gentle reminder"), ("hold_ending", "Guest: the reservation is about to run out"),
    ("reset", "Password reset"), ("paylinks", "Payment links changed"),
    ("digest", "Weekly summary"), ("contact", "Site owner: contact message"),
]


def _mail_preview_html(db, kind, lang):
    """The designed HTML of one email type filled with sample data (nothing is sent or stored)."""
    he = lang == "he"
    pic = db.execute("SELECT * FROM catalog_items WHERE image LIKE 'https://%' ORDER BY id LIMIT 1").fetchone()
    row = dict(pic) if pic else {"name": "Electric kettle", "name_he": "קומקום חשמלי", "image": "", "store": "KSP"}
    store = (row.get("store") or "KSP").strip() or "KSP"
    iname = row["name_he"] if he and row.get("name_he") else row["name"]
    guest, couple, title = ("דינה" if he else "Aunt Malka"), ("דינה ויוסי" if he else "Dina & Yossi"), ("הבית שלנו" if he else "Our Home")
    dash, reg_link = ext_url("dashboard"), ext_url("registry", slug="sample") + ("?lang=he" if he else "")
    gm = "מזל טוב מכולנו!" if he else "Mazel tov from all of us!"
    kw = dict(name=guest, item=iname, title=title, couple=couple, link=reg_link, msg=_t("mail_reserved_msg", lang).format(msg=gm),
              note=(_t("mail_released_else", lang).format(link=reg_link) if kind == "guest_released"
                    else _t("mail_reported_note", lang).format(note=gm)), amount=ob_money.fmt_minor(18000, "ILS", lang),
              message=gm, email="helper@example.com", line=tf("dash_order_made", lang, store=store))
    if kind in ("reserved_item", "reserved_cash", "reserved_chip", "reported", "order_sent", "cash", "bracha", "member_joined", "owner_moved"):
        key = {"reserved_item": "mail_reserved_item", "reserved_cash": "mail_reserved_cash", "reserved_chip": "mail_reserved_chip",
               "reported": "mail_reported", "order_sent": "mail_order_sent", "cash": "mail_cash", "bracha": "mail_bracha",
               "member_joined": "mail_member_joined", "owner_moved": "mail_owner_moved"}[kind]
        footer = _t("mail_owner_footer", lang).format(link=dash)
        body = _t(key + "_body", lang).format(**kw) + "\n\n" + footer
        has_item = kind in ("reserved_item", "reserved_cash", "reserved_chip", "reported", "order_sent")
        return mail_html(lang, body, button=(_t("mail_btn_dashboard", lang), dash), footer=footer,
                         item=row if has_item else None, typed=(guest, iname, gm, title))
    if kind in ("guest_received", "guest_released", "guest_cash"):
        body = _t({"guest_received": "mail_guest_received_body", "guest_released": "mail_guest_released_body",
                   "guest_cash": "mail_guest_cash_body"}[kind] + "", lang).format(**kw)
        if kind == "guest_cash":
            gl = ext_url("guest_manage", token="sample")
            body = _t("mail_guest_cash_body", lang).format(couple=couple, link=gl)
            return mail_html(lang, body, button=(_t("mail_btn_gift_page", lang), gl), typed=(couple,))
        btn = (_t("mail_btn_registry", lang), reg_link) if reg_link in body else None
        return mail_html(lang, body, button=btn, item=row, typed=(couple, iname, title))
    if kind == "guest_manage":
        gl, sl = ext_url("guest_manage", token="sample"), ext_url("go_item", item_id=1)
        store_part = f" ב-{store}" if he else f" from {store}"
        nxt = _t("mail_guest_next_store", lang).format(
            store_part=store_part, store_link=sl,
            address=_t("mail_guest_address", lang).format(address="Nachal Dolev 12, Ramat Beit Shemesh"))
        held = _t("mail_guest_held", lang).format(date=format_date("2026-12-25", lang))
        body = _t("mail_guest_manage_body", lang).format(next=nxt, held=held, couple=couple, item=iname, link=gl)
        return mail_html(lang, body, button=[(_t("mail_btn_store", lang).format(store=store), sl),
                                             (_t("mail_btn_gift_page", lang), gl)], item=row, typed=(couple, iname, store))
    if kind == "remind":
        gl = ext_url("guest_manage", token="sample")
        body = _t("mail_remind_body", lang).format(item=iname, title=title, link=reg_link, page=gl,
                                                    until=format_date("2026-12-25", lang), longer=_t("mail_remind_longer", lang))
        return mail_html(lang, body, button=(_t("mail_btn_gift_page", lang), gl), item=row, typed=(iname, title))
    if kind == "hold_ending":
        gl = ext_url("guest_manage", token="sample")
        body = _t("mail_hold_ending_body", lang).format(
            couple=couple, item=iname,
            note=_t("mail_hold_ending_note", lang).format(until=format_date("2026-12-25", lang), page=gl))
        return mail_html(lang, body, button=(_t("mail_btn_gift_page", lang), gl), item=row, typed=(iname, couple))
    if kind == "reset":
        rl = ext_url("reset_password", token="sample")
        return mail_html(lang, _t("mail_reset_body", lang).format(link=rl), button=(_t("mail_btn_reset", lang), rl))
    if kind == "paylinks":
        cl = ext_url("contact")
        body = _t("mail_paylinks_body", lang).format(links="https://paypal.me/sample", contact=cl)
        return mail_html(lang, body, button=(_t("mail_btn_contact", lang), cl))
    if kind == "digest":
        lines = [tf("digest_new_gifts", lang, n=3), _t("digest_brachos_one", lang), tf("digest_confirm", lang, n=2)]
        off = tf("digest_off", lang, link=ext_url("digest_off", token="sample"))
        return ob_mailhtml.safe_html(
            lang, [_t("digest_intro", lang) + " " + tf("digest_days", lang, n=12), "\n".join("• " + x for x in lines)],
            button=[(_t("mail_btn_dashboard", lang), dash), (_t("mail_btn_thanks", lang), ext_url("dashboard_thanks"))],
            footer=off)
    if kind == "contact":
        return ob_mailhtml.safe_html(
            "en", ["From: Rivka Levi <rivka@example.com>", "Hi, how do I add a gift from a store you don't list?"],
            button=(_t("mail_btn_admin", "en"), ext_url("admin_home")))
    return None


@app.route("/admin/mail-preview")
@admin_required
def admin_mail_preview():
    return render_template("admin_mail_preview.html", kinds=MAIL_PREVIEW_KINDS)


@app.route("/admin/mail-preview/<kind>")
@admin_required
def admin_mail_preview_kind(kind):
    if kind not in dict(MAIL_PREVIEW_KINDS):
        abort(404)
    lang = "he" if request.args.get("lang") == "he" else "en"
    html = _mail_preview_html(get_db(), kind, lang)
    if not html:
        abort(404)
    resp = app.make_response(html)
    resp.headers["Content-Type"] = "text/html; charset=utf-8"
    resp.headers["X-Robots-Tag"] = "noindex"
    return resp


@app.route("/admin/outbox/<int:mail_id>/retry", methods=["POST"])
@admin_required
def admin_outbox_retry(mail_id):
    db = get_db()
    row = db.execute("SELECT about FROM mail_outbox WHERE id=? AND status='failed'", (mail_id,)).fetchone()
    if row is not None and not ob_mail.still_due(db, row["about"]):
        with ob_db.write_txn(db):
            db.execute("UPDATE mail_outbox SET status='dropped', last_error='NoLongerDue' WHERE id=?", (mail_id,))
        flash("Not sent: the gift it's about isn't reserved any more, or the registry is hidden or closed.", "err")
        return redirect(url_for("admin_outbox"))
    with ob_db.write_txn(db):
        db.execute(
            "UPDATE mail_outbox SET status='queued', next_attempt_at=datetime('now') WHERE id=? AND status='failed'",
            (mail_id,))
    return redirect(url_for("admin_outbox"))


@app.route("/admin/backup.db")
@admin_required
def admin_backup_download():
    import tempfile
    fd, tmp_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        ob_db.backup(DB_PATH, tmp_path)
        return app.response_class(
            Path(tmp_path).read_bytes(), mimetype="application/octet-stream",
            headers={"Content-Disposition": "attachment; filename=ourbayis-backup.db",
                    "Cache-Control": "no-store"})
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


# ---------------------------------------------------------------- misc
@app.route("/favicon.ico")
def favicon():
    # browsers and search crawlers ask for /favicon.ico at the root regardless of <link rel=icon>
    resp = app.send_static_file("favicon.ico")
    resp.headers["Cache-Control"] = "public, max-age=604800"
    return resp


@app.route("/robots.txt")
def robots():
    resp = app.response_class(
        "User-agent: *\nDisallow: /admin\nDisallow: /dashboard\nDisallow: /g/\nDisallow: /b/\nDisallow: /q/\nDisallow: /go/\nDisallow: /o/\n"
        f"Sitemap: {ext_url('sitemap')}\n", mimetype="text/plain")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


# Public pages listed in /llms.txt (2026-12-30 search audit), with the nav label each one already has.
LLMS_PAGES = (("how", "nav_how"), ("catalog_page", "nav_catalog"), ("gift_ideas", "nav_ideas"),
              ("checklist_page", "ck_title"), ("send_page", "nav_send"), ("guides", "guides_title"),
              ("find", "nav_find"), ("about", "nav_about"))


@app.route("/llms.txt")
def llms_txt():
    """Plain-text map of the site for AI search and answer tools (2026-12-30). Built from the
    site's own English strings, so it says nothing the pages don't."""
    en = T_EN
    lines = ["# OurBayis", "", "> " + en["hero_sub"], "", "- " + en["faq_a1"], "", "## Main pages", ""]
    for endpoint, key in LLMS_PAGES:
        if key in en:
            lines.append(f"- [{en[key]}]({ext_url(endpoint)})")
    lines += ["", "## Hebrew", "", f"- [OurBayis in Hebrew]({ext_url('index')}?lang=he): add ?lang=he to any page",
              "", "## Optional", "", f"- [Sitemap]({ext_url('sitemap')})"]
    resp = app.response_class("\n".join(lines) + "\n", mimetype="text/plain")
    resp.headers["Cache-Control"] = "public, max-age=3600"
    return resp


@app.route("/sitemap.xml")
def sitemap():
    pages = [ext_url(p) for p in
             ("index", "how", "find", "catalog_page", "sample", "about", "contact", "privacy", "terms", "accessibility",
              "advertise", "guides", "gift_ideas", "checklist_page", "list_quiz", "send_page", "card_page", "remember")]
    if CONCIERGE_ON:
        pages += [ext_url("sets_index")] + [ext_url("gift_set", slug=s["slug"]) for s in gift_sets(get_db())]
        pages += [ext_url("homes_page"), ext_url("together_index")]
    pages += [ext_url("send_page", occ=o) for o in SEND_OCCASIONS]
    pages += [ext_url("gift_ideas", band=slug) for slug in IDEAS_BANDS]
    pages += [ext_url("gift_category", cat_slug=slug) for slug in GIFT_CATS]
    pages += [ext_url("gift_type", cat_slug=slug, type_slug=kind) for slug, kind in gift_types(get_db())]
    pages += [ext_url("compare_index")] + [ext_url("compare_group", slug=s) for s in compare_groups(get_db())]
    pages += [ext_url("collection_page", slug=c["slug"]) for c in ob_collections.COLLECTIONS]
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in pages:
        xml.append(f"<url><loc>{u}</loc></url>")
        xml.append(f"<url><loc>{u}{'&' if '?' in u else '?'}lang=he</loc></url>")
    for g in ob_guides.GUIDES:
        u = ext_url("guide", slug=g["slug"])
        xml.append(f"<url><loc>{u}</loc><lastmod>{g['updated']}</lastmod></url>")
        xml.append(f"<url><loc>{u}?lang=he</loc><lastmod>{g['updated']}</lastmod></url>")
    for c in get_db().execute("SELECT id, seed_key FROM catalog_items WHERE active=1 ORDER BY category, sort, id"):
        u = ext_url("catalog_item", slug=catalog_slug(c))
        xml.append(f"<url><loc>{u}</loc></url>")
        xml.append(f"<url><loc>{u}?lang=he</loc></url>")
    for r in get_db().execute("SELECT slug FROM registries WHERE visibility='public' AND closed_at IS NULL"):
        xml.append(f"<url><loc>{ext_url('registry', slug=r['slug'])}</loc></url>")
    xml.append("</urlset>")
    return app.response_class("\n".join(xml), mimetype="application/xml")


# ---------------------------------------------------------------- error handlers
def _error_page(code):
    try:
        # a gift's private link that lost a letter on the way: offer to email it again
        lost_gift = request.path.startswith(PRIVATE_PATHS) and ob_mail.configured()
        return app.make_response(render_template("error.html", code=code, lost_gift=lost_gift,
                                                 dead_link=request.path.startswith(PRIVATE_PATHS),
                                                 popular=ob_search.POPULAR[current_lang()])), code
    except Exception:  # noqa: BLE001 — the layout needs the DB; if that's what broke, don't 500 again
        app.logger.exception("error page itself failed to render (code %s)", code)
        return app.make_response(_BARE_ERROR_HTML), code


# Last-resort page when the normal layout can't render (e.g. the database is locked or
# missing): no DB, no templates, no scripts — just the stylesheet and a link home, EN + HE.
_BARE_ERROR_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><title>OurBayis — temporarily unavailable</title>
<link rel="stylesheet" href="/static/style.css"></head>
<body><main class="wrap section narrow" style="text-align:center">
<h1 class="section-title">Something went wrong on our side</h1>
<p class="page-sub">Please try again in a minute. If you were reserving a gift, check whether it went through before trying again.</p>
<p class="page-sub" dir="rtl" lang="he">משהו השתבש אצלנו. נסו שוב בעוד דקה. אם שריינתם מתנה, בדקו אם השריון נקלט לפני שמנסים שוב.</p>
<p><a class="btn btn-primary btn-lg" href="/">OurBayis</a></p>
</main></body></html>"""


@app.errorhandler(400)
def bad_request(_e):
    return _error_page(400)


@app.errorhandler(403)
def forbidden(_e):
    return _error_page(403)


@app.errorhandler(404)
def not_found(_e):
    return _error_page(404)


@app.errorhandler(405)
def wrong_method(e):
    """The address of a button, opened as a page (reloaded, kept in the history or sent to someone): the page it's on."""
    path = request.path
    adapter = app.url_map.bind(request.host)
    while request.method in ("GET", "HEAD") and path.count("/") > 1:
        path = path.rsplit("/", 1)[0]
        if adapter.test(path, "GET"):
            return redirect(path)
    resp, code = _error_page(405)
    resp.headers["Allow"] = ", ".join(e.valid_methods or ())
    return resp, code


@app.errorhandler(413)
def too_large(_e):
    return _error_page(413)


@app.errorhandler(429)
def too_many(_e):
    resp, code = _error_page(429)
    resp.headers["Retry-After"] = "120"
    return resp, code


@app.errorhandler(500)
def server_error(_e):
    return _error_page(500)


init_db()

if __name__ == "__main__":
    app.run(debug=bool(os.environ.get("OB_DEBUG")), port=5001)
