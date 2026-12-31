# -*- coding: utf-8 -*-
"""OurBayis database layer — connection, versioned migrations, transactions.

Design (see SPEC_V3.md "Module layout" + "Schema v3"):
- `connect(path)` opens a sqlite3 connection tuned for a small server-rendered
  site sharing one file on disk: short busy timeout + retrying writers instead
  of WAL (OneDrive/PythonAnywhere filesystems don't like WAL).
- `MIGRATIONS` is an ordered list of idempotent functions, tracked in
  `schema_migrations`. `migrate(db)` applies whichever haven't run yet.
- `write_txn(db)` is the only place multi-statement writes should happen:
  BEGIN IMMEDIATE + bounded retry on SQLITE_BUSY, commit/rollback for you.
- `backup(src, dst)` makes an online backup and verifies it.
"""
import contextlib
import json
import sqlite3
import time
import unicodedata
from datetime import datetime, timezone
import re
from pathlib import Path

from werkzeug.security import generate_password_hash

import ob_security

BASE = Path(__file__).resolve().parent


def connect(path):
    """Open a tuned connection: Row factory, autocommit (isolation_level=None)
    so callers explicitly opt into transactions via write_txn(), FK enforcement,
    and a generous busy timeout so concurrent readers/writers don't fail fast."""
    db = sqlite3.connect(str(path), timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.execute("PRAGMA busy_timeout = 10000")
    return db


def has_column(db, table, col):
    rows = db.execute(f"PRAGMA table_info({table})").fetchall()
    return any(r["name"] == col for r in rows)


def has_table(db, table):
    return db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone() is not None


def _add_column(db, table, coldef):
    """coldef e.g. 'archived INTEGER DEFAULT 0' — idempotent via has_column."""
    col = coldef.split()[0]
    if not has_column(db, table, col):
        db.execute(f"ALTER TABLE {table} ADD COLUMN {coldef}")


def _slugify(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text or "item"


# ------------------------------------------------------------------ migrations
def _exec_statements(db, script):
    """Run each ';'-terminated statement in `script` via db.execute() instead of
    executescript() — executescript() implicitly commits any open transaction,
    which breaks the manual BEGIN IMMEDIATE ... COMMIT that write_txn() manages."""
    for stmt in script.split(";"):
        stmt = stmt.strip()
        if stmt:
            db.execute(stmt)


def _m001_initial_schema(db):
    """The original tables, as CREATE TABLE IF NOT EXISTS — safe on a fresh DB
    and a no-op on an existing one (columns added later live in later migrations)."""
    _exec_statements(db, """
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      email TEXT UNIQUE NOT NULL,
      pw_hash TEXT NOT NULL,
      name TEXT DEFAULT '',
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS registries (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      slug TEXT UNIQUE NOT NULL,
      title TEXT NOT NULL,
      title_he TEXT DEFAULT '',
      couple_names TEXT NOT NULL,
      couple_names_he TEXT DEFAULT '',
      event_type TEXT DEFAULT 'wedding',
      event_date TEXT DEFAULT '',
      city TEXT DEFAULT '',
      message TEXT DEFAULT '',
      message_he TEXT DEFAULT '',
      paypal_url TEXT DEFAULT '',
      stripe_url TEXT DEFAULT '',
      bit_url TEXT DEFAULT '',
      is_public INTEGER DEFAULT 1,
      views INTEGER DEFAULT 0,
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS registry_items (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
      catalog_id INTEGER,
      name TEXT NOT NULL,
      name_he TEXT DEFAULT '',
      brand TEXT DEFAULT '',
      category TEXT DEFAULT 'home',
      price_nis INTEGER DEFAULT 0,
      store TEXT DEFAULT '',
      url TEXT DEFAULT '',
      image TEXT DEFAULT '',
      qty_wanted INTEGER DEFAULT 1,
      priority INTEGER DEFAULT 0,
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS claims (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
      item_id INTEGER REFERENCES registry_items(id) ON DELETE CASCADE,
      guest_name TEXT NOT NULL,
      guest_email TEXT DEFAULT '',
      message TEXT DEFAULT '',
      qty INTEGER DEFAULT 1,
      kind TEXT DEFAULT 'item',
      amount TEXT DEFAULT '',
      thanked INTEGER DEFAULT 0,
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS catalog_items (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      name_he TEXT DEFAULT '',
      brand TEXT DEFAULT '',
      category TEXT DEFAULT 'home',
      price_nis INTEGER DEFAULT 0,
      store TEXT DEFAULT '',
      url TEXT DEFAULT '',
      image TEXT DEFAULT '',
      active INTEGER DEFAULT 1,
      featured INTEGER DEFAULT 0,
      sort INTEGER DEFAULT 0,
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS bundles (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      slug TEXT UNIQUE NOT NULL,
      name TEXT NOT NULL,
      name_he TEXT DEFAULT '',
      tier TEXT DEFAULT 'basic',
      price_from INTEGER DEFAULT 0,
      description TEXT DEFAULT '',
      description_he TEXT DEFAULT '',
      items_text TEXT DEFAULT '',
      items_text_he TEXT DEFAULT '',
      active INTEGER DEFAULT 1,
      sort INTEGER DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS shana_requests (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      email TEXT DEFAULT '',
      whatsapp TEXT DEFAULT '',
      arrival TEXT DEFAULT '',
      city TEXT DEFAULT '',
      address TEXT DEFAULT '',
      bundle_slug TEXT DEFAULT '',
      notes TEXT DEFAULT '',
      status TEXT DEFAULT 'new',
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS messages (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT DEFAULT '',
      email TEXT DEFAULT '',
      topic TEXT DEFAULT '',
      body TEXT NOT NULL,
      resolved INTEGER DEFAULT 0,
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS ads (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      body TEXT DEFAULT '',
      image TEXT DEFAULT '',
      link_url TEXT DEFAULT '',
      active INTEGER DEFAULT 1,
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS admins (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      username TEXT UNIQUE NOT NULL,
      pw_hash TEXT NOT NULL,
      created_at TEXT DEFAULT (datetime('now'))
    );
    """)
    # columns that used to be bolted on via try/except ALTER in old init_db()
    for coldef in ("stripe_url TEXT DEFAULT ''", "bit_url TEXT DEFAULT ''",
                   "views INTEGER DEFAULT 0"):
        _add_column(db, "registries", coldef)
    _add_column(db, "catalog_items", "brand TEXT DEFAULT ''")
    _add_column(db, "registry_items", "brand TEXT DEFAULT ''")


def _m002_brand_backfill(db):
    """Carried over from the old init_db(): fill catalog brand from the seed
    file, then backfill registry_items that were copied before `brand` existed."""
    seed_path = BASE / "seed_catalog.json"
    if seed_path.exists():
        seed = json.loads(seed_path.read_text(encoding="utf-8"))
        for it in seed.get("items", []):
            if it.get("brand"):
                db.execute("UPDATE catalog_items SET brand=? WHERE name=? AND brand=''",
                           (it["brand"], it["name"]))
    db.execute("""
        UPDATE registry_items SET brand = (
            SELECT brand FROM catalog_items WHERE catalog_items.id = registry_items.catalog_id
        )
        WHERE (brand IS NULL OR brand = '') AND catalog_id IS NOT NULL
    """)


def _m003_session_versioning(db):
    _add_column(db, "users", "session_ver INTEGER DEFAULT 1")
    _add_column(db, "users", "deleted_at TEXT")
    _add_column(db, "admins", "session_ver INTEGER DEFAULT 1")


def _m004_registry_visibility(db):
    _add_column(db, "registries", "visibility TEXT DEFAULT 'unlisted'")
    if has_column(db, "registries", "is_public"):
        db.execute("UPDATE registries SET visibility='public' WHERE is_public=1"
                   " AND (visibility IS NULL OR visibility='')")
        db.execute("UPDATE registries SET visibility='unlisted' WHERE is_public=0"
                   " AND (visibility IS NULL OR visibility='')")
        db.execute("UPDATE registries SET visibility='unlisted' WHERE visibility IS NULL OR visibility=''")
    for coldef in ("paypal_provider TEXT DEFAULT ''", "stripe_provider TEXT DEFAULT ''",
                   "bit_provider TEXT DEFAULT ''", "display_currency TEXT DEFAULT 'ILS'",
                   "delivery_note TEXT DEFAULT ''", "delivery_note_he TEXT DEFAULT ''",
                   "preferences_json TEXT DEFAULT '{}'"):
        _add_column(db, "registries", coldef)


def _m005_registry_items_extra(db):
    for coldef in ("archived INTEGER DEFAULT 0", "note TEXT DEFAULT ''",
                   "note_he TEXT DEFAULT ''", "variant TEXT DEFAULT ''",
                   "overrides TEXT DEFAULT ''", "kind TEXT DEFAULT 'product'"):
        _add_column(db, "registry_items", coldef)


def _m006_claims_lifecycle(db):
    for coldef in (
        "status TEXT DEFAULT 'reserved'",
        "amount_minor INTEGER",
        "currency TEXT",
        "price_snapshot_minor INTEGER",
        "price_snapshot_currency TEXT",
        "token_hash TEXT",
        "token_created_at TEXT",
        "idempotency_key TEXT",
        "expires_at TEXT",
        "reported_at TEXT",
        "confirmed_at TEXT",
        "cancelled_at TEXT",
        "cancelled_by TEXT DEFAULT ''",
        "late INTEGER DEFAULT 0",
        "legacy INTEGER DEFAULT 0",
    ):
        _add_column(db, "claims", coldef)

    # migrate pre-lifecycle rows exactly once (legacy=0 marks "not yet migrated";
    # this whole block is idempotent because it only touches legacy=0 rows and
    # sets legacy=1 at the end of each branch)
    from ob_money import parse_legacy_amount  # local import: avoid a cycle at module load

    legacy_item_rows = db.execute(
        "SELECT id FROM claims WHERE legacy=0 AND kind='item'").fetchall()
    for r in legacy_item_rows:
        db.execute("UPDATE claims SET status='reserved', legacy=1, expires_at=NULL WHERE id=?",
                   (r["id"],))

    legacy_cash_rows = db.execute(
        "SELECT id, amount FROM claims WHERE legacy=0 AND kind='cash'").fetchall()
    for r in legacy_cash_rows:
        parsed = parse_legacy_amount(r["amount"] or "")
        if parsed:
            minor, code = parsed
            db.execute(
                "UPDATE claims SET status='reported', legacy=1, amount_minor=?, currency=? WHERE id=?",
                (minor, code, r["id"]))
        else:
            db.execute("UPDATE claims SET status='reported', legacy=1 WHERE id=?", (r["id"],))


def _m007_claim_events(db):
    db.execute("""
    CREATE TABLE IF NOT EXISTS claim_events (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      claim_id INTEGER NOT NULL REFERENCES claims(id) ON DELETE CASCADE,
      event TEXT NOT NULL,
      actor TEXT DEFAULT '',
      note TEXT DEFAULT '',
      created_at TEXT DEFAULT (datetime('now'))
    );
    """)


def _m008_password_resets(db):
    db.execute("""
    CREATE TABLE IF NOT EXISTS password_resets (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      token_hash TEXT NOT NULL,
      expires_at TEXT NOT NULL,
      used_at TEXT,
      created_at TEXT DEFAULT (datetime('now'))
    );
    """)


def _m009_rate_events(db):
    db.execute("""
    CREATE TABLE IF NOT EXISTS rate_events (
      bucket TEXT NOT NULL,
      key TEXT NOT NULL,
      ts REAL NOT NULL
    );
    """)


def _m010_mail_outbox(db):
    db.execute("""
    CREATE TABLE IF NOT EXISTS mail_outbox (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      to_addr TEXT NOT NULL,
      subject TEXT NOT NULL,
      body TEXT NOT NULL,
      status TEXT DEFAULT 'queued',
      attempts INTEGER DEFAULT 0,
      last_error TEXT DEFAULT '',
      next_attempt_at TEXT DEFAULT (datetime('now')),
      created_at TEXT DEFAULT (datetime('now')),
      sent_at TEXT
    );
    """)


def _m011_funnel_events(db):
    db.execute("""
    CREATE TABLE IF NOT EXISTS funnel_events (
      day TEXT NOT NULL,
      name TEXT NOT NULL,
      n INTEGER DEFAULT 0,
      PRIMARY KEY (day, name)
    );
    """)


def _m012_catalog_extra(db):
    for coldef in (
        "seed_key TEXT", "kind TEXT DEFAULT 'product'", "model TEXT DEFAULT ''",
        "variant TEXT DEFAULT ''", "image_credit TEXT DEFAULT ''",
        "price_status TEXT DEFAULT 'estimate'", "price_checked_at TEXT DEFAULT ''",
        "price_source TEXT DEFAULT ''", "availability TEXT DEFAULT 'unknown'",
        "notes TEXT DEFAULT ''", "notes_he TEXT DEFAULT ''",
        "starter_group TEXT DEFAULT ''", "clicks INTEGER DEFAULT 0",
        "updated_at TEXT",
    ):
        _add_column(db, "catalog_items", coldef)
    # one-time seed_key adoption for existing rows (by exact name), then a
    # unique index — later duplicates get a numeric suffix so the index holds
    rows = db.execute("SELECT id, name FROM catalog_items WHERE seed_key IS NULL").fetchall()
    used = {r["seed_key"] for r in db.execute(
        "SELECT seed_key FROM catalog_items WHERE seed_key IS NOT NULL")}
    for r in rows:
        base = _slugify(r["name"])
        key = base
        n = 2
        while key in used:
            key = f"{base}-{n}"
            n += 1
        used.add(key)
        db.execute("UPDATE catalog_items SET seed_key=? WHERE id=?", (key, r["id"]))
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_catalog_seed_key ON catalog_items(seed_key)")


def _m013_shana_extra(db):
    for coldef in (
        "neighborhood TEXT DEFAULT ''", "furnishing TEXT DEFAULT 'unknown'",
        "budget TEXT DEFAULT ''", "notes_internal TEXT DEFAULT ''",
        "next_action TEXT DEFAULT ''", "next_action_date TEXT DEFAULT ''",
        "quote_json TEXT DEFAULT '{}'",
    ):
        _add_column(db, "shana_requests", coldef)
    db.execute("UPDATE shana_requests SET status='completed' WHERE status='done'")


def _m015_registry_items_price_status(db):
    """Registry items copied from the catalog carry the catalog's price
    confidence forward (SPEC_V3 "Card rules": "checked 2026-07-05" vs
    "estimate"), and clicks for the /go/ handoff-click funnel."""
    for coldef in ("price_status TEXT DEFAULT 'estimate'", "price_checked_at TEXT DEFAULT ''",
                   "clicks INTEGER DEFAULT 0"):
        _add_column(db, "registry_items", coldef)
    db.execute("""
        UPDATE registry_items SET price_status = (
            SELECT price_status FROM catalog_items WHERE catalog_items.id = registry_items.catalog_id
        ), price_checked_at = (
            SELECT price_checked_at FROM catalog_items WHERE catalog_items.id = registry_items.catalog_id
        )
        WHERE catalog_id IS NOT NULL AND (price_status IS NULL OR price_status = 'estimate')
    """)


def _m016_registry_preview_flag(db):
    """`preferences_json` already exists on registries (m004) — used to store
    the dashboard checklist's visibility_reviewed_at / previewed flags. No
    schema change needed; this migration is a documented no-op placeholder so
    future readers of MIGRATIONS see the decision recorded (see PROJECT_KNOWLEDGE.md)."""
    pass


def _m017_account_deletion_index(db):
    db.execute("CREATE INDEX IF NOT EXISTS ix_users_deleted_at ON users(deleted_at)")


def _m019_claim_reminders(db):
    """One bounded reminder per reservation (`manage.py remind-claims`)."""
    _add_column(db, "claims", "reminded_at TEXT")


def _m018_registry_items_catalog_snapshot(db):
    """Registry items copied from the catalog also carry the catalog's `model`,
    `availability` (stock at last check) and bilingual `notes`, so a stock
    warning shown on /catalog never silently disappears once the item sits on
    a registry (review 2026-09-15). Backfilled from the catalog row; the
    couple's own `overrides` are respected by refresh_registry_links()."""
    for coldef in ("model TEXT DEFAULT ''", "availability TEXT DEFAULT 'unknown'",
                   "notes TEXT DEFAULT ''", "notes_he TEXT DEFAULT ''"):
        _add_column(db, "registry_items", coldef)
    db.execute("""
        UPDATE registry_items SET
          model = COALESCE((SELECT model FROM catalog_items WHERE catalog_items.id = registry_items.catalog_id), ''),
          availability = COALESCE((SELECT availability FROM catalog_items WHERE catalog_items.id = registry_items.catalog_id), 'unknown'),
          notes = COALESCE((SELECT notes FROM catalog_items WHERE catalog_items.id = registry_items.catalog_id), ''),
          notes_he = COALESCE((SELECT notes_he FROM catalog_items WHERE catalog_items.id = registry_items.catalog_id), '')
        WHERE catalog_id IS NOT NULL
    """)


def _m020_model_he(db):
    """Hebrew description line (`model_he`) for catalog items and the registry items
    copied from them — the model line carries facts guests need ("not sterling",
    "programmable, 3 heat settings"), so Hebrew pages shouldn't show it only in English.
    Filled from the seed by seed_sync (an _ADOPT_FIELDS field) and copied onto
    registry items here and by refresh_registry_links()."""
    _add_column(db, "catalog_items", "model_he TEXT DEFAULT ''")
    _add_column(db, "registry_items", "model_he TEXT DEFAULT ''")
    db.execute("""
        UPDATE registry_items SET
          model_he = COALESCE((SELECT model_he FROM catalog_items WHERE catalog_items.id = registry_items.catalog_id), '')
        WHERE catalog_id IS NOT NULL
    """)


def _m021_mail_reply_to(db):
    """Owner notifications (contact message, Shana lead) carry the sender's address as
    Reply-To, so hitting Reply in the owner's mail app answers the person, not the site."""
    _add_column(db, "mail_outbox", "reply_to TEXT DEFAULT ''")


def _m022_user_lang(db):
    """The couple's site language, so gift emails reach them in it (not in the language of
    the guest who triggered them). '' = unknown: falls back to the reader's language."""
    _add_column(db, "users", "lang TEXT DEFAULT ''")


def _m023_claim_lang(db):
    """The language the guest reserved in, so mail about their gift (received, released by the
    couple, reminders) reaches them in it. '' = before this existed: English + Hebrew."""
    _add_column(db, "claims", "lang TEXT DEFAULT ''")


def _m024_lead_lang(db):
    """The language a Shana Rishonah request was sent in, so the owner's first reply
    (prefilled WhatsApp / email on /admin/lead/<id>) is written in it."""
    _add_column(db, "shana_requests", "lang TEXT DEFAULT ''")


def _m025_claim_report_note(db):
    """What the guest tells the couple when they mark a gift bought/sent ("arriving Thursday,
    order no. 12345") — shown on the dashboard and in the couple's email."""
    _add_column(db, "claims", "report_note TEXT DEFAULT ''")


def _m026_registry_members(db):
    """Co-managers (2026-10-30): the chassan/kallah, a parent, whoever is helping. `registries.user_id`
    stays the single owner (payment links, who else can help, deleting the registry with the
    account); `registry_members` adds helpers — one registry per account, hence UNIQUE(user_id).
    Invites are single-use links; like guest links only a sha256 of the token is stored."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS registry_members (
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
          added_at TEXT NOT NULL DEFAULT (datetime('now')),
          PRIMARY KEY (registry_id, user_id)
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS registry_invites (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          token_hash TEXT NOT NULL UNIQUE,
          label TEXT NOT NULL DEFAULT '',
          created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
          created_at TEXT NOT NULL DEFAULT (datetime('now')),
          expires_at TEXT NOT NULL,
          used_at TEXT,
          used_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
          revoked_at TEXT
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS ix_registry_invites_reg ON registry_invites(registry_id)")


def _m027_member_notify(db):
    """A helper's own choice to get the gift emails too (reserved / cash / reported). Off by default:
    it's their inbox, so only they turn it on (on the people page)."""
    _add_column(db, "registry_members", "notify INTEGER NOT NULL DEFAULT 0")


def _m028_outside_gifts(db):
    """Gifts that came outside the list (2026-11-03): envelopes at the wedding, a gift handed over at
    the door. The couple notes them on the thank-you page so every thank-you is in one place; guests
    never see them and nothing here touches money (`gift` is free text like "a check")."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS outside_gifts (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          giver_name TEXT NOT NULL,
          gift TEXT NOT NULL DEFAULT '',
          message TEXT NOT NULL DEFAULT '',
          email TEXT NOT NULL DEFAULT '',
          lang TEXT NOT NULL DEFAULT 'en',
          thanked INTEGER NOT NULL DEFAULT 0,
          created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
          created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS ix_outside_gifts_reg ON outside_gifts(registry_id)")


def _m029_brachos(db):
    """Brachos (2026-11-03): a guest leaves the couple a wish without giving a gift. Only the couple
    (and their helpers) read them — thank-you page, keepsake, an email; never shown on the registry.
    `form_key` makes a double-submitted form one bracha."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS brachos (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          guest_name TEXT NOT NULL,
          message TEXT NOT NULL,
          lang TEXT NOT NULL DEFAULT '',
          form_key TEXT,
          created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS ix_brachos_reg ON brachos(registry_id)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_brachos_form_key ON brachos(registry_id, form_key)"
               " WHERE form_key IS NOT NULL")


def _m030_weekly_summary(db):
    """The weekly summary email (2026-11-03): on by default, off from the account page or the email's
    own link. `digest_at` is when the last one was queued (also the start of the next one's "new")."""
    _add_column(db, "users", "digest INTEGER NOT NULL DEFAULT 1")
    _add_column(db, "users", "digest_at TEXT")


def _m031_registry_closed(db):
    """After the simcha (2026-11-04): the couple can close the gift list. `closed_at` set = guests see
    a thank-you instead of the gifts (brachos stay open); NULL = open."""
    _add_column(db, "registries", "closed_at TEXT")


def _m032_affiliate_rules(db):
    """Affiliate engine: /go/ redirects tag the destination URL from these rules
    (see ob_affiliate.py). Stored store URLs are never modified."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS affiliate_rules (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          host TEXT NOT NULL UNIQUE,
          kind TEXT NOT NULL DEFAULT 'param' CHECK (kind IN ('param','wrap')),
          param TEXT NOT NULL DEFAULT '',
          value TEXT NOT NULL DEFAULT '',
          label TEXT NOT NULL DEFAULT '',
          active INTEGER NOT NULL DEFAULT 1,
          clicks INTEGER NOT NULL DEFAULT 0,
          created_at TEXT DEFAULT (datetime('now'))
        )
    """)


def _m033_chip_in(db):
    """Chip in (2026-11-11): a couple can open one big gift to contributions. Contributions are
    claims rows with kind='chip', qty=0 (so every SUM(qty) availability count ignores them) and
    amount_minor = the guest's amount."""
    _add_column(db, "registry_items", "chip_in INTEGER NOT NULL DEFAULT 0")


def _m034_affiliate_direct(db):
    """Per-rule 'link directly': the tagged store URL is linked as-is instead of through /go/
    (Amazon's programme rules dislike a redirect that hides the referring page)."""
    _add_column(db, "affiliate_rules", "direct INTEGER NOT NULL DEFAULT 0")


def _m014_indexes(db):
    db.execute("CREATE INDEX IF NOT EXISTS ix_claims_reg_item_status ON claims(registry_id, item_id, status)")
    db.execute("CREATE INDEX IF NOT EXISTS ix_claims_token_hash ON claims(token_hash)")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_claims_idempotency ON claims(idempotency_key) WHERE idempotency_key IS NOT NULL")
    db.execute("CREATE INDEX IF NOT EXISTS ix_registry_items_reg_archived ON registry_items(registry_id, archived)")
    db.execute("CREATE INDEX IF NOT EXISTS ix_rate_events_bucket_key_ts ON rate_events(bucket, key, ts)")
    db.execute("CREATE INDEX IF NOT EXISTS ix_mail_outbox_status_next ON mail_outbox(status, next_attempt_at)")
    db.execute("CREATE INDEX IF NOT EXISTS ix_catalog_active_cat_sort ON catalog_items(active, category, sort)")


# ------------------------------------------------------------------ catalog seed sync
# Metadata columns that "adoption" (matching a legacy no-seed_key row by exact
# name) is allowed to fill in — ONLY when the DB row still holds the column's
# schema default, so a manual admin edit is never clobbered. Never includes
# name/price/url/store/brand/active/featured — those are the couple/admin's.
_ADOPT_FIELDS = {
    "kind": "product",
    "starter_group": "",
    "price_status": "estimate",
    "price_checked_at": "",
    "price_source": "",
    "model": "",
    "model_he": "",
    "availability": "unknown",
    "notes": "",
    "notes_he": "",
    # store pictures (owner decision 2026-11-15): filled on a live DB only while still empty
    "image": "",
    "image_credit": "",
    # options + quality tiers (2026-11-15)
    "option_group": "",
    "tier": "standard",
}
TIERS = ("basic", "standard", "premium")


def seed_sync(db, seed_items, dry_run=False):
    """Sync `catalog_items` from the seed file's items (each with a stable
    `seed_key`). Three cases per seed row:
      1. seed_key already present in DB -> untouched (admin owns it now).
      2. No row has this seed_key, but a legacy row (seed_key IS NULL) has an
         exact name match -> "adopt": set its seed_key, and fill ONLY the
         metadata fields in _ADOPT_FIELDS that are still at their default.
         Never touches name/price/url/store/brand/active/featured.
      3. No row has this seed_key and no legacy name match -> INSERT a new
         row (including featured/starter_group, so a fresh install gets a
         working starter pack).
    Retired items (active=0) are matched by seed_key like any other row, so
    they are never re-inserted. A seed item with `"active": false` is inserted
    retired on a fresh install; on a live DB retire it with
    `seed-sync --fields active --apply` (seed_overwrite). Returns a dict of counters."""
    counters = dict(adopted=0, inserted=0, unchanged=0)
    have_keys = {r["seed_key"] for r in
                 db.execute("SELECT seed_key FROM catalog_items WHERE seed_key IS NOT NULL")}
    legacy_by_name = {r["name"]: r["id"] for r in
                      db.execute("SELECT id, name FROM catalog_items WHERE seed_key IS NULL")}
    for i, it in enumerate(seed_items):
        key = it["seed_key"]
        if it.get("tier") not in TIERS:  # unknown / missing tier -> the default
            it = dict(it, tier="standard")
        if key in have_keys:
            # Already keyed (migration 12 assigns seed_keys to legacy rows by
            # slugified name, so real installs land here, not in "adopt").
            # Fill ONLY metadata still at its default — never price/url/name/
            # store/brand/active/featured, which the admin owns.
            row = db.execute("SELECT * FROM catalog_items WHERE seed_key=?", (key,)).fetchone()
            sets, params = [], []
            for field, default in _ADOPT_FIELDS.items():
                if field in row.keys() and row[field] == default and it.get(field, default) != default:
                    sets.append(f"{field}=?")
                    params.append(it[field])
            if sets and not dry_run:
                params.append(row["id"])
                db.execute(f"UPDATE catalog_items SET {', '.join(sets)} WHERE id=?", params)
            counters["unchanged"] += 1
            continue
        legacy_id = legacy_by_name.get(it["name"])
        for old_name in it.get("legacy_names", []):  # renamed seed items still adopt their old row
            if legacy_id is None:
                legacy_id = legacy_by_name.get(old_name)
        if legacy_id is not None:
            counters["adopted"] += 1
            if dry_run:
                continue
            row = db.execute("SELECT * FROM catalog_items WHERE id=?", (legacy_id,)).fetchone()
            sets, params = ["seed_key=?"], [key]
            for field, default in _ADOPT_FIELDS.items():
                if field in row.keys() and row[field] == default and field in it:
                    sets.append(f"{field}=?")
                    params.append(it[field])
            params.append(legacy_id)
            db.execute(f"UPDATE catalog_items SET {', '.join(sets)} WHERE id=?", params)
        else:
            counters["inserted"] += 1
            if dry_run:
                continue
            db.execute(
                "INSERT INTO catalog_items (name, name_he, brand, category, price_nis, store,"
                " url, sort, seed_key, kind, featured, starter_group, price_status,"
                " price_checked_at, price_source, model, model_he, variant, availability, notes, notes_he, active)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (it["name"], it.get("name_he", ""), it.get("brand", ""),
                 it.get("category", "home"), it.get("price_nis", 0), it.get("store", ""),
                 it.get("url", ""), i, key, it.get("kind", "product"),
                 1 if it.get("featured") else 0, it.get("starter_group", ""),
                 it.get("price_status", "estimate"), it.get("price_checked_at", ""),
                 it.get("price_source", ""), it.get("model", ""), it.get("model_he", ""), it.get("variant", ""),
                 it.get("availability", "unknown"), it.get("notes", ""), it.get("notes_he", ""),
                 0 if it.get("active") is False else 1))
            if it.get("image"):
                db.execute("UPDATE catalog_items SET image=?, image_credit=? WHERE seed_key=?",
                           (it["image"], it.get("image_credit", ""), key))
            if it.get("option_group") or it["tier"] != "standard":
                db.execute("UPDATE catalog_items SET option_group=?, tier=? WHERE seed_key=?",
                           ((it.get("option_group") or "").strip()[:60], it["tier"], key))
    return counters


def seed_overwrite(db, seed_items, fields, dry_run=False):
    """Explicit admin-requested overwrite: for each seed item with a matching
    seed_key in the DB, set `fields` (a list like ['price_nis','url']) from
    the seed value if different. Returns a list of (seed_key, name, field,
    old, new) diff rows (always computed, even in dry-run)."""
    diffs = []
    by_key = {it["seed_key"]: it for it in seed_items if it.get("seed_key")}
    for row in db.execute("SELECT * FROM catalog_items WHERE seed_key IS NOT NULL"):
        it = by_key.get(row["seed_key"])
        if not it:
            continue
        sets, params = [], []
        for field in fields:
            if field not in it:
                continue
            new_val = it[field]
            old_val = row[field] if field in row.keys() else None
            if old_val != new_val:
                diffs.append((row["seed_key"], row["name"], field, old_val, new_val))
                sets.append(f"{field}=?")
                params.append(new_val)
        if sets and not dry_run:
            params.append(row["id"])
            db.execute(f"UPDATE catalog_items SET {', '.join(sets)} WHERE id=?", params)
    return diffs


def _chip_funded_minor(db, item_id):
    """Agorot guests have chipped in on an item: the same active-claim rule as app.item_claim_breakdown
    (reserved and not expired, reported, received). Kept here because that helper needs a Flask request."""
    now = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")
    return db.execute(
        "SELECT COALESCE(SUM(amount_minor),0) FROM claims WHERE item_id=? AND kind='chip'"
        " AND status IN ('reserved','reported','received')"
        " AND (expires_at IS NULL OR expires_at > ? OR status != 'reserved')", (item_id, now)).fetchone()[0]


def refresh_registry_links(db, dry_run=False, notes=None):
    """Copy url/image/store/brand/model/notes and the stock flag
    (`availability`) from catalog_items onto registry_items that came from
    the catalog (catalog_id set), for any of those fields the couple has NOT
    overridden (registry_items.overrides is a comma list). `availability` is
    always taken from the catalog (it describes the store, not the couple's
    wish). The registry price is the couple's snapshot and does not follow
    catalog price moves — except when the refresh swaps the link to a
    different product (the old one sold out), where the old price would
    describe nothing: then price_nis/price_status/price_checked_at come along,
    unless the couple set their own price (`price_nis` in overrides). Never
    touches name/qty/priority/note or any claim — a claim's
    `price_snapshot_minor`/`amount_minor` is the guest's committed amount and
    is left alone. A price change that would drop below what guests have already chipped in on the
    item is skipped (url/image/store/brand still update) and a line naming the item goes into
    `notes`, if a list is passed. Returns (registry_item_id, field, old, new)."""
    diffs = []
    fields = ("url", "image", "store", "brand", "model", "model_he", "availability", "notes", "notes_he")
    price_fields = ("price_nis", "price_status", "price_checked_at")
    rows = db.execute(
        "SELECT ri.*, c.url AS c_url, c.image AS c_image, c.store AS c_store,"
        " c.brand AS c_brand, c.model AS c_model, c.model_he AS c_model_he, c.availability AS c_availability,"
        " c.notes AS c_notes, c.notes_he AS c_notes_he, c.price_nis AS c_price_nis,"
        " c.price_status AS c_price_status, c.price_checked_at AS c_price_checked_at FROM registry_items ri"
        " JOIN catalog_items c ON c.id = ri.catalog_id"
        " WHERE ri.archived=0").fetchall()
    for row in rows:
        overrides = set(f for f in (row["overrides"] or "").split(",") if f)
        sets, params = [], []
        product_swapped = ("url" not in overrides and row["c_url"] and (row["url"] or "") != row["c_url"])
        follow_price = product_swapped and "price_nis" not in overrides
        if follow_price and row["c_price_nis"] != row["price_nis"]:
            funded = _chip_funded_minor(db, row["id"])
            if (row["c_price_nis"] or 0) * 100 < funded:
                follow_price = False
                if notes is not None:
                    notes.append(f"item {row['id']} ({row['name']}): kept price NIS {row['price_nis']}, the catalog's"
                                 f" NIS {row['c_price_nis']} is below the NIS {funded // 100} guests have chipped in")
        for field in fields + (price_fields if follow_price else ()):
            if field in overrides and field != "availability":
                continue
            old_val = row[field]
            new_val = row["c_" + field]
            if old_val != new_val:
                diffs.append((row["id"], field, old_val, new_val))
                sets.append(f"{field}=?")
                params.append(new_val)
        if sets and not dry_run:
            params.append(row["id"])
            db.execute(f"UPDATE registry_items SET {', '.join(sets)} WHERE id=?", params)
    return diffs


def _m035_shana_wanted_list(db):
    """The itemised list a visitor carried over from /setup-cost into a Shana Rishonah request
    (plain text, English names + store prices, written by the server)."""
    _add_column(db, "shana_requests", "wanted_list TEXT DEFAULT ''")


def _m036_catalog_options(db):
    """Options and quality tiers (2026-11-15): items that are alternatives for the same need share an
    `option_group` slug ('' = no alternatives); `tier` is basic|standard|premium, meaningful only
    inside a group. Both are _ADOPT_FIELDS, filled from the seed while still at the default."""
    _add_column(db, "catalog_items", "option_group TEXT DEFAULT ''")
    _add_column(db, "catalog_items", "tier TEXT DEFAULT 'standard'")


def _m037_mail_body_html(db):
    """Designed emails (2026-11-15): the HTML alternative of a queued message, beside the text
    `body`. NULL on older rows, which still send as plain text."""
    _add_column(db, "mail_outbox", "body_html TEXT")


def _m038_price_checks(db):
    """Price re-check log (2026-11-17): one row per catalog item per `manage.py check-prices` run.
    Money in minor units (agorot). `applied`=1 once the result was written to catalog_items."""
    db.execute("""
    CREATE TABLE IF NOT EXISTS price_checks (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      run_at TEXT NOT NULL,
      item_id INTEGER NOT NULL,
      host TEXT DEFAULT '',
      old_minor INTEGER,
      new_minor INTEGER,
      status TEXT NOT NULL,
      applied INTEGER DEFAULT 0,
      detail TEXT DEFAULT ''
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_price_checks_item ON price_checks(item_id, id)")


def _m039_product_requests(db):
    """"Can't find it? Ask us" (2026-12-05): what visitors tell us they are looking for. No IP is stored
    (the rate limit lives in rate_events); `link` and `email` are optional; the owner marks a row done."""
    db.execute("""
    CREATE TABLE IF NOT EXISTS product_requests (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      created_at TEXT NOT NULL DEFAULT (datetime('now')),
      text TEXT NOT NULL,
      link TEXT NOT NULL DEFAULT '',
      email TEXT NOT NULL DEFAULT '',
      lang TEXT NOT NULL DEFAULT '',
      status TEXT NOT NULL DEFAULT 'new'
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS ix_product_requests_status ON product_requests(status, id)")


def _m040_price_checks_stock(db):
    """Price checker reads stock too (2026-12-08): the page's availability ('in_stock' |
    'out_of_stock' | NULL = unknown) for each check row."""
    _add_column(db, "price_checks", "stock TEXT")


def _m041_concierge_requests(db):
    """"We'll order it for you" (2026-12-07): a guest abroad asks the owner to order a catalog gift. The site takes
    no payment; the owner emails a payment link by hand and moves `status` along. The recipient's address
    columns are blanked when a request is delivered or cancelled."""
    db.execute("""
    CREATE TABLE IF NOT EXISTS concierge_requests (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      created_at TEXT NOT NULL DEFAULT (datetime('now')),
      status TEXT NOT NULL DEFAULT 'new',
      catalog_id INTEGER,
      registry_id INTEGER,
      claim_id INTEGER,
      occasion TEXT NOT NULL DEFAULT '',
      item_price_nis INTEGER NOT NULL DEFAULT 0,
      fee_nis INTEGER NOT NULL DEFAULT 0,
      guest_name TEXT NOT NULL DEFAULT '',
      guest_email TEXT NOT NULL DEFAULT '',
      guest_phone TEXT NOT NULL DEFAULT '',
      guest_country TEXT NOT NULL DEFAULT '',
      recipient_name TEXT NOT NULL DEFAULT '',
      street TEXT NOT NULL DEFAULT '',
      apt TEXT NOT NULL DEFAULT '',
      city TEXT NOT NULL DEFAULT '',
      recipient_phone TEXT NOT NULL DEFAULT '',
      note TEXT NOT NULL DEFAULT '',
      currency TEXT NOT NULL DEFAULT 'USD',
      lang TEXT NOT NULL DEFAULT 'en',
      admin_note TEXT NOT NULL DEFAULT '',
      store_order_ref TEXT NOT NULL DEFAULT '',
      updated_at TEXT NOT NULL DEFAULT (datetime('now'))
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS ix_concierge_status ON concierge_requests(status, id)")


def _m042_bank_details(db):
    """"Sending from abroad?" (2026-12-08): an optional Israeli bank account the couple adds so guests abroad can
    send with a transfer service. Display only; the site never touches the money."""
    for col in ("bank_holder", "bank_code", "bank_branch", "bank_account", "bank_iban"):
        _add_column(db, "registries", col + " TEXT DEFAULT ''")


def _m043_members_many_registries(db):
    """Several registries per account (2026-12-10): `registry_members` loses UNIQUE(user_id) so one account can
    help with any number of registries (it already could own several: registries.user_id was never unique).
    Rebuilt by copy; PRIMARY KEY (registry_id, user_id) and the foreign keys stay, rows keep every column."""
    row = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='registry_members'").fetchone()
    db.execute("DROP TABLE IF EXISTS registry_members_new")
    db.execute("""
        CREATE TABLE registry_members_new (
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          added_at TEXT NOT NULL DEFAULT (datetime('now')),
          notify INTEGER NOT NULL DEFAULT 0,
          PRIMARY KEY (registry_id, user_id)
        )
    """)
    if row:
        db.execute("INSERT INTO registry_members_new (registry_id, user_id, added_at, notify)"
                   " SELECT registry_id, user_id, added_at, notify FROM registry_members")
        db.execute("DROP TABLE registry_members")
    db.execute("ALTER TABLE registry_members_new RENAME TO registry_members")
    db.execute("CREATE INDEX IF NOT EXISTS ix_registry_members_user ON registry_members(user_id)")


def _m044_registry_indexes(db):
    """Load check 2026-12-11 (22,000 registries, 880,000 items): every signed-in page looked up "your registry"
    with a full scan of registries (no index on user_id); the sitemap and the public registry search scanned it
    for visibility. Two indexes; no data change."""
    db.execute("CREATE INDEX IF NOT EXISTS ix_registries_user ON registries(user_id)")
    db.execute("CREATE INDEX IF NOT EXISTS ix_registries_visibility ON registries(visibility, closed_at)")


def _m045_link_checks(db):
    """Store link / picture check (2026-12-11): the latest `manage.py check-links` result per (item, kind), kind 'url'
    or 'image'. `url` is the address that was checked (so a later edit hides a stale row); `applied`=1 when --apply
    cleared a broken picture. Only the latest row per (item, kind) is kept."""
    db.execute("""
    CREATE TABLE IF NOT EXISTS link_checks (
      item_id INTEGER NOT NULL,
      kind TEXT NOT NULL,
      checked_at TEXT NOT NULL,
      status TEXT NOT NULL,
      http_status INTEGER,
      final_url TEXT DEFAULT '',
      url TEXT DEFAULT '',
      detail TEXT DEFAULT '',
      applied INTEGER DEFAULT 0,
      PRIMARY KEY (item_id, kind)
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS ix_link_checks_status ON link_checks(status)")


def _m046_guest_reminders(db):
    """"Remind me before the simcha" (2026-12-11): a guest leaves an email on a registry page and gets ONE email
    before the event. `send_on` is an ISO date; `token_hash` is the sha256 of the random cancel token (the raw token
    only lives in the guest's own session). Rows are deleted as soon as the email is queued or cancelled."""
    db.execute("""
    CREATE TABLE IF NOT EXISTS guest_reminders (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
      email TEXT NOT NULL,
      lang TEXT NOT NULL DEFAULT 'en',
      send_on TEXT NOT NULL,
      token_hash TEXT NOT NULL,
      created_at TEXT NOT NULL DEFAULT (datetime('now')),
      UNIQUE (registry_id, email)
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS ix_guest_reminders_send_on ON guest_reminders(send_on)")
    db.execute("CREATE INDEX IF NOT EXISTS ix_guest_reminders_token ON guest_reminders(token_hash)")


def _m047_concierge_delivery(db):
    """The store's delivery charge in a concierge quote (2026-12-13, SPEC_CONCIERGE_DELIVERY.md). `delivery_exact`
    is 0 while the amount is only an estimate (the operator corrects it on the admin page). Old rows: 0 / 1, so
    their totals stay exactly as quoted."""
    _add_column(db, "concierge_requests", "delivery_nis INTEGER NOT NULL DEFAULT 0")
    _add_column(db, "concierge_requests", "delivery_exact INTEGER NOT NULL DEFAULT 1")


def _m048_concierge_log(db):
    """History of a concierge request (2026-12-16): emails sent from the admin page and status moves, so the
    operator sees what the guest has already been told. `text` never holds the guest's address."""
    db.execute("""
    CREATE TABLE IF NOT EXISTS concierge_log (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      request_id INTEGER NOT NULL REFERENCES concierge_requests(id) ON DELETE CASCADE,
      created_at TEXT NOT NULL DEFAULT (datetime('now')),
      kind TEXT NOT NULL DEFAULT '',
      text TEXT NOT NULL DEFAULT ''
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS ix_concierge_log_req ON concierge_log(request_id, id)")


def _m049_concierge_money(db):
    """What actually changed hands on a concierge order (2026-12-16), typed by the operator: what the guest paid
    (amount in minor units + currency, through the operator's own payment account) and what the store charged.
    The site still takes no payment; these are bookkeeping figures for the earnings summary."""
    _add_column(db, "concierge_requests", "paid_minor INTEGER NOT NULL DEFAULT 0")
    _add_column(db, "concierge_requests", "paid_currency TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "store_paid_nis INTEGER NOT NULL DEFAULT 0")


def _m050_concierge_owed(db):
    """A guest who had already paid agreed to a higher store price on their tracking page (2026-12-16): the
    difference still to collect, in shekels. Ordering waits until the operator marks it received."""
    _add_column(db, "concierge_requests", "owed_nis INTEGER NOT NULL DEFAULT 0")


def _m051_concierge_pay_link(db):
    """The payment link last sent with a quote (2026-12-17): the guest's tracking page shows it as a button while
    the request waits for payment, and the reminder email repeats it. It is the operator's own link (PayPal.me or
    similar); the site never handles the payment."""
    _add_column(db, "concierge_requests", "pay_link TEXT NOT NULL DEFAULT ''")


def _m052_concierge_feedback(db):
    """The guest's word on the service once the gift has arrived (2026-12-17): `rating` 1-5 (0 = none yet), an
    optional comment, and `feedback_public` = 1 only when they agreed it may be quoted on the site."""
    _add_column(db, "concierge_requests", "rating INTEGER NOT NULL DEFAULT 0")
    _add_column(db, "concierge_requests", "feedback TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "feedback_public INTEGER NOT NULL DEFAULT 0")
    _add_column(db, "concierge_requests", "feedback_at TEXT NOT NULL DEFAULT ''")


def _m053_concierge_eta_messages(db):
    """Round 9 (2026-12-18): `eta_date` = the delivery date the store gave when the operator ordered (YYYY-MM-DD,
    '' = none), shown on the guest's tracking page and flagged once it passes; `guest_msg_unread` = 1 while a
    message the guest sent from their tracking page waits for an answer (cleared by any email or WhatsApp to them,
    or by "mark as answered")."""
    _add_column(db, "concierge_requests", "eta_date TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "guest_msg_unread INTEGER NOT NULL DEFAULT 0")


def _m054_concierge_links(db):
    """Round 11 (2026-12-19): a concierge request can be for any Israeli store's product, not only a catalog item:
    a link the guest pasted, or a couple's own registry item. `catalog_id` is then NULL and the product is described
    by `link_url` (the store's page), `link_name`/`link_name_he`, `link_store` (catalog store name for a known host,
    else the domain) and `link_image` (only from a registry item). `item_price_nis` starts as the price the guest
    or couple typed; the operator confirms it at the store before quoting."""
    _add_column(db, "concierge_requests", "link_url TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "link_name TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "link_name_he TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "link_store TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "link_image TEXT NOT NULL DEFAULT ''")


def _m055_claim_groups(db):
    """Registry v6 (2026-12-21): a guest who gives several gifts at once has one private page, /b/<token>. Each gift
    stays its own `claims` row (every count, export and reminder keeps working); `claims.group_id` ties them.
    `token_hash` is the sha256 of the raw token; `form_key` makes a repeated submit land on the same page."""
    db.execute("""
    CREATE TABLE IF NOT EXISTS claim_groups (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
      token_hash TEXT NOT NULL UNIQUE,
      form_key TEXT UNIQUE,
      lang TEXT NOT NULL DEFAULT 'en',
      created_at TEXT DEFAULT (datetime('now'))
    )""")
    _add_column(db, "claims", "group_id INTEGER REFERENCES claim_groups(id) ON DELETE SET NULL")
    db.execute("CREATE INDEX IF NOT EXISTS ix_claims_group ON claims(group_id)")
    db.execute("CREATE INDEX IF NOT EXISTS ix_claim_groups_registry ON claim_groups(registry_id)")


def _m056_registry_look_and_order(db):
    """Registry v6: `registries.cover` = key of a drawn cover (ob_covers.COVERS, '' = the plain one);
    `own_order` = 1 once the couple dragged their gifts, which then show by `registry_items.position` (NULL = added
    since, shown last). `removed_at` is set when a couple removes a gift: `archived` = 2 (nobody had reserved it,
    purged after an hour) or 1 (kept for its guests), and "Undo" clears both."""
    _add_column(db, "registries", "cover TEXT NOT NULL DEFAULT ''")
    _add_column(db, "registries", "own_order INTEGER NOT NULL DEFAULT 0")
    _add_column(db, "registry_items", "position INTEGER")
    _add_column(db, "registry_items", "removed_at TEXT")


def _m057_us_details(db):
    """Guests in the US (2026-12-21): the couple's own Zelle and/or US bank account. Shown on request only; the site
    never touches the money."""
    for col in ("us_holder", "us_zelle", "us_routing", "us_account", "us_kind"):
        _add_column(db, "registries", col + " TEXT DEFAULT ''")


def _m058_cash_without_a_price(db):
    """Money offered for a gift with no price was saved as 0 shekels, so the guest was asked to send "₪0" and the
    couple saw "₪0" (2026-12-22). No amount is NULL, as for a general cash gift."""
    db.execute("UPDATE claims SET amount_minor=NULL WHERE kind='cash' AND amount_minor=0")


def _m059_hold_ending_mail(db):
    """The email shortly before a reservation runs out (`manage.py remind-ending`): the `expires_at` it was sent for,
    so a hold the guest extends gets its own one."""
    _add_column(db, "claims", "ending_mailed TEXT DEFAULT ''")


def _m060_own_link_and_home_records(db):
    """2026-12-24 (v12). registry_links: addresses a registry had before the couple chose another; they keep opening it.
    retired_links: SHA-256 of the addresses of deleted registries, so nobody can take an address that old invitations
    still carry (guests send money there). home_records: what arrived, its receipt and the end of its warranty."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS registry_links (
          slug TEXT PRIMARY KEY,
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS ix_registry_links_reg ON registry_links(registry_id)")
    db.execute("CREATE TABLE IF NOT EXISTS retired_links (slug_hash TEXT PRIMARY KEY)")
    db.execute("""
        CREATE TABLE IF NOT EXISTS home_records (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          claim_id INTEGER UNIQUE REFERENCES claims(id) ON DELETE SET NULL,
          item_id INTEGER REFERENCES registry_items(id) ON DELETE SET NULL,
          name TEXT NOT NULL DEFAULT '',
          giver TEXT NOT NULL DEFAULT '',
          store TEXT NOT NULL DEFAULT '',
          got_on TEXT NOT NULL DEFAULT '',
          warranty_until TEXT NOT NULL DEFAULT '',
          note TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS ix_home_records_reg ON home_records(registry_id)")


def _m061_questions_and_thanks_notes(db):
    """2026-12-24 (v13). questions: what a guest asks the couple, about one gift or in general; `token_hash` is the
    guest's private page, `shown`=1 lets everyone read the question and answer (never the name). claims.thanks_note: the
    couple's thank-you, read on the guest's own gift page."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS questions (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          item_id INTEGER REFERENCES registry_items(id) ON DELETE SET NULL,
          guest_name TEXT NOT NULL,
          guest_email TEXT NOT NULL DEFAULT '',
          body TEXT NOT NULL,
          lang TEXT NOT NULL DEFAULT 'en',
          token_hash TEXT NOT NULL UNIQUE,
          form_key TEXT UNIQUE,
          answer TEXT NOT NULL DEFAULT '',
          answered_at TEXT,
          shown INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    db.execute("CREATE INDEX IF NOT EXISTS ix_questions_reg ON questions(registry_id)")
    have = {r[1] for r in db.execute("PRAGMA table_info(claims)")}
    if "thanks_note" not in have:
        db.execute("ALTER TABLE claims ADD COLUMN thanks_note TEXT NOT NULL DEFAULT ''")


def _m062_how_many_they_bought(db):
    """2026-12-24: how many of a gift the couple bought themselves, so "We bought it" can be taken back in full and the
    receipts page says it."""
    _add_column(db, "home_records", "qty INTEGER NOT NULL DEFAULT 1")


def _m063_ordered_together(db):
    """2026-12-24: several gifts a guest asks us to order from one basket stay one `concierge_requests` row each (own
    store, order number and tracking), tied by `together` = the id of the first; 0 = asked for alone. One quote, one
    payment link and one payment cover them."""
    _add_column(db, "concierge_requests", "together INTEGER NOT NULL DEFAULT 0")
    db.execute("CREATE INDEX IF NOT EXISTS ix_concierge_together ON concierge_requests(together) WHERE together > 0")


def _m064_order_quantity(db):
    """2026-12-24: concierge_requests.qty = how many of the gift we order; item_price_nis is the price of them all.
    record_id = the home_records line of a gift the couple had us order for themselves (0 = a guest's order)."""
    _add_column(db, "concierge_requests", "qty INTEGER NOT NULL DEFAULT 1")
    _add_column(db, "concierge_requests", "record_id INTEGER NOT NULL DEFAULT 0")
    db.execute("CREATE INDEX IF NOT EXISTS ix_concierge_record ON concierge_requests(record_id) WHERE record_id > 0")


def _m065_cutting_board_picture(db):
    """2026-12-24: the IKEA NORRSJÖN board showed the designer's portrait from IKEA's page instead of the board."""
    base = "https://www.ikea.com/il/he/images/products/norrsjoen-chopping-board-oak__"
    for table in ("catalog_items", "registry_items"):
        db.execute(f"UPDATE {table} SET image=? WHERE image=?", (base + "0754774_pe748087_s5.jpg", base + "1442093_pe986660_s.jpg"))


def _m066_new_email(db):
    """2026-12-24: a new sign-in email waits here until the link sent to it is opened by the account's own owner."""
    _add_column(db, "users", "new_email TEXT NOT NULL DEFAULT ''")
    _add_column(db, "users", "new_email_hash TEXT NOT NULL DEFAULT ''")
    _add_column(db, "users", "new_email_until TEXT NOT NULL DEFAULT ''")


def _m068_keilim_and_sets(db):
    """2026-12-25: home_records.side ('milchig', 'fleishig', 'pareve' or '') and .tevila ('' still to do, 'done', 'no' = the
    couple said it isn't needed) for the couple's keilim page. concierge_requests.one_fee = 1: the row is part of a gift set,
    whose one service fee is shared out over its gifts."""
    _add_column(db, "home_records", "side TEXT NOT NULL DEFAULT ''")
    _add_column(db, "home_records", "tevila TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "one_fee INTEGER NOT NULL DEFAULT 0")


def _m069_pay_by(db):
    """2026-12-25: concierge_requests.pay_by = the last day to pay (ISO date) that the guest's quote named; after it the
    daily job cancels the request. '' = no quote yet, or one from before this."""
    _add_column(db, "concierge_requests", "pay_by TEXT NOT NULL DEFAULT ''")


def _m070_team_and_together(db):
    """2026-12-26: people who help run the site (admins.role 'helper'; one-time links in admin_invites), who has an order
    (concierge_requests.taken_by) and who did what (concierge_log.who, messages.done_by). And friends giving one gift
    together: `pools` = what (`goods` = catalog ids, by comma), and who collects; `pool_people` = who is in and for how much. No money passes through us."""
    _add_column(db, "admins", "role TEXT NOT NULL DEFAULT 'owner'")
    _add_column(db, "concierge_requests", "taken_by TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_log", "who TEXT NOT NULL DEFAULT ''")
    _add_column(db, "messages", "done_by TEXT NOT NULL DEFAULT ''")
    for sql in """
    CREATE TABLE IF NOT EXISTS admin_invites (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      token_hash TEXT UNIQUE NOT NULL,
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS pools (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      name TEXT NOT NULL,
      email TEXT NOT NULL,
      pay TEXT NOT NULL DEFAULT '',
      currency TEXT NOT NULL DEFAULT 'ILS',
      goods TEXT NOT NULL,
      set_slug TEXT NOT NULL DEFAULT '',
      registry_id INTEGER REFERENCES registries(id) ON DELETE CASCADE,
      ritem_id INTEGER REFERENCES registry_items(id) ON DELETE SET NULL,
      req_id INTEGER NOT NULL DEFAULT 0,
      told INTEGER NOT NULL DEFAULT 0,
      lang TEXT NOT NULL DEFAULT 'en',
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE TABLE IF NOT EXISTS pool_people (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      pool_id INTEGER NOT NULL REFERENCES pools(id) ON DELETE CASCADE,
      name TEXT NOT NULL,
      amount_minor INTEGER NOT NULL,
      paid INTEGER NOT NULL DEFAULT 0,
      created_at TEXT DEFAULT (datetime('now'))
    );
    CREATE INDEX IF NOT EXISTS ix_pool_people ON pool_people(pool_id, id);
    """.split(";"):   # (executescript would end the migration's transaction)
        if sql.strip():
            db.execute(sql)


def _m067_looking_for_a_couple(db):
    """2026-12-25: a guest who can't find a registry asks for its link. One row per couple it may be; it goes when they
    answer, or after LOOKING_DAYS. `registry_items.archived` = 3 from now on means a gift that was never on the registry:
    a guest picked it from the catalog and we order it."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS link_asks (
          id INTEGER PRIMARY KEY,
          registry_id INTEGER NOT NULL REFERENCES registries(id) ON DELETE CASCADE,
          guest_name TEXT NOT NULL,
          guest_email TEXT NOT NULL,
          lang TEXT NOT NULL DEFAULT 'en',
          created_at TEXT DEFAULT (datetime('now')),
          UNIQUE (registry_id, guest_email)
        )""")


def _m071_homes_dates_jobs(db):
    """2026-12-26: one gift to several homes (`homes`: a row per home, a delivery each), dates someone asked us to remind them of,
    and when each daily job last ran."""
    if "homes" not in {r[1] for r in db.execute("PRAGMA table_info(concierge_requests)")}:
        db.execute("ALTER TABLE concierge_requests ADD COLUMN homes INTEGER NOT NULL DEFAULT 0")
    for sql in """CREATE TABLE IF NOT EXISTS simcha_dates (
          id INTEGER PRIMARY KEY, email TEXT NOT NULL, lang TEXT NOT NULL DEFAULT 'en', who TEXT NOT NULL, kind TEXT NOT NULL,
          on_date TEXT NOT NULL, yearly INTEGER NOT NULL DEFAULT 0, next_on TEXT NOT NULL, send_on TEXT NOT NULL,
          confirmed INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT (datetime('now')));
        CREATE INDEX IF NOT EXISTS ix_simcha_dates_send ON simcha_dates(confirmed, send_on);
        CREATE INDEX IF NOT EXISTS ix_simcha_dates_email ON simcha_dates(email);
        CREATE TABLE IF NOT EXISTS job_runs (name TEXT PRIMARY KEY, at TEXT NOT NULL, ok INTEGER NOT NULL)""".split(";"):
        db.execute(sql)


def _m072_order_dates(db):
    """2026-12-27: by when a gift we order has to be there, and when the guest told us they paid."""
    for col in ("need_by", "paid_said"):
        _add_column(db, "concierge_requests", col + " TEXT NOT NULL DEFAULT ''")


def _m073_sources_income_nudges(db):
    """2026-12-27: links the owner gives to people who send couples (`sources`), money that came in from elsewhere than our
    orders, and which short emails a couple that stopped halfway already had."""
    for sql in """CREATE TABLE IF NOT EXISTS sources (id INTEGER PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
          visits INTEGER NOT NULL DEFAULT 0, closed INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL DEFAULT (datetime('now')));
        CREATE TABLE IF NOT EXISTS income (id INTEGER PRIMARY KEY, on_date TEXT NOT NULL, source TEXT NOT NULL,
          amount_nis INTEGER NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now')))""".split(";"):
        db.execute(sql)
    _add_column(db, "users", "src INTEGER NOT NULL DEFAULT 0")
    _add_column(db, "users", "nudged TEXT NOT NULL DEFAULT ''")
    _add_column(db, "users", "nudged_at TEXT NOT NULL DEFAULT ''")
    _add_column(db, "concierge_requests", "src INTEGER NOT NULL DEFAULT 0")


def _m074_pool_dates(db):
    """2026-12-28: friends giving together: by when they'd like to order, what the organizer was already emailed about (`mailed`:
    "by", "over") and whether something happened since the last email (`news`); and when a friend said they sent their part."""
    _add_column(db, "pools", "how TEXT NOT NULL DEFAULT ''")   # another way to pay them: Zelle, Venmo, Bit
    _add_column(db, "pools", "by_date TEXT NOT NULL DEFAULT ''")
    _add_column(db, "pools", "mailed TEXT NOT NULL DEFAULT ''")
    _add_column(db, "pools", "news INTEGER NOT NULL DEFAULT 0")
    _add_column(db, "pool_people", "said TEXT NOT NULL DEFAULT ''")


def _m075_pool_words(db):
    """2026-12-28: a few words from each friend, for the card that goes with a gift given together."""
    _add_column(db, "pool_people", "words TEXT NOT NULL DEFAULT ''")


def _m076_card_words(db):
    """2026-12-28: the words for the card of a gift we order are kept with the gift (claims.message) once it's ordered. The ones
    ordered before today get theirs, unless the same guest's words already came with another gift."""
    db.execute("""
        UPDATE claims SET message=(SELECT TRIM(q.note) FROM concierge_requests q WHERE q.claim_id=claims.id AND TRIM(q.note) != ''
                                   ORDER BY q.id DESC LIMIT 1)
        WHERE COALESCE(message, '')='' AND status IN ('reported', 'received')
          AND id IN (SELECT claim_id FROM concierge_requests q WHERE TRIM(q.note) != '' AND q.status IN ('ordered', 'delivered')
                     AND NOT EXISTS (SELECT 1 FROM claims o WHERE o.registry_id=claims.registry_id
                                     AND o.guest_name=claims.guest_name AND o.message=TRIM(q.note)
                                     AND o.status IN ('reserved', 'reported', 'received')))""")


def _m077_given_with(db):
    """2026-12-28: of one basket, the gifts the guest buys and the ones we order (claims.given_with: the first gift's id on all of
    them), so the couple writes one thank-you note."""
    _add_column(db, "claims", "given_with INTEGER")


def _m078_unsubscribe(db):
    """2026-12-29: where one press stops emails like this one, for the mail program's own "Unsubscribe" (weekly summary, nudges)."""
    _add_column(db, "mail_outbox", "unsub TEXT NOT NULL DEFAULT ''")


def _m079_form_keys(db):
    """2026-12-29: the form an order, or a page of friends giving together, came from (app.sent_key). Gifts had it already."""
    _add_column(db, "concierge_requests", "form_key TEXT NOT NULL DEFAULT ''")
    _add_column(db, "pools", "form_key TEXT NOT NULL DEFAULT ''")
    db.execute("CREATE INDEX IF NOT EXISTS ix_concierge_form ON concierge_requests(form_key) WHERE form_key != ''")


def _m080_last_registry(db):
    """2026-12-29: of an account with several registries, the one they used last. It's the one that opens after logging in."""
    _add_column(db, "users", "last_reg INTEGER NOT NULL DEFAULT 0")


def _m081_reserved_and_changed(db):
    """2026-12-29: a gift came off the registry while a guest had it reserved, and the couple said they still want it
    (app.holds_in_doubt); or they changed what to buy, and whether the guest was told is settled (app.changed_gifts)."""
    _add_column(db, "claims", "still_wanted INTEGER NOT NULL DEFAULT 0")
    _add_column(db, "claims", "changed_at TEXT NOT NULL DEFAULT ''")
    _add_column(db, "claims", "change_told INTEGER NOT NULL DEFAULT 0")


def _m082_mail_about(db):
    """2026-12-31: what a waiting email is about ("remind:<claim ids>"), so a reminder that failed and is tried again, or is retried from
    the outbox, isn't sent once the gift is no longer reserved (ob_mail.still_due)."""
    _add_column(db, "mail_outbox", "about TEXT NOT NULL DEFAULT ''")


def _m083_addresses_as_they_look(db):
    """2026-12-31: email addresses saved with marks nobody sees, pasted from WhatsApp (ob_security.plain). The forms take them off now, so an account
    that has them couldn't log in at all. One whose address another account has already stays as it is."""
    for table, col in (("users", "email"), ("claims", "guest_email"), ("concierge_requests", "guest_email")):
        for r in db.execute(f"SELECT id, {col} FROM {table} WHERE {col} != ''").fetchall():
            if ob_security.plain(r[1]).strip() != r[1]:
                db.execute(f"UPDATE OR IGNORE {table} SET {col}=? WHERE id=?", (ob_security.plain(r[1]).strip(), r[0]))


def _m084_mail_by_itself(db):
    """2026-12-31: `mail_outbox.by_itself` = 1: written by one of the daily jobs, so it isn't sent on Shabbos or Yom Tov, not even when it's
    tried again."""
    _add_column(db, "mail_outbox", "by_itself INTEGER NOT NULL DEFAULT 0")


def _m085_what_the_summary_said(db):
    """2026-12-31: a short mark of what the last weekly summary said, so the same one doesn't come every week."""
    _add_column(db, "users", "digest_said TEXT NOT NULL DEFAULT ''")


MIGRATIONS = [
    _m001_initial_schema,
    _m002_brand_backfill,
    _m003_session_versioning,
    _m004_registry_visibility,
    _m005_registry_items_extra,
    _m006_claims_lifecycle,
    _m007_claim_events,
    _m008_password_resets,
    _m009_rate_events,
    _m010_mail_outbox,
    _m011_funnel_events,
    _m012_catalog_extra,
    _m013_shana_extra,
    _m014_indexes,
    _m015_registry_items_price_status,
    _m016_registry_preview_flag,
    _m017_account_deletion_index,
    _m018_registry_items_catalog_snapshot,
    _m019_claim_reminders,
    _m020_model_he,
    _m021_mail_reply_to,
    _m022_user_lang,
    _m023_claim_lang,
    _m024_lead_lang,
    _m025_claim_report_note,
    _m026_registry_members,
    _m027_member_notify,
    _m028_outside_gifts,
    _m029_brachos,
    _m030_weekly_summary,
    _m031_registry_closed,
    _m032_affiliate_rules,
    _m033_chip_in,
    _m034_affiliate_direct,
    _m035_shana_wanted_list,
    _m036_catalog_options,
    _m037_mail_body_html,
    _m038_price_checks,
    _m039_product_requests,
    _m040_price_checks_stock,
    _m041_concierge_requests,
    _m042_bank_details,
    _m043_members_many_registries,
    _m044_registry_indexes,
    _m045_link_checks,
    _m046_guest_reminders,
    _m047_concierge_delivery,
    _m048_concierge_log,
    _m049_concierge_money,
    _m050_concierge_owed,
    _m051_concierge_pay_link,
    _m052_concierge_feedback,
    _m053_concierge_eta_messages,
    _m054_concierge_links,
    _m055_claim_groups,
    _m056_registry_look_and_order,
    _m057_us_details,
    _m058_cash_without_a_price,
    _m059_hold_ending_mail,
    _m060_own_link_and_home_records,
    _m061_questions_and_thanks_notes,
    _m062_how_many_they_bought,
    _m063_ordered_together,
    _m064_order_quantity,
    _m065_cutting_board_picture,
    _m066_new_email,
    _m067_looking_for_a_couple,
    _m068_keilim_and_sets,
    _m069_pay_by,
    _m070_team_and_together,
    _m071_homes_dates_jobs,
    _m072_order_dates,
    _m073_sources_income_nudges,
    _m074_pool_dates,
    _m075_pool_words,
    _m076_card_words,
    _m077_given_with,
    _m078_unsubscribe,
    _m079_form_keys,
    _m080_last_registry,
    _m081_reserved_and_changed,
    _m082_mail_about,
    _m083_addresses_as_they_look,
    _m084_mail_by_itself,
    _m085_what_the_summary_said,
]


def pending_migrations(db):
    """Versions not yet applied — read-only (no table creation), for `manage.py check`."""
    have = db.execute("SELECT 1 FROM sqlite_master WHERE name='schema_migrations'").fetchone()
    applied = {r[0] for r in db.execute("SELECT version FROM schema_migrations")} if have else set()
    return [i for i in range(1, len(MIGRATIONS) + 1) if i not in applied]


def migrate(db):
    """Apply every migration not yet recorded in schema_migrations, in order,
    each in its own transaction so a failure part-way doesn't mark it applied."""
    db.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
          version INTEGER PRIMARY KEY,
          applied_at TEXT DEFAULT (datetime('now'))
        )
    """)
    applied = {r[0] for r in db.execute("SELECT version FROM schema_migrations")}
    for i, fn in enumerate(MIGRATIONS, start=1):
        if i in applied:
            continue
        with write_txn(db):
            # read again with the lock held: after a Reload every web worker starts at once, and another may have just done it
            if db.execute("SELECT 1 FROM schema_migrations WHERE version=?", (i,)).fetchone():
                continue
            fn(db)
            db.execute("INSERT INTO schema_migrations (version) VALUES (?)", (i,))


# ------------------------------------------------------------------ write_txn
@contextlib.contextmanager
def write_txn(db, retries=5, delay=0.2):
    """BEGIN IMMEDIATE ... COMMIT, retrying on SQLITE_BUSY/locked a few times
    with a short sleep. Rolls back on any exception. Connections opened via
    connect() use isolation_level=None (autocommit) so this is the only place
    multi-statement writes should happen.

    Reentrant: if a write_txn is already open on this connection (e.g. a route
    calls track() while inside its own write_txn), this becomes a no-op that
    just yields — only the outermost call manages BEGIN/COMMIT/ROLLBACK."""
    if db.in_transaction:
        yield db
        return
    attempt = 0
    while True:
        try:
            db.execute("BEGIN IMMEDIATE")
            break
        except sqlite3.OperationalError as e:
            msg = str(e).lower()
            if ("locked" in msg or "busy" in msg) and attempt < retries:
                attempt += 1
                time.sleep(delay * attempt)
                continue
            raise
    try:
        yield db
    except Exception:
        db.execute("ROLLBACK")
        raise
    else:
        db.execute("COMMIT")


# ------------------------------------------------------------------ backup
def backup(src_path, dst_path):
    """Online backup via sqlite3's Connection.backup(), then verify the copy
    with PRAGMA integrity_check. Raises RuntimeError if the copy isn't clean."""
    src = sqlite3.connect(str(src_path))
    try:
        Path(dst_path).parent.mkdir(parents=True, exist_ok=True)
        dst = sqlite3.connect(str(dst_path))
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    check = sqlite3.connect(str(dst_path))
    try:
        result = check.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        check.close()
    if result != "ok":
        raise RuntimeError(f"backup integrity check failed: {result}")
    return dst_path
