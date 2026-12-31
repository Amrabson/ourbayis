# -*- coding: utf-8 -*-
"""OurBayis mail outbox — persistent queue backed by `mail_outbox`, so a send
survives a process restart and is visible even without SMTP configured.
See SPEC_V3.md "Module layout" / ob_mail.py. Never logs message bodies.
Nothing here starts a thread: the host (PythonAnywhere) runs none in a web app, so an email given to one never left."""
import logging
import os
import smtplib
import time
from datetime import datetime, timedelta, timezone
from email import policy
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

import ob_db
import ob_security

BACKOFF_MINUTES = [1, 5, 30, 120, 720]  # 1m, 5m, 30m, 2h, 12h
MAX_ATTEMPTS = 6
DOWN_DAYS = 3       # while the mail server itself is the trouble, an email is tried this long, every two hours at least
LEASE_MINUTES = 10  # how long one sender holds a row before another may retry it
REST_SECONDS = 60   # after the mail server didn't answer: until then no page of the site waits for it again
_rest_until = 0.0
queued = 0          # emails put in the outbox by this process (manage.py sends them when a command ends)
by_itself = False   # manage.py sets it while a daily job that writes to people runs: what that job queues is never sent on Shabbos or Yom Tov


def _smtp_config():
    host = os.environ.get("OB_SMTP_HOST", "")
    user = os.environ.get("OB_SMTP_USER", "")
    pw = os.environ.get("OB_SMTP_PASS", "")
    port = int(os.environ.get("OB_SMTP_PORT", "587"))
    return host, port, user, pw


def configured():
    """True when enough SMTP settings exist for a send to actually be attempted."""
    host, _, user, pw = _smtp_config()
    return bool(host and user and pw)


def build_message(sender, to, subject, body, reply_to="", html=None, unsub=""):
    """The EmailMessage for one send (no socket): the text body always, plus a designed HTML
    alternative (multipart/alternative) when `html` is given. Rows queued before HTML existed
    have none and go out as plain text. `unsub` = an address where a POST stops emails like this one: Gmail
    and others show "Unsubscribe" beside our name, so nobody has to press "spam" for it."""
    msg = EmailMessage(policy=policy.default.clone(refold_source="none"))
    msg["From"] = formataddr((os.environ.get("OB_MAIL_FROM_NAME", "OurBayis"), sender))
    msg["To"] = to
    msg["Subject"] = subject
    msg["Date"] = formatdate()
    msg["Message-ID"] = make_msgid(domain=sender.partition("@")[2] or "localhost")
    msg["Auto-Submitted"] = "auto-generated"     # an "I'm away" reply isn't sent to it
    if reply_to and ob_security.valid_email(reply_to):
        msg["Reply-To"] = reply_to
    if unsub.startswith("https://"):
        msg.set_raw("List-Unsubscribe", "<%s>" % unsub)      # as it is: a long address set the usual way comes out encoded
        msg["List-Unsubscribe-Post"] = "List-Unsubscribe=One-Click"
    msg.set_content(body)
    if html:
        msg.add_alternative(html, subtype="html")
    return msg


def send_now(to, subject, body, reply_to="", html=None, unsub=""):
    """Send one message synchronously; raises on any SMTP/socket error.
    Port 465 uses implicit TLS, anything else STARTTLS (587 is the default)."""
    host, port, user, pw = _smtp_config()
    if not (host and user and pw):
        raise RuntimeError("SMTP not configured (OB_SMTP_HOST / OB_SMTP_USER / OB_SMTP_PASS)")
    msg = build_message(user, to, subject, body, reply_to, html, unsub)
    if port == 465:
        with smtplib.SMTP_SSL(host, port, timeout=15) as s:
            s.login(user, pw)
            s.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=15) as s:
            s.starttls()
            s.login(user, pw)
            s.send_message(msg)


def _now_iso():
    return datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")


def enqueue(db, to, subject, body, reply_to="", html=None, unsub="", about=""):
    """Insert a queued row. It goes out right after the page that queued it (`send_waiting`), or at the end of a manage.py
    command. Returns the row id (None if `to` isn't one valid address). `reply_to` is kept only if it's one valid address.
    `html` is the optional designed version, stored in `body_html` and sent beside the text. `unsub`: see build_message;
    only for emails that come by themselves again and again. `about`: see still_due."""
    global queued
    to = ob_security.plain(to or "").strip()   # (one saved before 2026-12-31 can have marks nobody sees)
    if not ob_security.valid_email(to):
        return None  # empty, or not exactly one address — never queue a multi-recipient send
    subject = " ".join((subject or "").split())  # a newline in a header would fail every retry
    reply_to = ob_security.plain(reply_to or "").strip()
    if not ob_security.valid_email(reply_to):
        reply_to = ""
    with ob_db.write_txn(db):
        cur = db.execute(
            "INSERT INTO mail_outbox (to_addr, subject, body, status, next_attempt_at, reply_to, body_html, unsub, about, by_itself)"
            " VALUES (?,?,?, 'queued', ?, ?, ?, ?, ?, ?)",
            (to, subject, body, _now_iso(), reply_to, html or None, unsub, about or "", int(by_itself)))
        row_id = cur.lastrowid
    queued += 1
    return row_id


def still_due(db, about):
    """May an email that's `about` something go out now? "remind:<ids>" (a reminder to a guest about gifts they reserved): only while at
    least one of them is still reserved, not run out, not ours to order, and on an open registry the guests can see, or the couple said they
    still want it. A reminder can wait in the outbox for days when the mail server fails, or be retried from the outbox by hand; by then the
    couple may have removed the gift and the guest been told there's no need to buy it. "simcha:<registry id>:<date>" (the reminder a guest
    asked for): only while guests can open the registry and the simcha is still on that day. Anything else: yes."""
    kind, _, rest = (about or "").partition(":")
    if kind == "simcha":
        rid, _, day = rest.partition(":")
        return db.execute("SELECT 1 FROM registries WHERE id=? AND visibility != 'draft' AND closed_at IS NULL AND substr(event_date, 1, 10)=?",
                          (rid, day)).fetchone() is not None
    if kind != "remind":
        return True
    ids = [int(x) for x in rest.split(",") if x.strip().isdigit()]
    if not ids:
        return True
    now = _now_iso()
    return db.execute(
        "SELECT 1 FROM claims c JOIN registries r ON r.id = c.registry_id LEFT JOIN registry_items ri ON ri.id = c.item_id"
        " WHERE c.id IN (%s) AND c.status='reserved' AND (c.expires_at IS NULL OR c.expires_at > ?)"
        " AND NOT EXISTS (SELECT 1 FROM concierge_requests q WHERE q.claim_id=c.id AND q.status != 'cancelled')"
        " AND r.visibility != 'draft'"
        " AND ((COALESCE(ri.archived, 0)=0 AND r.closed_at IS NULL) OR c.still_wanted=1) LIMIT 1" % ",".join("?" * len(ids)),
        ids + [now]).fetchone() is not None


def _server_down(e):
    """Is it the mail server (no answer, a wrong password, today's limit reached), not this one email?"""
    if isinstance(e, smtplib.SMTPRecipientsRefused):
        return False
    if isinstance(e, smtplib.SMTPDataError):
        return 400 <= e.smtp_code < 500 or "5.4.5" in str(e.smtp_error)    # 5.4.5 is Gmail's daily limit
    return isinstance(e, OSError)      # smtplib's own errors are OSErrors too


def attempt(db, row_id):
    """Try to send one queued row now. Marks sent on success; on failure bumps
    attempts, schedules the next try with backoff, records last_error (never
    the body), and marks 'failed' after MAX_ATTEMPTS. Returns "down" when the mail server is the
    trouble, so the next email would fare the same; that isn't held against this one for DOWN_DAYS."""
    host, port, user, pw = _smtp_config()
    if not (host and user and pw):
        return  # stays queued — nothing to do without SMTP
    # Take a lease first: two pages, or a page and `manage.py send-mail`, can reach the same
    # row at once; only the one that moves next_attempt_at forward sends it.
    # If this process dies mid-send the lease simply runs out and the row is retried.
    now = _now_iso()
    lease = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=LEASE_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
    with ob_db.write_txn(db):
        took = db.execute(
            "UPDATE mail_outbox SET next_attempt_at=? WHERE id=? AND status='queued' AND next_attempt_at<=?",
            (lease, row_id, now)).rowcount
        row = db.execute("SELECT * FROM mail_outbox WHERE id=?", (row_id,)).fetchone()
    if not took or not row:
        return
    if "about" in row.keys() and not still_due(db, row["about"]):
        with ob_db.write_txn(db):
            db.execute("UPDATE mail_outbox SET status='dropped', last_error='NoLongerDue' WHERE id=?", (row_id,))
        return
    try:
        send_now(row["to_addr"], row["subject"], row["body"],
                 reply_to=row["reply_to"] if "reply_to" in row.keys() else "",
                 html=row["body_html"] if "body_html" in row.keys() else None,
                 unsub=row["unsub"] if "unsub" in row.keys() else "")
        with ob_db.write_txn(db):
            db.execute("UPDATE mail_outbox SET status='sent', sent_at=?, last_error='' WHERE id=?",
                       (_now_iso(), row_id))
    except Exception as e:  # noqa: BLE001 — smtplib/socket errors of many types
        attempts, down = row["attempts"] + 1, _server_down(e)
        over = db.execute("SELECT ? < datetime('now', ?)", (row["created_at"], "-%d days" % DOWN_DAYS)).fetchone()[0]
        status = "failed" if attempts >= MAX_ATTEMPTS and (over or not down) else "queued"
        idx = min(attempts - 1, len(BACKOFF_MINUTES) - (2 if down else 1))
        next_at = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(minutes=BACKOFF_MINUTES[idx])).strftime("%Y-%m-%d %H:%M:%S")
        err = type(e).__name__  # error class only — never body content, and no secrets
        with ob_db.write_txn(db):
            db.execute(
                "UPDATE mail_outbox SET attempts=?, status=?, next_attempt_at=?, last_error=? WHERE id=?",
                (attempts, status, next_at, err, row_id))
        if down:
            return "down"


def due(db, resting=False):
    """Is an email waiting that can be tried now? `resting`: see flush."""
    return time.monotonic() >= _rest_until and db.execute(
        "SELECT 1 FROM mail_outbox WHERE status='queued' AND next_attempt_at<=? AND by_itself<=? LIMIT 1",
        (_now_iso(), int(not resting))).fetchone() is not None


def flush(db, limit=50, newest=False, resting=False):
    """Send every due queued row, the longest waiting first (or the `newest`). Stops when the mail server is down: the rest
    stay due. `resting`: it's Shabbos or Yom Tov, so what a daily job wrote stays too (it failed on Friday, or there was too
    much for one day). Used by `manage.py send-mail` (a scheduled task) and by `send_waiting`."""
    global _rest_until
    rows = db.execute(
        "SELECT id FROM mail_outbox WHERE status='queued' AND next_attempt_at<=? AND by_itself<=?"
        " ORDER BY " + ("attempts, id DESC" if newest else "next_attempt_at") + " LIMIT ?", (_now_iso(), int(not resting), limit)).fetchall()
    for n, r in enumerate(rows, 1):
        if attempt(db, r["id"]) == "down":
            _rest_until = time.monotonic() + REST_SECONDS
            return n
    return len(rows)


def send_waiting(path, limit=10, resting=False):
    """Send what's due from the web process, once the page it answered has gone out (app.send_waiting_mail). The newest first:
    someone is looking at their inbox for it. Never raises; an email that stays behind goes with a later page."""
    try:
        db = ob_db.connect(path)
        try:
            flush(db, limit, newest=True, resting=resting)
        finally:
            db.close()
    except Exception as e:  # noqa: BLE001 — the page is already with the reader
        logging.getLogger(__name__).warning("emails left waiting: %s", type(e).__name__)


def waiting_long(db, hours=1):
    """(how many emails were tried and are still waiting after this long, an error one of them got)."""
    row = db.execute("SELECT COUNT(*), MAX(last_error) FROM mail_outbox WHERE status='queued' AND attempts > 0 AND created_at < datetime('now', ?)",
                     ("-%d hours" % hours,)).fetchone()
    return row[0], row[1] or ""


def outbox_counts(db):
    rows = db.execute("SELECT status, COUNT(*) AS n FROM mail_outbox GROUP BY status").fetchall()
    return {r["status"]: r["n"] for r in rows}
