# SPEC: scheduled check of store links and product pictures (2026-12-11)

## Why
The catalog has ~620 products hot-linking store pages and store pictures. Stores move pages and delete pictures; a dead
"Buy" link loses the commission and a broken picture looks careless. Today this is checked by hand now and then.

## Command
`python manage.py check-links [--limit N] [--host H] [--apply]`, new module `ob_linkcheck.py` (pure helpers + one
fetch function, testable with a fake fetcher):
- For each active catalog item: its `url` and its `image` (when not empty). Skip hosts in `ob_pricecheck`'s
  NO_FETCH_HOSTS (KSP, payngo, homecenter) — never request them; count them as "not checked".
- Polite: one request at a time, at least 0.5 s between requests to the same host, a 10 s timeout, a normal browser-like
  User-Agent naming no person, HEAD first and a 1-byte ranged GET when HEAD is refused (405/403/501). Follow up to 3
  redirects, only to http(s), re-validating each hop the way `ob_linkinfo` does (no private IPs).
- Classify: ok (2xx/3xx ending in 2xx; for images also an image/* content type or a known image extension),
  moved (final URL on a different path/host — report it, never rewrite automatically), broken (404/410, or DNS
  failure), refused (403/429/blocked — the store blocks scripts; not an error), error (timeout/other).
- Writes results to a new table `link_checks` (migration 45: item_id, kind 'url'|'image', checked_at, status,
  http_status, final_url) — keep only the latest row per (item_id, kind).
- `--apply`: for broken images only, clear `image` on the catalog item (the drawing shows instead) and record it.
  Broken store URLs are never changed automatically: they are listed for the owner.
- Prints a short summary: counts per status and the broken/moved list.

## Admin
`/admin/links`: the latest results — broken first, then moved, refused, error — with the item, the link, the status,
when checked, and a link to edit the item in `/admin/catalog`. A filter for "broken only". `admin_home` shows the
broken count next to the other queues.

## Schedule
Weekly is enough: DEPLOY_AI.md "Tasks" — add `manage.py check-links --apply` as an optional weekly task. Also run it
from `manage.py daily` on Sundays only? No: keep `daily` unchanged; document the weekly task.

## Tests (tests/test_link_check.py)
With a fake fetcher: classification of each status; NO_FETCH hosts never fetched; per-host delay respected (fake clock);
redirect to a private IP refused; `--apply` clears only broken images and never touches URLs; latest-row-only storage;
admin page lists broken first and needs admin login; migration 45.
