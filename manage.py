# -*- coding: utf-8 -*-
"""OurBayis ops CLI. Run with `python manage.py <command>`.

setup-server   -- first run on the server: asks for the domain + Gmail details and writes
                  instance/ob.env (random secret key included); safe to run again
daily          -- every daily job in one go (one scheduled task): cancel-unpaid, remind-unpaid, expire-claims,
                  remind-claims, remind-ending, remind-guests, weekly-summary, nudge-couples, pool-mails, send-mail, fetch-rates, backup; keeps going past a failure
create-admin   -- interactively (or via OB_ADMIN_PASSWORD) create an admin user
backup         -- online backup of the live DB with an integrity check
send-mail      -- flush the mail outbox (run this on a schedule if SMTP is set)
test-mail TO   -- send one email immediately and print the SMTP error if it fails
expire-claims  -- flip reserved claims past expires_at to 'expired'
cancel-unpaid  -- cancel the orders we place for guests that weren't paid for by the date in their quote
check          -- integrity check + basic config sanity, exit 1 on problems
stats          -- print basic counts (no PII)
seed-sync      -- adopt/insert catalog rows from seed_catalog.json by seed_key;
                  with --fields, explicitly overwrite those fields from the seed
                  (both default to a dry run printing a diff table; pass --apply to write)
import-feed    -- read a store's product feed file (Google Merchant/Zap XML or CSV): update price+stock of
                  matching catalog items (--apply, --write-seed), --candidates out.csv lists the rest
check-links    -- check store links and pictures (404s etc.); --apply clears broken pictures only
check-prices   -- re-read store product pages, report price changes, --apply to write them
                  (never requests ksp/payngo/homecenter; --write-seed also edits seed_catalog.json)
refresh-registry-links -- copy url/image/store/brand from catalog to registry_items
                  that came from the catalog, skipping any field the couple overrode
                  (dry run by default; pass --apply to write)
"""
import argparse
import getpass
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import ob_db
import ob_hebcal
import ob_mail
import ob_mailhtml
import ob_money
import ob_security
from werkzeug.security import generate_password_hash

BASE = Path(__file__).resolve().parent
ob_security.load_env_file(ob_security.env_file_path(BASE))  # same settings as the web app


def _db_path():
    return Path(os.environ.get("OB_DB_PATH") or (BASE / "ourbayis.db"))


def _open(migrate=True):
    db = ob_db.connect(_db_path())
    if migrate:
        ob_db.migrate(db)
    return db


def cmd_create_admin(args):
    db = _open()
    username = args.username
    pw = os.environ.get("OB_ADMIN_PASSWORD") or getpass.getpass("Password (12+ chars): ")
    if len(pw) < 12:
        print("Password must be at least 12 characters.", file=sys.stderr)
        return 1
    existing = db.execute("SELECT 1 FROM admins WHERE username=?", (username,)).fetchone()
    if existing:
        print(f"Admin '{username}' already exists.", file=sys.stderr)
        return 1
    with ob_db.write_txn(db):
        db.execute("INSERT INTO admins (username, pw_hash) VALUES (?,?)",
                   (username, generate_password_hash(pw)))
    print(f"Admin '{username}' created.")
    return 0


_SETUP_ORDER = ("OB_BASE_URL", "OB_SECRET_KEY", "OB_SECURE_COOKIES", "OB_TRUST_PROXY",
                "OB_SMTP_HOST", "OB_SMTP_PORT", "OB_SMTP_USER", "OB_SMTP_PASS", "OB_NOTIFY_EMAIL",
                "OB_CONCIERGE")
_SETUP_NOTES = {
    "OB_BASE_URL": "the site's address, used in every email link and the sitemap",
    "OB_SECRET_KEY": "signs login cookies; never share it, never put it in git",
    "OB_SMTP_HOST": "Gmail: needs an app password (https://myaccount.google.com/apppasswords)",
    "OB_NOTIFY_EMAIL": "where contact messages and product requests go",
    "OB_CONCIERGE": "1 shows 'We'll order it for you' (someone with a registered business sends the payment links)",
}


def _read_env(path):
    vals = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            k, v = k.strip().removeprefix("export ").strip(), v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
                v = v[1:-1]
            vals[k] = v
    return vals


def _site_url(raw):
    raw = (raw or "").strip().rstrip("/")
    raw = re.sub(r"^https?://", "", raw, flags=re.I)
    return f"https://{raw}" if raw else ""


def cmd_setup_server(args):
    """Write instance/ob.env for the live server. Keeps every value already in the file unless a
    new one is given, keeps a strong existing secret key, never prints the email password."""
    import secrets
    path = Path(ob_security.env_file_path(BASE))
    old = _read_env(path)
    vals = dict(old)

    def ask(key, prompt, flag, default=""):
        cur = old.get(key) or default
        if flag is not None:
            return flag
        if args.yes:
            return cur
        got = input(f"{prompt} [{cur}]: " if cur else f"{prompt}: ").strip()
        return got or cur

    print(f"Settings file: {path}" + (" (updating it)" if old else " (new)"))
    vals["OB_BASE_URL"] = _site_url(ask("OB_BASE_URL", "Site address, e.g. www.ourbayis.com", args.domain))
    if ob_security.weak_secret(old.get("OB_SECRET_KEY")):
        vals["OB_SECRET_KEY"] = secrets.token_hex(32)
        print("Made a new random secret key.")
    vals["OB_SECURE_COOKIES"] = "1"
    vals["OB_TRUST_PROXY"] = "1"
    user = ask("OB_SMTP_USER", "Gmail address that sends the site's email (blank = no email yet)", args.email)
    if user:
        vals.update(OB_SMTP_HOST=old.get("OB_SMTP_HOST") or "smtp.gmail.com",
                    OB_SMTP_PORT=old.get("OB_SMTP_PORT") or "587", OB_SMTP_USER=user)
        pw = "" if args.yes else getpass.getpass(
            "Gmail app password, 16 letters (typing is hidden; Enter keeps the saved one): ").strip()
        pw = pw or old.get("OB_SMTP_PASS", "")
        if pw:
            vals["OB_SMTP_PASS"] = pw
        else:
            print("No app password yet: email stays off until you run setup-server again with one.")
            for k in ("OB_SMTP_HOST", "OB_SMTP_PORT", "OB_SMTP_USER"):
                vals.pop(k, None)
    vals["OB_NOTIFY_EMAIL"] = ask("OB_NOTIFY_EMAIL", "Your email for messages and requests", args.notify,
                                  default=user)
    if not ob_security.valid_email(vals["OB_NOTIFY_EMAIL"]):
        vals.pop("OB_NOTIFY_EMAIL")
    conc = args.concierge
    if conc is None and not args.yes:
        got = input("Show 'We'll order it for you'? Only if someone with a registered business will send the "
                    f"payment links (y/n) [{'y' if old.get('OB_CONCIERGE', '0') != '0' else 'n'}]: ").strip().lower()
        conc = {"y": "1", "yes": "1", "n": "0", "no": "0"}.get(got)
    vals["OB_CONCIERGE"] = conc or old.get("OB_CONCIERGE") or "0"

    lines = ["# OurBayis live settings, written by `python manage.py setup-server`. Private: never commit or share.",
             "# Run setup-server again to change them (it keeps what you don't change), then Reload the web app.", ""]
    for k in _SETUP_ORDER:
        if k in vals and vals[k] != "":
            if k in _SETUP_NOTES:
                lines.append(f"# {_SETUP_NOTES[k]}")
            v = vals[k]
            lines.append(f'{k}="{v}"' if " " in v else f"{k}={v}")
    extra = [k for k in vals if k not in _SETUP_ORDER and vals[k] != ""]
    if extra:
        lines += ["", "# other settings you added"] + [f"{k}={vals[k]}" for k in extra]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    print(f"Wrote {path}: site {vals['OB_BASE_URL'] or '(no address yet)'}, email "
          f"{'on' if vals.get('OB_SMTP_PASS') else 'off'}, 'We'll order it for you' "
          f"{'on' if vals['OB_CONCIERGE'] != '0' else 'off'}.")
    print("Next: Reload the web app, then `python manage.py check`.")
    return 0


def cmd_backup(args):
    """Verified copy into backups/ (or --dest). Then, only for the default folder, delete the
    oldest `ourbayis-*.db` beyond the newest --keep (default 14) so a scheduled backup can't
    slowly fill the hosting quota. --keep 0 keeps everything; a custom --dest is never pruned."""
    folder = Path(os.environ.get("OB_BACKUP_DIR") or BASE / "backups")
    dst = args.dest or str(folder / f"ourbayis-{datetime.now(timezone.utc).replace(tzinfo=None):%Y-%m-%d-%H%M%S}.db")
    path = ob_db.backup(_db_path(), dst)
    print(f"Backup written and verified: {path}")
    if not args.dest and args.keep > 0:
        # only files this command named (ourbayis-YYYY-MM-DD-HHMMSS.db) — never a hand-made
        # snapshot like ourbayis-snapshot-2026-09-14.db; the names sort oldest-first
        auto = re.compile(r"ourbayis-\d{4}-\d\d-\d\d-\d{6}\.db")
        old = sorted(f for f in folder.glob("ourbayis-*.db") if auto.fullmatch(f.name))[:-args.keep]
        for f in old:
            f.unlink()
        if old:
            print(f"Removed {len(old)} older backup(s); keeping the newest {args.keep}.")
    return 0


def _job_ran(name, ok):
    """Kept for the owner's Setup page (/admin/setup). Never stops the jobs."""
    try:
        db = _open()
        db.execute("INSERT OR REPLACE INTO job_runs (name, at, ok) VALUES (?, datetime('now'), ?)", (name, int(ok)))
        db.close()
    except Exception as e:  # noqa: BLE001
        print(f"(couldn't note that {name} ran: {e})")


# the daily jobs that write to people: not on Shabbos or Yom Tov, and what they wrote isn't tried again then either (ob_mail.by_itself)
REST_JOBS = {"cancel-unpaid", "remind-unpaid", "remind-claims", "remind-ending", "remind-guests", "remind-dates",
             "weekly-summary", "nudge-couples", "pool-mails", "concierge-digest"}


def _resting():
    """app.il_rest_now(). False when the app itself is broken: the backup still has to run."""
    try:
        import app as A
        return A.il_rest_now()
    except Exception as e:  # noqa: BLE001
        print(f"(couldn't tell whether it's Shabbos: {e})")
        return False


def cmd_daily(args):
    """One scheduled task for all the daily jobs (hosting plans limit how many tasks you get).
    Each job runs even if an earlier one failed; exit 1 if any failed, so the task log shows it.
    On Shabbos and Yom Tov REST_JOBS are left for the next day."""
    jobs = [("cancel-unpaid", cmd_cancel_unpaid, {}),   # first: a reservation goes with its order, before it runs out
            ("remind-unpaid", cmd_remind_unpaid, {}),
            ("expire-claims", cmd_expire_claims, {}),
            ("remind-claims", cmd_remind_claims, {"dry_run": False}),
            ("remind-ending", cmd_remind_ending, {}),
            ("remind-guests", cmd_remind_guests, {}),
            ("remind-dates", cmd_remind_dates, {}),
            ("weekly-summary", cmd_weekly_summary, {}),
            ("nudge-couples", cmd_nudge_couples, {}),
            ("pool-mails", cmd_pool_mails, {}),
            ("concierge-digest", cmd_concierge_digest, {}),
            ("send-mail", cmd_send_mail, {"limit": 200}),
            ("fetch-rates", cmd_fetch_rates, {}),
            ("forget-old", cmd_forget_old, {}),   # before the backup, so it isn't kept there either
            ("backup", cmd_backup, {"dest": None, "keep": 14})]
    failed, resting = [], _resting()
    for name, fn, kw in jobs:
        if resting and name in REST_JOBS:
            print(f"== {name}: not on Shabbos or Yom Tov")
            continue
        print(f"== {name}")
        ob_mail.by_itself = name in REST_JOBS
        try:
            rc = fn(argparse.Namespace(**kw)) or 0
        except Exception as e:  # noqa: BLE001 — one broken job must not stop the rest
            print(f"{name} failed: {type(e).__name__}: {e}")
            rc = 1
        ob_mail.by_itself = False
        if rc:
            failed.append(name)
        _job_ran(name, not rc)
    _job_ran("daily", not failed)
    print("daily: all done." if not failed else f"daily: finished, but these failed: {', '.join(failed)}")
    return 1 if failed else 0


def cmd_send_mail(args):
    db = _open()
    n = ob_mail.flush(db, limit=args.limit, resting=_resting())
    print(f"Processed {n} due message(s).")
    return 0


def cmd_test_mail(args):
    """Send one message right now (not via the outbox) and print the real error,
    so SMTP settings can be checked in seconds."""
    host, port, user, _ = ob_mail._smtp_config()
    print(f"SMTP: host={host or '(unset)'} port={port} user={user or '(unset)'}")
    try:
        test_text = "If you can read this, OurBayis email is working.\n"
        ob_mail.send_now(args.to, "OurBayis test email", test_text,
                         html=ob_mailhtml.safe_html("en", [test_text.strip()]))
    except Exception as e:  # noqa: BLE001 — show whatever smtplib raised
        print(f"FAILED: {type(e).__name__}: {e}")
        return 1
    print(f"Sent to {args.to} — check the inbox (and spam folder).")
    return 0


def cmd_cancel_unpaid(args):
    """Cancel the orders whose guest had a quote with a date to pay by, and hasn't paid (app.cancel_unpaid_orders): the
    guest and the operator are emailed. Not on Shabbos or Yom Tov. Safe to run daily."""
    base = os.environ.get("OB_BASE_URL", "").rstrip("/")
    if not base:
        print("OB_BASE_URL is not set (instance/ob.env) — not cancelling orders with emails that have broken links.")
        return 1
    import app as A
    with A.app.test_request_context("/", base_url=base):
        db = _open()
        A.g.db = db
        n = A.cancel_unpaid_orders(db)
    print(f"Cancelled {n} unpaid order(s).")
    return 0


def cmd_remind_unpaid(args):
    """Remind guests whose quote is waiting for payment, twice at most (app.remind_unpaid_orders). Daily."""
    return _mail_job("remind_unpaid_orders", "Reminded %d guest(s) about a payment.")


def cmd_nudge_couples(args):
    """A short email to couples who signed up and stopped halfway (app.nudge_couples). Daily."""
    return _mail_job("nudge_couples", "Queued %d email(s) to couples who stopped halfway.")


def cmd_pool_mails(args):
    """News for people collecting for a gift with friends (app.pool_mails). Daily."""
    return _mail_job("pool_mails", "Queued %d email(s) about giving with friends.")


def _mail_job(name, said):
    base = os.environ.get("OB_BASE_URL", "").rstrip("/")
    if not base:
        print("OB_BASE_URL is not set (instance/ob.env) — not queuing emails with broken links.")
        return 1
    import app as A
    with A.app.test_request_context("/", base_url=base):
        db = _open()
        A.g.db = db
        print(said % getattr(A, name)(db))
    return 0


def cmd_expire_claims(args):
    db = _open()
    now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    with ob_db.write_txn(db):
        rows = db.execute(
            "SELECT id FROM claims WHERE status='reserved' AND expires_at IS NOT NULL"
            " AND expires_at<=?", (now,)).fetchall()
        for r in rows:
            db.execute("UPDATE claims SET status='expired', cancelled_by='system' WHERE id=?",
                       (r["id"],))
            db.execute(
                "INSERT INTO claim_events (claim_id, event, actor, note) VALUES (?,?,?,?)",
                (r["id"], "expired", "system", ""))
    print(f"Expired {len(rows)} claim(s).")
    return 0


REMIND_AFTER_DAYS = 5   # reservation age before the single nudge
REMIND_LIMIT = 200       # per run, so a backlog never floods the outbox


def cmd_remind_claims(args):
    """Queue ONE reminder to each guest who reserved a gift with an email,
    hasn't reported it after REMIND_AFTER_DAYS, and hasn't been reminded.
    Idempotent: sets claims.reminded_at, so re-running never sends twice.
    Gifts we order for the guest are left out: buying those isn't up to them."""
    import i18n
    db = _open()
    cutoff = (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=REMIND_AFTER_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    base = os.environ.get("OB_BASE_URL", "").rstrip("/")
    if not base and not args.dry_run:
        # the reminder's only link is to the registry; without the site address it would be a
        # bare "/r/…" that no mail app can open
        print("OB_BASE_URL is not set (instance/ob.env) — not queuing reminders with broken links.")
        return 1
    rows = db.execute(
        "SELECT c.id, c.registry_id, c.item_id, c.group_id, c.guest_email, c.token_hash, c.expires_at, c.kind, c.lang, c.amount_minor,"
        " ri.image AS item_image, ri.name AS item_name, ri.name_he AS item_name_he, r.title AS reg_title,"
        " r.title_he AS reg_title_he, r.slug FROM claims c"
        " JOIN registries r ON r.id = c.registry_id"
        " LEFT JOIN registry_items ri ON ri.id = c.item_id"
        " WHERE c.status='reserved' AND c.guest_email != '' AND c.reminded_at IS NULL"
        " AND c.created_at <= ? AND (c.expires_at IS NULL OR c.expires_at > ?)"
        " AND NOT EXISTS (SELECT 1 FROM concierge_requests q WHERE q.claim_id=c.id)"
        # off the registry: not until the couple says they still want it (holds_in_doubt), nor while nobody can open the registry
        " AND (COALESCE(ri.archived, 0)=0 OR c.still_wanted=1) AND r.visibility != 'draft'"
        " ORDER BY c.created_at LIMIT ?", (cutoff, now, REMIND_LIMIT)).fetchall()
    # gifts reserved together (a guest's basket) get one email between them
    seen, first_of = set(), []
    for r in rows:
        if r["group_id"] is None or r["group_id"] not in seen:
            seen.add(r["group_id"])
            first_of.append(r)
    if args.dry_run:
        print(f"{len(first_of)} reminder(s) would be queued.")
        return 0
    import app as A
    sent = 0
    for r in first_of:
        others = 0
        if r["group_id"] is not None:
            others = db.execute("SELECT COUNT(*) FROM claims WHERE group_id=? AND status='reserved' AND id != ?",
                                (r["group_id"], r["id"])).fetchone()[0]
        link = f"{base}/r/{r['slug']}"
        with A.app.test_request_context("/", base_url=base):
            pages = {lg: A.gift_page_url(r["id"], r["group_id"], lg) for lg in ("en", "he")}
        # the page offers more time only while the registry is open and the gift is still on it
        reg = db.execute("SELECT * FROM registries WHERE id=?", (r["registry_id"],)).fetchone()
        gift = db.execute("SELECT * FROM registry_items WHERE id=?", (r["item_id"],)).fetchone()
        longer = A.hold_is_theirs(db, reg, r, gift)
        item = r["item_name"] or i18n.t("gift_cash", "en")
        item_he = r["item_name_he"] or r["item_name"] or i18n.t("gift_cash", "he")
        title_he = r["reg_title_he"] or r["reg_title"]
        # the guest's own language when known (claims.lang); both for older claims
        langs = [r["lang"]] if r["lang"] in ("en", "he") else ["en", "he"]
        if r["kind"] == "chip" and r["item_name"]:  # "₪180 toward Fridge", not the bare item name
            def label(lg, name):
                return i18n.t("chip_toward", lg).format(amount=ob_money.fmt_minor(r["amount_minor"] or 0, "ILS", lg), item=name)
            item, item_he = label("en", r["item_name"]), label("he", r["item_name_he"] or r["item_name"])
        if others:  # "Kettle and 2 more"
            item, item_he = (i18n.t_count("mail_remind_more", others, lg).format(item=nm, n=others)
                             for lg, nm in (("en", item), ("he", item_he)))
        words = {"en": dict(item=item, title=r["reg_title"], link=link, page=pages["en"]),
                 "he": dict(item=item_he, title=title_he, link=link + "?lang=he", page=pages["he"])}
        subject = i18n.t("mail_remind_subj", langs[0]).format(item=words[langs[0]]["item"])
        texts = {lg: i18n.t("mail_remind_body", lg).format(
                     until=i18n.format_date(ob_hebcal.il_date(r["expires_at"]), lg),
                     longer=i18n.t("mail_remind_longer", lg) if longer else "", **words[lg])
                 for lg in langs}
        # many who hesitate can't pay at an Israeli store: we can order it for them
        with A.app.test_request_context("/", base_url=base):
            held = db.execute("SELECT * FROM claims WHERE id=? OR group_id=? ORDER BY id", (r["id"], r["group_id"])).fetchall()
            for lg in langs:
                offer = A.order_instead_note(db, held, lg)
                if offer:
                    head, sep, tail = texts[lg].rpartition("\n\n")   # before the thank-you
                    texts[lg] = head + offer + sep + tail
        body = "\n\n— — —\n\n".join(texts[lg] for lg in langs)
        secs = []
        for lg in langs:
            img = (r["item_image"] or "").strip()
            nm = (r["item_name_he"] if lg == "he" and r["item_name_he"] else r["item_name"]) or ""
            secs.append(dict(
                lang=lg, paragraphs=ob_mailhtml.split_body(texts[lg])[0],
                button=[(i18n.t("mail_btn_gifts_page" if r["group_id"] else "mail_btn_gift_page", lg), words[lg]["page"]),
                        (i18n.t("mail_btn_registry", lg), words[lg]["link"])],
                item={"name": nm, "image": img} if img and nm else None,
                typed=(words[lg]["item"], words[lg]["title"])))
        html = ob_mailhtml.safe_html(secs[0]["lang"], secs[0]["paragraphs"], button=secs[0]["button"],
                                     item=secs[0]["item"], typed=secs[0]["typed"],
                                     also=secs[1] if len(secs) > 1 else None)
        with ob_db.write_txn(db):
            # mark first, then queue — a crash between the two loses one nudge, never repeats it
            db.execute("UPDATE claims SET reminded_at=? WHERE (id=? OR group_id=?) AND reminded_at IS NULL",
                       (now, r["id"], r["group_id"]))
            ids = [h["id"] for h in held] if r["group_id"] is not None else [r["id"]]
            ob_mail.enqueue(db, r["guest_email"], subject, body, html=html, about="remind:" + ",".join(map(str, ids)))
        sent += 1
    print(f"Queued {sent} reminder(s).")
    return 0


def cmd_remind_ending(args):
    """Queue an email to each guest whose reservation runs out in the next two days (app.send_hold_endings), with the
    page where they can extend it. Once per end date; safe to run daily."""
    base = os.environ.get("OB_BASE_URL", "").rstrip("/")
    if not base:
        print("OB_BASE_URL is not set (instance/ob.env) — not queuing reminders with broken links.")
        return 1
    import app as A
    with A.app.test_request_context("/", base_url=base):
        db = _open()
        A.g.db = db
        sent = A.send_hold_endings(db)
    print(f"Queued {sent} email(s) about reservations that are about to run out.")
    return 0


def cmd_remind_guests(args):
    """Queue the one "remind me before the simcha" email for each guest whose date has come (app.send_guest_reminders)
    and delete the row; rows for closed, draft or past registries are deleted unsent. Safe to run daily."""
    base = os.environ.get("OB_BASE_URL", "").rstrip("/")
    if not base:
        print("OB_BASE_URL is not set (instance/ob.env) — not queuing reminders with broken links.")
        return 1
    import app as A
    with A.app.test_request_context("/", base_url=base):
        db = _open()
        A.g.db = db
        sent, dropped = A.send_guest_reminders(db)
    print(f"Queued {sent} guest reminder(s); dropped {dropped} for closed or past registries.")
    return 0


def cmd_remind_dates(args):
    """Queue the emails about dates people asked us to remember, three weeks before each (app.send_simcha_dates). Daily."""
    base = os.environ.get("OB_BASE_URL", "").rstrip("/")
    if not base:
        print("OB_BASE_URL is not set (instance/ob.env) — not queuing reminders with broken links.")
        return 1
    import app as A
    with A.app.test_request_context("/", base_url=base):
        db = _open()
        A.g.db = db
        print(f"Queued {A.send_simcha_dates(db)} reminder(s) of a simcha.")
    return 0


def cmd_forget_old(args):
    """Delete what we said we'd delete by a date (app.forget_old). Daily, before the backup."""
    import app as A
    db = _open()
    print(f"Deleted {A.forget_old(db)} old row(s).")
    db.close()
    return 0


def cmd_concierge_digest(args):
    """Email the operator the concierge requests that need something today (app.send_concierge_digest); nothing
    is sent when nothing is due. Part of `daily`."""
    base = os.environ.get("OB_BASE_URL", "").rstrip("/")
    if not base:
        print("OB_BASE_URL is not set (instance/ob.env) — not queuing the concierge digest with broken links.")
        return 1
    import app as A
    with A.app.test_request_context("/", base_url=base):
        db = _open()
        A.g.db = db
        n = A.send_concierge_digest(db)
    print(f"Concierge digest: {n} request(s) to do" + ("" if n else ", nothing sent") + ".")
    return 0


def cmd_weekly_summary(args):
    """Queue the couples' weekly summary (app.send_digests). Safe to schedule daily: each person gets at
    most one a week, and only when there's something new or waiting."""
    base = os.environ.get("OB_BASE_URL", "").rstrip("/")
    if not base:
        print("OB_BASE_URL is not set (instance/ob.env) — not queuing summaries with broken links.")
        return 1
    import app as A
    with A.app.test_request_context("/", base_url=base):
        db = _open()
        A.g.db = db
        n = A.send_digests(db)
    print(f"Queued {n} weekly summar{'y' if n == 1 else 'ies'}.")
    return 0


def cmd_check(args):
    """Read-only: never migrates, so it's safe to run against any copy of the DB."""
    problems = []
    db = _open(migrate=False)
    if not ob_db.has_table(db, "admins"):
        # a brand-new (or wrong) database file: nothing below can be checked yet
        print(f"PROBLEM: {_db_path()} has no OurBayis tables yet — start the app once (or run "
              "`python manage.py stats`) to create them, or check OB_DB_PATH points at the real database")
        return 1
    pending = ob_db.pending_migrations(db)
    if pending:
        problems.append(f"{len(pending)} pending migration(s) — they run automatically when the"
                        " app starts (or via any other manage.py command); back up first")
    integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
    if integrity != "ok":
        problems.append(f"integrity_check: {integrity}")
    fk = db.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        problems.append(f"foreign_key_check found {len(fk)} violation(s)")
    n_admins = db.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if n_admins == 0:
        problems.append("no admins exist — run `python manage.py create-admin <username>`")
    secure = os.environ.get("OB_SECURE_COOKIES") or os.environ.get("OB_ENV") == "production"
    if secure and not os.environ.get("OB_SECRET_KEY"):
        problems.append("OB_SECURE_COOKIES set but OB_SECRET_KEY missing")
    elif secure and ob_security.weak_secret(os.environ.get("OB_SECRET_KEY")):
        problems.append("OB_SECRET_KEY is a placeholder or under 32 characters — run "
                        "`python manage.py setup-server` to make a random one, then Reload")
    base_url = os.environ.get("OB_BASE_URL", "")
    if re.search(r"REPLACE|example\.com", base_url, re.I):
        problems.append(f"OB_BASE_URL is still a placeholder ({base_url}) — run `python manage.py setup-server`")
    warnings = _config_warnings(db, problems)
    for w in warnings:
        print(f"WARNING: {w}")
    if problems:
        for p in problems:
            print(f"PROBLEM: {p}")
        return 1
    print("OK — no problems found." + (f" ({len(warnings)} warning(s) above.)" if warnings else ""))
    return 0


def _config_warnings(db, problems):
    """Settings that fail quietly on a live server. Appends hard failures to `problems`,
    returns the softer ones (printed, exit code unaffected)."""
    warnings = []
    host = os.environ.get("OB_SMTP_HOST", "")
    user = os.environ.get("OB_SMTP_USER", "")
    pw = os.environ.get("OB_SMTP_PASS", "")
    if any((host, user, pw)) and not all((host, user, pw)):
        missing = [n for n, v in (("OB_SMTP_HOST", host), ("OB_SMTP_USER", user), ("OB_SMTP_PASS", pw)) if not v]
        problems.append(f"email is half set up — missing {', '.join(missing)}: nothing can send "
                        "(fix instance/ob.env, then `python manage.py test-mail you@example.com`)")
    elif not host:
        warnings.append("email is off (no OB_SMTP_*): /forgot sends people to /contact and guest "
                        "emails wait in the outbox — see DEPLOY_AI.md 4b")
    base = os.environ.get("OB_BASE_URL", "")
    if not base:
        warnings.append("OB_BASE_URL is not set — links in emails queued by manage.py (reminders) "
                        "can't be built; set it to https://your-domain in instance/ob.env")
    elif not base.startswith("https://"):
        warnings.append(f"OB_BASE_URL is not https ({base}) — links in emails and share previews use it")
    elif not (os.environ.get("OB_SECURE_COOKIES") or os.environ.get("OB_ENV") == "production"):
        warnings.append("OB_BASE_URL is https but neither OB_ENV=production nor OB_SECURE_COOKIES is "
                        "set — login cookies aren't marked Secure")
    notify = os.environ.get("OB_NOTIFY_EMAIL", "")
    if not ob_security.valid_email(notify):
        warnings.append("OB_NOTIFY_EMAIL is not set to one valid address — contact messages and "
                        "product requests only show up in /admin, with no email to you")
    if not os.environ.get("OB_ACCESSIBILITY_CONTACT", "").strip():
        warnings.append("OB_ACCESSIBILITY_CONTACT is not set — the accessibility statement (/accessibility) "
                        "shows no named contact; the regulations expect one (free text, e.g. "
                        "\"Name, phone, email\"; set it in instance/ob.env)")
    failed = db.execute("SELECT COUNT(*) FROM mail_outbox WHERE status='failed'").fetchone()[0]
    if failed:
        warnings.append(f"{failed} email(s) failed for good — see /admin/outbox (Retry is there)")
    import i18n
    if not i18n.TERMS_REVIEWED:
        warnings.append("the Terms of use page (/terms) is still a draft: review templates/terms.html + the "
                        "terms_* strings in i18n.py, then set TERMS_REVIEWED = True there")
    if not os.environ.get("OB_RATES"):
        rates_file = BASE / "instance" / "rates.json"
        if not rates_file.exists():
            warnings.append("no exchange rates yet — the ≈ $ estimates use the built-in 3.1; run "
                            "`python manage.py fetch-rates` and schedule it daily")
        else:
            age_days = (datetime.now().timestamp() - rates_file.stat().st_mtime) / 86400
            if age_days > 7:
                warnings.append(f"instance/rates.json is {int(age_days)} days old — is the daily "
                                "`fetch-rates` task still running?")
    # guests see "Price checked <date>" on these; a month-old check is due for another look
    stale = db.execute(
        "SELECT COUNT(*) FROM catalog_items WHERE active=1 AND price_status='verified' AND"
        " (price_checked_at IS NULL OR price_checked_at='' OR"
        " date(substr(price_checked_at, 1, 10)) < date('now', '-30 days'))").fetchone()[0]
    if stale:
        warnings.append(f"{stale} catalog price(s) not re-checked in 30+ days — /admin/catalog?stale=1")
    return warnings


def cmd_stats(args):
    db = _open()
    for label, sql in (
        ("users", "SELECT COUNT(*) FROM users"),
        ("registries", "SELECT COUNT(*) FROM registries"),
        ("claims", "SELECT COUNT(*) FROM claims"),
        ("claims reserved", "SELECT COUNT(*) FROM claims WHERE status='reserved'"),
        ("mail queued", "SELECT COUNT(*) FROM mail_outbox WHERE status='queued'"),
    ):
        n = db.execute(sql).fetchone()[0]
        print(f"{label}: {n}")
    return 0


def insights_lines(d):
    """Plain-text headline numbers from app.insights_data() (same figures as /admin/insights)."""
    def pc(p):
        return "-" if p is None else f"{p}%"
    g, c, k, m = d["guests"], d["clicks"], d["catalog"], d["mail"]
    out = [f"Insights: {'all time' if d['days'] is None else 'last %d days' % d['days']}",
           f"page views: {d['views_total']}"]
    out += [f"  {s['label']}: {s['n']} ({pc(s['pct'])} of previous step)" for s in d["funnel"]]
    out += [f"reservations: {g['reservations']} (avg {g['avg_per_registry']} per active registry)",
            f"cash gifts: {g['cash']['n']} (pledged {g['cash']['pledged']}, reported {g['cash']['reported']},"
            f" received {g['cash']['received']} ILS)",
            f"chip-ins: {g['chip']['n']} (pledged {g['chip']['pledged']}, reported {g['chip']['reported']},"
            f" received {g['chip']['received']} ILS)",
            f"brachos: {g['brachos']}",
            f"US details opened by guests: {g['us_shown'][0]} ({g['us_registries']} registries have them)",
            f"store clicks: {c['period'][0]} (tagged {c['tagged'][0]}); lifetime {c['lifetime']},"
            f" covered by a rule {pc(c['covered_pct'])}",
            f"catalog: {k['active']} active, {k['with_link']} linked, {k['verified']} verified,"
            f" {k['stale']} stale, {k['zero_clicks']} zero-click, {k['hosts_without_rule']} hosts without a rule",
            f"product requests: {k['requests_new']} new",
            f"concierge requests: {k['concierge_new']} new",
            f"mail: {m['queued']} queued, {m['failed']} failed, SMTP {'configured' if m['smtp'] else 'not configured'}"]
    return out


def cmd_insights(args):
    """Read-only business headline numbers (the /admin/insights page, as text)."""
    import app as A
    with A.app.test_request_context("/"):
        db = _open()
        A.g.db = db
        d = A.insights_data(db, args.days if args.days and args.days > 0 else None)
    print("\n".join(insights_lines(d)))
    return 0


def cmd_seed_sync(args):
    import json
    seed_path = BASE / "seed_catalog.json"
    seed = json.loads(seed_path.read_text(encoding="utf-8"))
    db = _open()
    if args.fields:
        fields = [f.strip() for f in args.fields.split(",") if f.strip()]
        with ob_db.write_txn(db):
            diffs = ob_db.seed_overwrite(db, seed.get("items", []), fields, dry_run=(not args.apply))
        if not diffs:
            print("No differences.")
        else:
            print(f"{'seed_key':<30} {'name':<40} {'field':<14} {'old':<20} {'new':<20}")
            for key, name, field, old, new in diffs:
                print(f"{key:<30} {name[:38]:<40} {field:<14} {str(old)[:18]:<20} {str(new)[:18]:<20}")
        print(f"\n{len(diffs)} field(s) would change." if (not args.apply)
              else f"\n{len(diffs)} field(s) changed.")
    else:
        with ob_db.write_txn(db):
            counters = ob_db.seed_sync(db, seed.get("items", []), dry_run=(not args.apply))
        verb = "would be" if (not args.apply) else ""
        print(f"Adopted {counters['adopted']} legacy row(s), inserted {counters['inserted']}"
              f" new row(s) {verb}, {counters['unchanged']} already in sync.")
    return 0


def cmd_refresh_registry_links(args):
    db = _open()
    with ob_db.write_txn(db):
        notes = []
        diffs = ob_db.refresh_registry_links(db, dry_run=(not args.apply), notes=notes)
    if not diffs:
        print("No differences.")
    else:
        print(f"{'item_id':<10} {'field':<10} {'old':<40} {'new':<40}")
        for item_id, field, old, new in diffs:
            print(f"{item_id:<10} {field:<10} {str(old)[:38]:<40} {str(new)[:38]:<40}")
    print(f"\n{len(diffs)} field(s) would change." if (not args.apply)
          else f"\n{len(diffs)} field(s) changed.")
    for note in notes:
        print("price kept (chip-ins): " + note)
    return 0


def cmd_check_prices(args):
    import ob_pricecheck as pc
    delay = args.delay
    if delay < pc.MIN_DELAY:
        print(f"--delay raised to the minimum of {pc.MIN_DELAY:g}s.")
        delay = pc.MIN_DELAY
    if args.write_seed and not args.apply:
        print("--write-seed only works together with --apply.", file=sys.stderr)
        return 2
    db = _open()
    try:
        res = pc.run(db, stores=args.store or None, older_than=args.older_than, limit=args.limit, delay=delay)
    except Exception as e:  # internal error
        print(f"check-prices failed: {e!r}", file=sys.stderr)
        return 1
    rows = res["rows"]
    print(f"{'item':<38} {'store':<22} {'old':>6} {'new':>6} {'change':>8}  status")
    for r in rows:
        new = "-" if r["new"] is None else str(r["new"])
        ch = "-" if r["pct"] is None else f"{r['pct']:+.1f}%"
        print(f"{r['item']['name'][:37]:<38} {r['host'][:21]:<22} {r['old']:>6} {new:>6} {ch:>8}  "
              f"{r['status']}{' - ' + r['detail'] if r['detail'] else ''}")
    for h, n in sorted(res["skipped"].items()):
        print(f"skipped (store blocks reading or returns wrong products): {h} - {n} item(s) not requested")
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    pics = sum(1 for r in rows if "picture differs" in r["detail"])
    print("\nSummary: " + ", ".join(f"{counts.get(s, 0)} {s}" for s in pc.STATUSES if s != "skipped")
          + f", {counts.get('skipped', 0) + sum(res['skipped'].values())} skipped"
          + (f"; {pics} with a different picture (never replaced)" if pics else ""))
    if args.apply:
        ids = [r["check_id"] for r in rows if r["check_id"] and r["status"] in pc.APPLICABLE]
        counts2, seed_pairs = pc.apply_rows(db, ids)
        print(f"Applied {counts2['applied']} (not applied: {sum(counts2.values()) - counts2['applied']}).")
        if args.write_seed:
            seed_path = Path(args.seed_file) if args.seed_file else BASE / "seed_catalog.json"
            done = pc.write_seed(seed_path, pc.merge_changes(seed_pairs))
            print(f"Seed file updated for {len(done)} item(s): {seed_path}")
    else:
        print("Dry run: nothing changed except the price_checks log. Add --apply to write the prices and stock changes.")
    return 0


def cmd_check_links(args):
    import ob_linkcheck as lc
    db = _open()
    try:
        res = lc.run(db, limit=args.limit, host=args.host, apply=args.apply)
    except Exception as e:  # internal error
        print(f"check-links failed: {e!r}", file=sys.stderr)
        return 1
    rows = res["rows"]
    counts = {s: 0 for s in lc.STATUSES}
    for r in rows:
        counts[r["status"]] += 1
    for st in ("broken", "moved", "refused", "error"):
        for r in rows:
            if r["status"] == st:
                extra = f" -> {r['final_url']}" if st == "moved" else ""
                print(f"{st:<8} {r['kind']:<5} {r['name'][:36]:<36} {r['http_status'] or '-':>4}  "
                      f"{r['url']}{extra}{' (' + r['detail'] + ')' if r['detail'] else ''}")
    for h, n in sorted(res["not_checked"].items()):
        print(f"not checked: {h} - {n} link(s)/picture(s)")
    print("\nSummary: " + ", ".join(f"{counts[s]} {s}" for s in lc.STATUSES)
          + f", {sum(res['not_checked'].values())} not checked ({res['requests']} requests)")
    if args.apply:
        print(f"Cleared {len(res['cleared'])} broken picture(s); store links are never changed.")
    else:
        print("Report only: nothing changed except the link_checks log. Add --apply to clear broken pictures.")
    return 0


def cmd_import_feed(args):
    import ob_feed
    import ob_pricecheck as pc
    if args.write_seed and not args.apply:
        print("--write-seed only works together with --apply.", file=sys.stderr)
        return 2
    try:
        products = ob_feed.parse_feed(args.file)
    except (OSError, ob_feed.FeedError) as e:
        print(f"import-feed failed: {e}", file=sys.stderr)
        return 1
    db = _open()
    store = pc.norm_host(args.store_host)
    rows = ob_feed.match(db, products, store)
    print(f"Feed: {len(products)} product(s); catalog items for {store}: {len(rows)}")
    shown = [r for r in rows if r["status"] in ("changed", "out of stock", "back in stock", "mismatch", "no price")]
    if shown:
        print(f"{'item':<38} {'old':>6} {'new':>6} {'change':>8}  status")
    for r in shown:
        new = "-" if r["new"] is None else str(r["new"])
        ch = "-" if r["pct"] is None else f"{r['pct']:+.1f}%"
        print(f"{r['item']['name'][:37]:<38} {r['old']:>6} {new:>6} {ch:>8}  "
              f"{r['status']}{' - ' + r['detail'] if r['detail'] else ''}")
    counts = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("\nSummary: " + ", ".join(f"{counts.get(s, 0)} {s}" for s in
                                   ("same", "changed", "out of stock", "back in stock", "no price", "mismatch", ob_feed.NOT_IN_FEED)))
    if args.apply:
        counts2, seed_pairs = ob_feed.apply(db, rows, store)
        print(f"Applied {counts2['applied']} (not applied: {sum(counts2.values()) - counts2['applied']}).")
        if args.write_seed:
            seed_path = Path(args.seed_file) if args.seed_file else BASE / "seed_catalog.json"
            done = pc.write_seed(seed_path, pc.merge_changes(seed_pairs))
            print(f"Seed file updated for {len(done)} item(s): {seed_path}")
    else:
        print("Dry run: nothing changed except the price_checks log. Add --apply to write the prices and stock changes.")
    if args.candidates:
        cands = ob_feed.candidates(products, db)
        ob_feed.write_candidates_csv(args.candidates, cands)
        print(f"Wrote {len(cands)} candidate product(s) not in the catalog to {args.candidates} (review by hand; nothing was added).")
    return 0


def cmd_fetch_rates(args):
    import ob_money
    try:
        rates, date = ob_money.fetch_rates()
    except Exception as exc:  # noqa: BLE001 — a failed fetch must leave the old file alone
        print(f"fetch-rates failed: {exc}")
        return 1
    print(f"rates as of {date} (ILS per unit): " + ", ".join(f"{k} {v}" for k, v in rates.items()))
    print(f"written to {ob_money.RATES_FILE}")
    return 0


def main():
    p = argparse.ArgumentParser(prog="manage.py")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("setup-server", help="write instance/ob.env for the live server (asks questions)")
    sp.add_argument("--domain", default=None, help="e.g. www.ourbayis.com")
    sp.add_argument("--email", default=None, help="Gmail address that sends the mail ('' = none)")
    sp.add_argument("--notify", default=None, help="where messages/requests go (default: the Gmail address)")
    sp.add_argument("--concierge", choices=("0", "1"), default=None)
    sp.add_argument("--yes", action="store_true", help="ask nothing: keep saved values, use the flags given")
    sp.set_defaults(fn=cmd_setup_server)

    sp = sub.add_parser("daily", help="all the daily jobs in one scheduled task")
    sp.set_defaults(fn=cmd_daily)

    sp = sub.add_parser("create-admin")
    sp.add_argument("username")
    sp.set_defaults(fn=cmd_create_admin)

    sp = sub.add_parser("backup")
    sp.add_argument("--dest", default=None)
    sp.add_argument("--keep", type=int, default=14,
                    help="keep only the newest N backups in backups/ (default 14; 0 = keep all)")
    sp.set_defaults(fn=cmd_backup)

    sp = sub.add_parser("send-mail")
    sp.add_argument("--limit", type=int, default=50)
    sp.set_defaults(fn=cmd_send_mail)

    sp = sub.add_parser("test-mail", help="send one test email now and show any SMTP error")
    sp.add_argument("to")
    sp.set_defaults(fn=cmd_test_mail)

    sp = sub.add_parser("cancel-unpaid", help="cancel orders not paid for by the date in their quote (schedule daily)")
    sp.set_defaults(fn=cmd_cancel_unpaid)

    sp = sub.add_parser("remind-unpaid", help="remind guests whose quote is waiting for payment (schedule daily)")
    sp.set_defaults(fn=cmd_remind_unpaid)

    sp = sub.add_parser("nudge-couples", help="email couples who signed up and stopped halfway (schedule daily)")
    sp.set_defaults(fn=cmd_nudge_couples)

    sp = sub.add_parser("pool-mails", help="email people collecting for a gift with friends: who joined, time to order (schedule daily)")
    sp.set_defaults(fn=cmd_pool_mails)

    sp = sub.add_parser("expire-claims")
    sp.set_defaults(fn=cmd_expire_claims)

    sp = sub.add_parser("remind-claims",
                        help="queue one nudge per stale reservation that has a guest email")
    sp.add_argument("--dry-run", action="store_true")
    sp.set_defaults(fn=cmd_remind_claims)

    sp = sub.add_parser("concierge-digest", help="email the operator today's concierge to-do list")
    sp.set_defaults(fn=cmd_concierge_digest)

    sp = sub.add_parser("remind-ending", help="email guests whose reservation runs out within two days (schedule daily)")
    sp.set_defaults(fn=cmd_remind_ending)

    sp = sub.add_parser("remind-guests",
                        help="queue the one 'remind me before the simcha' email per due guest request (schedule daily)")
    sp.set_defaults(fn=cmd_remind_guests)

    sp = sub.add_parser("remind-dates", help="email people three weeks before a simcha they asked us to remember (schedule daily)")
    sp.set_defaults(fn=cmd_remind_dates)

    sp = sub.add_parser("forget-old", help="delete what the privacy page gives a last day (schedule daily)")
    sp.set_defaults(fn=cmd_forget_old)

    sp = sub.add_parser("weekly-summary", help="queue the couples' weekly summary email (schedule daily)")
    sp.set_defaults(fn=cmd_weekly_summary)

    sp = sub.add_parser("check")
    sp.set_defaults(fn=cmd_check)

    sp = sub.add_parser("stats")
    sp.set_defaults(fn=cmd_stats)

    sp = sub.add_parser("insights", help="print the /admin/insights headline numbers")
    sp.add_argument("--days", type=int, default=30, help="period length in days (default 30; 0 = all time)")
    sp.set_defaults(fn=cmd_insights)

    sp = sub.add_parser("seed-sync")
    sp.add_argument("--apply", action="store_true",
                     help="write changes (default is a dry run)")
    sp.add_argument("--fields", default="",
                     help="comma list (e.g. price_nis,url,image,store,brand,featured):"
                          " explicitly overwrite these fields from the seed by seed_key."
                          " Without --fields, only adopts/inserts (never overwrites).")
    sp.set_defaults(fn=cmd_seed_sync)

    sp = sub.add_parser("fetch-rates",
                        help="pull ECB reference rates (frankfurter.app) into instance/rates.json")
    sp.set_defaults(fn=cmd_fetch_rates)

    sp = sub.add_parser("check-prices",
                        help="re-read store pages and report price changes (dry run unless --apply)")
    sp.add_argument("--store", action="append", help="store host (repeatable); default: every readable host")
    sp.add_argument("--older-than", type=int, default=21, help="only items checked more than N days ago (default 21)")
    sp.add_argument("--limit", type=int, default=60, help="max items to fetch (default 60)")
    sp.add_argument("--apply", action="store_true", help="write same/changed prices to the catalog")
    sp.add_argument("--write-seed", action="store_true", help="with --apply: also edit seed_catalog.json")
    sp.add_argument("--delay", type=float, default=3.0, help="seconds between requests to one host (min 2)")
    sp.add_argument("--seed-file", default="", help=argparse.SUPPRESS)
    sp.set_defaults(fn=cmd_check_prices)

    sp = sub.add_parser("check-links",
                        help="check store links and pictures (never ksp / payngo / homecenter); report only unless --apply")
    sp.add_argument("--limit", type=int, default=None, help="max links/pictures to check (oldest checked first)")
    sp.add_argument("--host", default="", help="only this store/picture host")
    sp.add_argument("--apply", action="store_true", help="clear broken pictures (store links are never changed)")
    sp.set_defaults(fn=cmd_check_links)

    sp = sub.add_parser("import-feed",
                        help="read a store's Google Merchant/Zap product feed file (XML or CSV): update matching "
                             "catalog items' price+stock (dry run unless --apply); never adds items")
    sp.add_argument("file", help="the downloaded feed file")
    sp.add_argument("--store-host", required=True, help="store host, e.g. www.vardinon.co.il")
    sp.add_argument("--apply", action="store_true", help="write the prices and stock changes to the catalog")
    sp.add_argument("--write-seed", action="store_true", help="with --apply: also edit seed_catalog.json")
    sp.add_argument("--candidates", default="", help="write feed products not in the catalog to this CSV (for review)")
    sp.add_argument("--seed-file", default="", help=argparse.SUPPRESS)
    sp.set_defaults(fn=cmd_import_feed)

    sp = sub.add_parser("refresh-registry-links")
    sp.add_argument("--apply", action="store_true",
                     help="write changes (default is a dry run)")
    sp.set_defaults(fn=cmd_refresh_registry_links)

    args = p.parse_args()
    ob_mail.by_itself = args.cmd in REST_JOBS
    code = args.fn(args) or 0
    ob_mail.by_itself = False
    if ob_mail.queued and args.fn not in (cmd_daily, cmd_send_mail):   # those two send by themselves
        cmd_send_mail(argparse.Namespace(limit=200))
    sys.exit(code)


if __name__ == "__main__":
    main()
