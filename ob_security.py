# -*- coding: utf-8 -*-
"""OurBayis security helpers: env parsing, open-redirect guards, payment-link
allowlisting, tokens, and a DB-backed rate limiter. See SPEC_V3.md "Security"."""
import hashlib
import re
import secrets
import time
from urllib.parse import urlparse, unquote

from flask import current_app, request


def load_env_file(path):
    """Read KEY=VALUE lines from a private settings file (default
    instance/ob.env, gitignored) into os.environ without overriding anything
    already set. Both the web app and manage.py call this, so scheduled tasks
    (send-mail, remind-claims) see the same SMTP/base-URL settings as the site.
    Blank lines and # comments are skipped; surrounding quotes are stripped."""
    import os
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return 0
    n = 0
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip().removeprefix("export ").strip(), val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
            val = val[1:-1]
        if key and key not in os.environ:
            os.environ[key] = val
            n += 1
    return n


def weak_secret(value):
    """True for a missing, placeholder or short OB_SECRET_KEY. Anyone who knows the key can
    forge a signed-in cookie, so production needs a long random one (setup-server makes it)."""
    value = (value or "").strip()
    return len(value) < 32 or "REPLACE" in value.upper()


def env_file_path(base):
    import os
    return os.environ.get("OB_ENV_FILE") or os.path.join(base, "instance", "ob.env")


def env_bool(name, default=False):
    import os
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def safe_next(url):
    """Only ever allow a same-site, single-leading-slash relative path. Rejects
    protocol-relative (`//evil.com`), backslash tricks (`/\\evil.com`), absolute
    URLs, encoded slashes, javascript: etc. Returns None if unsafe."""
    if not url or len(url) > 500:
        return None
    if any(ord(c) < 0x20 for c in url):
        return None
    decoded = unquote(url)
    for candidate in (url, decoded):
        if not candidate.startswith("/"):
            return None
        if candidate.startswith("//") or candidate.startswith("/\\"):
            return None
        parsed = urlparse(candidate)
        if parsed.scheme or parsed.netloc:
            return None
    return url


def same_origin_referrer():
    """Return the referrer's path+query if it's same-origin (host match),
    else None. Used by /lang and /currency so they never redirect off-site."""
    ref = request.referrer
    if not ref:
        return None
    try:
        parsed = urlparse(ref)
    except ValueError:
        return None
    if parsed.netloc != request.host:
        return None
    path = parsed.path or "/"
    if path.startswith("//") or "\\" in path:
        # "https://site//evil.com" (e.g. a 404 page) would redirect to protocol-relative //evil.com
        path = "/" + path.replace("\\", "/").lstrip("/")
    if parsed.query:
        path += "?" + parsed.query
    return path


def same_origin_form():
    """Did the browser say that this form came from a page of ours? It writes `Origin` itself, another site can't."""
    try:
        origin = urlparse(request.headers.get("Origin", ""))
    except ValueError:
        return False
    return bool(origin.netloc) and origin.netloc == request.host and (
        origin.scheme == "https" or not current_app.config["SESSION_COOKIE_SECURE"])


_PRIVATE_HOSTS = ("localhost", "127.0.0.1", "0.0.0.0", "::1")


# one address, no list/display-name syntax: a comma, semicolon, angle bracket, quote or
# whitespace could turn one "email" field into several recipients or break the header
_EMAIL_RE = re.compile(r"[^@\s,;<>()\[\]\"\\:]+@[^@\s,;<>()\[\]\"\\:']+\.[^@\s,;<>()\[\]\"\\:']+")


_UNSEEN = re.compile("[\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]")


def plain(text):
    """An address, a link or a number as it looks. Copied out of WhatsApp, a phone's contacts or Word it brings marks along that keep
    its direction in a Hebrew text, and a phone number has hyphens and spaces that don't break. Nobody sees them, and with them it's
    another address than the one typed the next time."""
    return re.sub("[\u2010-\u2012]", "-", re.sub("[\u00a0\u202f]", " ", _UNSEEN.sub("", text)))


def valid_email(s):
    return bool(s) and len(s) <= 200 and bool(_EMAIL_RE.fullmatch(s))


def validate_url(u):
    """General external-URL sanity check (store/affiliate links): http(s),
    has a host, no embedded userinfo, not a bare IP/localhost, reasonable length."""
    if not u or len(u) > 500 or re.search(r"\s", u):
        return False
    try:
        p = urlparse(u)
    except ValueError:
        return False
    if p.scheme not in ("http", "https"):
        return False
    if not p.netloc or "@" in p.netloc:
        return False
    host = p.hostname or ""
    # a real dotted hostname (labels of letters/digits/hyphens, IDN letters allowed) —
    # rejects "https://bad link" style input that urlparse happily accepts
    if not re.fullmatch(r"(?:[\w-]+\.)+[\w-]{2,}", host) or "_" in host:
        return False
    if host.lower() in _PRIVATE_HOSTS:
        return False
    if re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host):
        return False
    return True


# provider -> allowed exact hostnames (lowercase, no trailing dot)
_PAY_HOSTS = {
    "paypal": {"paypal.me", "www.paypal.me", "paypal.com", "www.paypal.com"},
    "stripe": {"buy.stripe.com", "donate.stripe.com"},
    "bit": {"bitpay.co.il", "www.bitpay.co.il"},
    "paybox": {"payboxapp.com", "www.payboxapp.com", "link.payboxapp.com"},
}


# where a friend's own payment link may lead, besides those: Venmo works only between people in the US, so a couple in
# Israel isn't offered it
_FRIEND_HOSTS = {"venmo": {"venmo.com", "www.venmo.com", "account.venmo.com"}}


def classify_pay_url(u, friends=False):
    """Classify a couple-entered payment link into a known provider by exact
    host match (never substring — blocks paypal.me.evil.com / evil.com/paypal.me).
    Returns (provider, url). Raises ValueError('pay_url_bad_<provider-guess>')
    with an i18n key the caller can show, defaulting to a generic key."""
    if not u or len(u) > 300:
        raise ValueError("pay_url_bad")
    candidate = u if "://" in u else "https://" + u
    try:
        p = urlparse(candidate)
    except ValueError:
        raise ValueError("pay_url_bad")
    if p.scheme not in ("http", "https"):
        raise ValueError("pay_url_bad")
    host = (p.hostname or "").lower().rstrip(".")
    for provider, hosts in dict(_PAY_HOSTS, **(_FRIEND_HOSTS if friends else {})).items():
        if host in hosts:
            if provider == "paypal" and host in ("paypal.com", "www.paypal.com"):
                if not p.path.lower().startswith("/paypalme/"):
                    continue
            return provider, candidate
    # best-effort guess for a friendlier error key
    for provider, hosts in _PAY_HOSTS.items():
        if any(host.endswith("." + h) or provider in host for h in hosts):
            raise ValueError(f"pay_url_bad_{provider}")
    raise ValueError("pay_url_bad")


def new_token():
    return secrets.token_urlsafe(32)


def hash_token(t):
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


_rate_call_count = 0


def rate_limited(db, bucket, key, limit, per):
    """SQLite-backed rate limiter: True if `key` already made `limit` calls to
    `bucket` in the last `per` seconds. Records this call either way. Prunes
    rows older than 1h roughly every 100 calls so the table can't grow forever."""
    global _rate_call_count
    now = time.time()
    cutoff = now - per
    n = db.execute(
        "SELECT COUNT(*) FROM rate_events WHERE bucket=? AND key=? AND ts>?",
        (bucket, key, cutoff)).fetchone()[0]
    over = n >= limit
    if not over:
        db.execute("INSERT INTO rate_events (bucket, key, ts) VALUES (?,?,?)",
                   (bucket, key, now))
    _rate_call_count += 1
    if _rate_call_count % 100 == 0:
        db.execute("DELETE FROM rate_events WHERE ts < ?", (now - 3600,))
    return over


def rate_count(db, bucket, key, per):
    """How many events `key` has in `bucket` in the last `per` seconds (read-only)."""
    return db.execute("SELECT COUNT(*) FROM rate_events WHERE bucket=? AND key=? AND ts>?",
                      (bucket, key, time.time() - per)).fetchone()[0]


def rate_hit(db, bucket, key):
    """Record one event for `key` in `bucket` (pair with rate_count to count only failures)."""
    db.execute("INSERT INTO rate_events (bucket, key, ts) VALUES (?,?,?)", (bucket, key, time.time()))


# ---------------------------------------------------------------- Israeli bank details (display only)
# code -> (English name, Hebrew name, SWIFT/BIC or ""). Code "0" = a bank not in this list (needs an IBAN).
IL_BANKS = {
    "10": ("Bank Leumi", "בנק לאומי", "LUMIILIT"),
    "12": ("Bank Hapoalim", "בנק הפועלים", "POALILIT"),
    "11": ("Israel Discount Bank", "בנק דיסקונט", "IDBLILIT"),
    "20": ("Mizrahi-Tefahot", "מזרחי טפחות", "MIZBILIT"),
    "31": ("First International Bank", "הבינלאומי", "FIRBILIT"),
    "17": ("Mercantile Discount", "מרכנתיל דיסקונט", ""),
    "14": ("Otsar Ha-Hayal", "אוצר החייל", ""),
    "54": ("Bank of Jerusalem", "בנק ירושלים", ""),
    "46": ("Bank Massad", "בנק מסד", ""),
    "4": ("Bank Yahav", "בנק יהב", ""),
    "9": ("Postal Bank", "בנק הדואר", ""),
    "18": ("One Zero", "וואן זירו", ""),
    "0": ("Other", "אחר", ""),
}


def normalize_iban(s):
    """Strip spaces/dashes and upper-case."""
    return re.sub(r"[\s\-]", "", s or "").upper()


def iban_ok(s):
    """True for a well-formed Israeli IBAN (IL + 21 digits) that passes the ISO 13616 mod-97 check."""
    s = normalize_iban(s)
    if not re.fullmatch(r"IL[0-9]{21}", s):
        return False
    digits = "".join(str(int(c, 36)) for c in s[4:] + s[:4])
    return int(digits) % 97 == 1


def validate_bank(holder, code, branch, account, iban):
    """Validate the optional 'bank account for guests abroad' form fields.
    Returns (data, error_key). `data` is a dict of the five stored columns (all '' when the feature is off);
    error_key is an i18n key or None. Partial input is an error; an IBAN fills missing bank/branch/account."""
    holder = " ".join((holder or "").split())[:120]
    code = re.sub(r"\s", "", code or "")
    branch = re.sub(r"[\s\-]", "", branch or "")
    account = re.sub(r"[\s\-]", "", account or "")
    iban = normalize_iban(iban)
    empty = dict(bank_holder="", bank_code="", bank_branch="", bank_account="", bank_iban="")
    if not (holder or code or branch or account or iban):
        return empty, None
    keep = dict(bank_holder=holder, bank_code=code, bank_branch=branch, bank_account=account, bank_iban=iban)
    if iban:
        if not iban_ok(iban):
            return keep, "bank_err_iban"
        i_bank, i_branch, i_acct = str(int(iban[4:7])), str(int(iban[7:10])), str(int(iban[10:]))
        if code in ("", "0"):
            code = i_bank
        if not branch:
            branch = i_branch
        if not account:
            account = i_acct
        if (code != i_bank or not branch.isdigit() or int(branch) != int(i_branch)
                or not account.isdigit() or int(account) != int(i_acct)):
            return keep, "bank_err_mismatch"
    if not holder:
        return keep, "bank_err_incomplete"
    if code not in IL_BANKS and not (iban and code.isdigit()):
        return keep, "bank_err_incomplete"
    if not iban and code == "0":
        return keep, "bank_err_incomplete"
    if not re.fullmatch(r"[0-9]{1,3}", branch) or not re.fullmatch(r"[0-9]{2,13}", account):
        return keep, "bank_err_incomplete"
    return dict(bank_holder=holder, bank_code=code, bank_branch=branch,
                bank_account=account, bank_iban=iban), None


def routing_ok(s):
    """True for a US routing number: nine digits that pass the ABA checksum."""
    return bool(re.fullmatch(r"[0-9]{9}", s or "")) and s != "0" * 9 and sum(
        int(d) * w for d, w in zip(s, (3, 7, 1) * 3)) % 10 == 0


def validate_us(holder, zelle, routing, account, kind):
    """Validate the optional "guests in the US" fields: a Zelle email or US mobile number, a US bank account, or both.
    Returns (data, error_key) like validate_bank."""
    holder = " ".join((holder or "").split())[:120]
    zelle = (zelle or "").strip()[:200]
    routing = re.sub(r"[\s\-]", "", routing or "")[:20]
    account = re.sub(r"[\s\-]", "", account or "")[:20]
    kind = kind if kind in ("checking", "savings") else "checking"
    if not (holder or zelle or routing or account):
        return dict(us_holder="", us_zelle="", us_routing="", us_account="", us_kind=""), None
    data = dict(us_holder=holder, us_zelle=zelle, us_routing=routing, us_account=account, us_kind=kind)
    if zelle:
        if "@" in zelle:
            if not re.fullmatch(r"[^@\s<>\"']+@[^@\s<>\"']+\.[^@\s<>\"']+", zelle):
                return data, "us_err_zelle"
        else:
            digits = re.sub(r"[\s().+\-]", "", zelle)
            if len(digits) == 11 and digits.startswith("1"):
                digits = digits[1:]
            if not re.fullmatch(r"[2-9][0-9]{9}", digits):
                return data, "us_err_zelle"
            data["us_zelle"] = "(%s) %s-%s" % (digits[:3], digits[3:6], digits[6:])
    if routing or account:
        if routing and not routing_ok(routing):
            return data, "us_err_routing"
        if not routing or not re.fullmatch(r"[0-9]{4,17}", account):
            return data, "us_err_incomplete"
    if not holder or not (zelle or account):
        return data, "us_err_incomplete"
    return data, None
