# Deploying OurBayis to PythonAnywhere

> **This account also hosts BashertBench (live).** The PythonAnywhere username is `bashertbench`, so
> `/home/bashertbench` is the home folder *and* BashertBench's site — its `app.py`, `static/` and
> `templates/` sit loose there. OurBayis must live only in its own subfolder, **`/home/bashertbench/ourbayis`**. Every path
> below is written out in full; don't shorten to `~/`, and never unzip or clone OurBayis into the home
> folder itself. A second web app needs a plan with room for it — check the Web tab shows
> "Add a new web app" before starting.

## Go live in one evening (the short path)
Everything below is the long explanation; this is the order to do it in.

1. **Domain.** Buy one (e.g. `ourbayis.com` or `ourbayis.co.il`) at any registrar. Check the PythonAnywhere
   **Web** tab shows "Add a new web app": if not, the plan needs one more web app first (Account page).
2. **Gmail for the site.** On the Google account that will send the mail: turn on 2-Step Verification, then make an
   app password at https://myaccount.google.com/apppasswords (name it OurBayis). Keep the 16 letters handy.
3. **Code + settings, one script.** PythonAnywhere **Bash console**:
   ```bash
   cd /home/bashertbench && git clone https://github.com/amrabson/ourbayis.git ourbayis
   bash /home/bashertbench/ourbayis/deploy/pa_first_run.sh
   ```
   It makes the virtualenv, asks for the domain, the Gmail address + app password, your email for messages, and
   whether to show "We'll order it for you" (answer **n** until someone with a registered business sends the payment
   links), writes `instance/ob.env` with a random secret key, creates the database, the first admin and a test email,
   runs `manage.py check`, and prints what to paste next. Safe to run again.
4. **Web tab.** Add a new web app -> your domain -> Manual configuration -> the same Python. Paste the three things the
   script printed (virtualenv, `/static/` mapping, WSGI file contents). Reload.
5. **Domain records.** The Web tab shows a CNAME (e.g. `webapp-XXXX.pythonanywhere.com`): add it at the registrar for
   `www`, and forward the bare domain to `www`. When the certificate is issued, turn on **Force HTTPS**.
6. **Tasks tab.** One daily task: `/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py daily`
   (expires old reservations, sends reminders - including the guests' "remind me before the simcha" emails - weekly
   summaries and the mail queue, refreshes exchange rates, backs up).
   A second, weekly if the plan allows: `... manage.py check-prices --apply`.
7. **Before telling anyone:** read `/terms` and `/privacy` (then set `TERMS_REVIEWED = True` in i18n.py and redeploy),
   log in at `/admin/login`, make a test registry, reserve a gift from another browser, and check the emails arrive.

8. **Search engines (the day it is live).** Google Search Console -> Add property -> **Domain** -> add the TXT
   record it shows at the registrar (covers http/https/www). Then Sitemaps -> submit `sitemap.xml`. Bing Webmaster
   Tools can import the site from Search Console. If you prefer a "URL prefix" property, put the token from its
   HTML tag in `instance/ob.env` as `OB_GOOGLE_SITE_VERIFICATION=` (Bing: `OB_BING_SITE_VERIFICATION=`) and Reload.

Changing a setting later: `cd /home/bashertbench/ourbayis && venv/bin/python manage.py setup-server` (keeps what you
don't change), then Reload. Updating the code: `git pull`, then Reload.

Mirrors the BashertBench setup (same host, same pattern). Free tier works to start; upgrade to a paid plan when you're ready for a custom domain (needed for Amazon Associates approval and to look credible to couples).

## 1. Get the code onto PythonAnywhere
In a PythonAnywhere **Bash console**:
```bash
cd /home/bashertbench
git clone <your-repo-url> ourbayis      # if the code is in git -> creates /home/bashertbench/ourbayis
# — or —
# upload the OurBayis folder via the Files tab into /home/bashertbench/ourbayis (create that folder first)
```
If it's not in git yet, that's worth doing first (even just `git init` + a private GitHub repo) — makes future updates a `git pull` instead of re-uploading files.

## 2. Create a virtualenv and install dependencies
```bash
cd /home/bashertbench/ourbayis
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 3. Create the web app
PythonAnywhere dashboard → **Web** tab → **Add a new web app** → choose **Manual configuration** (not the Flask template — we already have our own WSGI setup) → pick the same Python version as your venv.

## 4. Point it at the code
- **Virtualenv** field: `/home/bashertbench/ourbayis/venv`
- **WSGI configuration file**: click it, delete everything, paste in the contents of [`passenger_wsgi.py`](passenger_wsgi.py) from this repo. Nothing in it needs editing (`project_home` is already `/home/bashertbench/ourbayis`).
  - the secret key, site address and email settings live in `instance/ob.env`, written by `python manage.py setup-server` (see **4b**); don't add secrets to the WSGI file, since a value set there wins over the file
  - the app refuses to start with a missing, placeholder or short (<32 characters) `OB_SECRET_KEY`, and `manage.py check` reports a placeholder `OB_BASE_URL`
- **Static files** section: add a mapping
  - URL: `/static/`
  - Directory: `/home/bashertbench/ourbayis/static/`
  - **Then check the stylesheet is compressed** (it is 150 KB raw, about 25 KB gzipped):
    `curl -sI -H "Accept-Encoding: gzip" https://YOUR-DOMAIN/static/style.css | grep -i content-encoding`
    If that prints `content-encoding: gzip`, keep the mapping. If it prints nothing, delete the `/static/`
    mapping: Flask then serves CSS/JS gzipped itself (since 2026-11-08), with year-long caching, so each visitor
    downloads them once.

## 4b. Email (SMTP) — `instance/ob.env`
Without this, password-reset links, guest "save this link" emails, reminders and contact-message
notifications are queued in `mail_outbox` but never sent. Settings go in one private file that
the web app **and** `manage.py` (scheduled tasks) both read:

Quickest: `python manage.py setup-server` asks for everything below and writes the file (it keeps saved values you
don't change, and never prints the password). By hand:

1. **Gmail app password** — on the Google account that will send the mail: turn on
   2-Step Verification, then open https://myaccount.google.com/apppasswords, create one
   named "OurBayis", and copy the 16-letter code (your normal Gmail password will not work).
2. **Create the file** — in the PythonAnywhere Files tab, open the project folder, then the
   `instance` folder (create it if missing), and add a new file `ob.env`. Paste the contents of
   [`ob.env.example`](ob.env.example) and fill in your address, the app password, your domain
   (`OB_BASE_URL`) and where contact messages should go (`OB_NOTIFY_EMAIL`). `instance/` is gitignored, so
   the password never goes into git.
3. **Test it** — Bash console in the project folder, venv active:
   `python manage.py test-mail you@gmail.com` → prints `Sent to …`, or the exact SMTP error
   (`SMTPAuthenticationError` = wrong app password / 2-Step not on).
4. **Reload** the web app (Web tab) so the site picks up the file. The site sends each email itself, right after the
   page that caused it; one that couldn't be sent is tried again as people open pages, and by the `daily` task.

Gmail allows roughly 500 messages a day, plenty for launch. For mail from your own domain
later (e.g. hello@ourbayis.com), a provider like Zoho Mail works the same way (host
`smtp.zoho.com`, port 465) — check that your plan includes SMTP access; free tiers often do not.

After setting up, `/admin/setup` shows what's still missing, whether the daily task runs, and sends a test email.

## 4c. "We'll order it for you" (concierge requests)
Three optional settings in `instance/ob.env` (all have defaults): `OB_CONCIERGE=1` (set `0` to hide the buttons and switch the
routes off), `OB_CONCIERGE_FEE_PCT=8`, `OB_CONCIERGE_FEE_MIN=35` (shekels), `OB_CONCIERGE_FEE_HOME=20` (each further home when one gift goes to several), `OB_CONCIERGE_PAY_NOW=1500` (orders up to that many shekels get the PayPal.me link at once; off when missing, and it needs `OB_CONCIERGE_PAYPALME`), and optionally `OB_CONCIERGE_TO` (where new requests
are mailed; defaults to `OB_NOTIFY_EMAIL`). Two more optional settings set the delivery estimate used when a store's charge
isn't known: `OB_DELIVERY_ESTIMATE_SMALL=40` and `OB_DELIVERY_ESTIMATE_LARGE=250` (shekels; furniture and big appliances). The site only takes the request; the owner does the rest by hand:
1. A request arrives by email and at `/admin/concierge` (status `new`).
2. Open it, copy the quote email, paste it into your own mail, add the payment link from a registered business, send (status `quoted`).
3. When the guest has paid, mark `paid`; then place the order at the store (put the order number in the reference box), mark `ordered`.
4. When it arrives, mark `delivered` (this deletes the recipient's address). `cancelled` also frees a registry reservation.

## 5. Reload and check
Click the big green **Reload** button, then open the app's `*.pythonanywhere.com` URL. Check the **Error log** and **Server log** links on the Web tab if anything 500s — importing `app.py` also runs migrations + catalog seed-sync, so the SQLite file, its schema, and its 117 catalog items get created automatically on first load; no manual DB step needed (but you do still need step 5b to create an admin).

## 5b. Create the first admin (v3+, no default admin)
There's no default `admin/changeme123` anymore. In a Bash console, from the project directory with the venv active:
```bash
python manage.py create-admin youradminname
```
It prompts for a password (12+ chars), or set `OB_ADMIN_PASSWORD` in the environment first to script it. `/admin/login` shows a reminder of this command when zero admins exist.

## 6. Before telling anyone the link
- [ ] Created an admin (see 5b) and logged into `/admin/login`.
- [ ] Go through `/admin/catalog` and paste in real affiliate URLs (see the earlier conversation on Amazon Associates + Payoneer) — items without one show no "buy" button.
- [ ] Spot-check a few more catalog prices against real stores (8 big-ticket items are verified as of 2026-07-03; see CHANGELOG_AI.md — the rest are AI estimates).
- [ ] Set `OB_BASE_URL` in `passenger_wsgi.py` to the real domain (used in every email/sitemap link).
- [ ] If the domain is fixed, set `OB_ALLOWED_HOSTS` too, so stray Host headers get a 400 instead of serving.

## Scheduled tasks (PythonAnywhere "Tasks" tab)
The one task to add is `manage.py daily` (its emails wait on Shabbos and Yom Tov; the rest runs every day): it does everything below except the two weekly
checks (`check-prices`, `check-links`), which are worth a task of their own if you have room. Paste each command into the Tasks tab exactly as written — full paths, so they
work from anywhere (manage.py finds the database and `instance/ob.env` next to itself):
```bash
# not needed on its own: the site sends its emails, and `daily` sends what is still waiting
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py send-mail

# once a day: flips reservations past their 14-day hold to 'expired'
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py expire-claims

# weekly, before any deploy that touches the schema, or just as a habit
# (keeps the newest 14 copies in backups/ and deletes older ones; --keep N to change, 0 = keep all):
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py backup

# weekly: re-reads store pages that can be read (never ksp / payngo / homecenter), writes unchanged
# and changed prices and out-of-stock / back-in-stock changes (availability) to the catalog; review the result at /admin/prices. Drop --apply for a report only.
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py check-prices --apply

# weekly (optional): checks store links and product pictures (never ksp / payngo / homecenter, which are not requested at all); --apply clears broken pictures only (the drawing shows instead); store links are never changed - read the list at /admin/links.
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py check-links --apply
```
`manage.py check` is worth running after any deploy — it checks DB integrity, foreign keys, that at least one admin exists, and secret-key/cookie config sanity; exits 1 if anything's wrong (including email half set up). It also prints WARNING lines for settings that fail quietly: email off, `OB_BASE_URL` / `OB_NOTIFY_EMAIL` missing, failed emails in the outbox, stale exchange rates. Read them before going live.

### Catalog maintenance commands (v3 phase 3, run manually — not scheduled)
```bash
# after editing seed_catalog.json: adopt/insert new items, never overwrites existing DB rows
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py seed-sync            # dry run, prints a diff table
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py seed-sync --apply    # actually writes

# explicit overwrite of specific fields from the seed by seed_key (dry run by default)
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py seed-sync --fields price_nis,url --apply

# after editing catalog items in /admin/catalog: push url/image/store/brand/model/notes and the
# stock flag (availability) out to registry_items that came from the catalog; fields the couple
# edited themselves are skipped (availability is always refreshed); claims are never touched
# daily, part of `daily` (migration 69): cancels the orders we place for guests that weren't paid for by the date in their
# quote; emails the guest and the operator. Needs OB_BASE_URL. Not on Shabbos or Yom Tov. No new task.
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py cancel-unpaid

# daily, after expire-claims: one bilingual nudge to guests who reserved 5+ days ago with an
# email and haven't reported; never sends twice (claims.reminded_at). Needs SMTP to actually go out.
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py remind-claims

# daily, part of `daily` (migration 59): emails guests whose reservation runs out within two days, once per end date
# (claims.ending_mailed), so they can extend it. Needs OB_BASE_URL and SMTP. No new task.
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py remind-ending

# daily, part of `daily` (migration 46): the one email each guest asked for on a registry page ("Remind me before
# the simcha"), sent on its day, then the row is deleted; rows for closed/draft/past registries are deleted unsent.
# Needs OB_BASE_URL (refuses without it) and SMTP. No new task: the existing `daily` task runs it after remind-claims.
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py remind-guests

# daily, part of `daily` (migration 71): the email three weeks before a simcha someone asked to be reminded of (/remember).
# Needs OB_BASE_URL and SMTP. No new task.
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py remind-dates

# daily, part of `daily`, before the backup: deletes what the privacy page gives a last day (pages of friends giving together after
# 180 days, guests who asked a couple for their link after 30, unused links to join the admin side after 7). No new task.
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py forget-old

# daily (any hour): the couples' weekly summary — each person gets at most one a week, only when
# something is new or waiting; needs OB_BASE_URL in instance/ob.env (refuses without it) and SMTP
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py weekly-summary

# daily: refresh the ≈ conversion rates (ECB reference rates via frankfurter.app, no key needed);
# writes instance/rates.json, the web app re-reads it on the next request — no Reload needed
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py fetch-rates

/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py refresh-registry-links           # dry run
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py refresh-registry-links --apply
```
### When a store sends a product feed
Stores usually already produce a Google Merchant (Google Shopping / Zap) XML or CSV feed. Download it to your PC, upload it to the server (Files tab), then:
```bash
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py import-feed ~/feed.xml --store-host www.store.co.il --candidates ~/store_candidates.csv   # dry run
/home/bashertbench/ourbayis/venv/bin/python /home/bashertbench/ourbayis/manage.py import-feed ~/feed.xml --store-host www.store.co.il --apply --write-seed
```
It updates price + stock of every catalog item from that store (regular price, not sale price; results also appear on /admin/prices) and never adds items: open the candidates CSV in Excel, pick what you want, and add those by hand. It reads the file only, no network.

The web app also runs `seed_sync()` automatically on every import (i.e. every
`Reload`), so a `seed_catalog.json` edit that only *adds new items* (new `seed_key`s) needs no
manual command at all — reload the web app and it's picked up. The `--fields`/`--apply` commands
above are only for the two cases the app never does on its own: overwriting an existing row's
value from the seed, and pushing catalog edits out to registries.

## Backup / restore
- **Backup**: `python manage.py backup` writes a verified online copy (via SQLite's own backup API + `PRAGMA integrity_check`) to `backups/ourbayis-<timestamp>.db`. `backups/` is gitignored — download copies off the server periodically. An admin can also download one on demand from `/admin/backup.db` (streamed, deleted from the server immediately after).
- **Restore**: stop the web app (or at least don't rely on it not writing), copy the backup file over `ourbayis.db` (or point `OB_DB_PATH` at it), then `python manage.py check` before reloading.
- **2026-09-17 deploy note**: migration 18 (`registry_items.model/availability/notes/notes_he`) applies
  itself on the first import after deploy and backfills from the catalog. Run
  `manage.py refresh-registry-links` (dry run, then `--apply`) afterwards so existing registries pick up
  the stock flags. New public route: `/sample` (in the sitemap).
- **Rollback after a bad migration/deploy**: restore the most recent `backups/ourbayis-*.db` copy from *before* the deploy (see above), `git checkout` (or re-upload) the previous commit's code, `python manage.py check`, then Reload. Migrations in `ob_db.py` are additive and idempotent (`ALTER TABLE ... ADD COLUMN`, `CREATE TABLE IF NOT EXISTS`) — there is no automatic down-migration, so a schema rollback always means restoring a pre-deploy DB backup, never rolling the schema back in place.

## 7. Custom domain (when ready)
PythonAnywhere requires a **paid plan** for custom domains (same tier BashertBench is on). Once upgraded: Web tab → add the domain → PythonAnywhere gives you a CNAME/A record to set at your domain registrar → **Force HTTPS** once the cert issues.

## Updating the live site later
```bash
cd /home/bashertbench/ourbayis
git pull            # or re-upload changed files
source venv/bin/activate
pip install -r requirements.txt   # only if requirements.txt changed
```
Then **Reload** the web app from the Web tab — that's it, no restart command needed.

## A note on the SQLite file
`ourbayis.db` lives next to `app.py` and is created automatically. **Back it up before any deploy that touches the schema** — PythonAnywhere's Files tab lets you download it directly, or `cp ourbayis.db ourbayis.db.bak` in a console. It holds every couple's registry and every guest claim, so treat it like the real data it is.
