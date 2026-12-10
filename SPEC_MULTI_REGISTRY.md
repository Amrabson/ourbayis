# SPEC: several registries per account (2026-12-10)

## Why
Chareidi parents often set up homes for several children within a few years; a chessed organisation runs registries for
several families; a couple who made a wedding registry later wants a baby registry. Today an account holds exactly one
registry (and a helper can help with only one), so each of these needs a new email address. Removing that limit keeps
families on the site and multiplies the store clicks.

## Rules
- An account can own up to **10** registries (anti-abuse cap; a friendly message past it) and help with any number.
- One registry is **active** per browser session: `session["rid"]`. `user_registry()` returns the active registry when
  the account still owns it or is a member of it; otherwise it falls back exactly as today (first owned, then first
  helped) and clears a stale `rid`. Every existing route keeps calling `user_registry()`, so they all act on the active
  registry without further changes. `is_reg_owner()` keeps its meaning per registry.
- `user_registries()` (new): every registry the account owns or helps with, as rows with a `role` ("owner"/"helper"),
  owned first, newest first within each group.

## Data
- Migration 43: `registry_members` loses `UNIQUE(user_id)` (rebuild the table: copy rows, keep
  `PRIMARY KEY (registry_id, user_id)` and the foreign keys, same column names). Registries already allow several rows per
  `user_id`. No other schema change.

## Screens
- **Switcher.** When an account has 2+ registries: on the dashboard header a compact "Your registries" control listing
  each by `title` + `couple_names` + event type, the active one marked; choosing one POSTs to
  `/registry/switch/<id>` (CSRF; 404 unless owner/member; sets `session["rid"]`; redirects back to a same-site `next`
  checked with `ob_security.safe_next`, default the dashboard). The account menu (header) gets the same list as links
  that POST via small forms. With one registry nothing new is shown except "Start another registry".
- **Start another registry.** A link on the dashboard and the account page → `/registry/new?another=1`. `registry_new`
  today redirects to edit when a registry exists; with `another=1` it shows the empty form instead (no prefill from the
  active registry except the user's name), and on save sets `session["rid"]` to the new one. Over the cap: flash and
  redirect to the dashboard.
  Copy (EN/HE) next to the link: "For another child, a baby registry, or a family you're helping."
- **Helpers.** Accepting an invite adds the membership even when the account already owns or helps with another
  registry, and makes the invited registry active.
- **Account page.** Lists every owned registry (title, link to the public page, "Switch to it"). Deleting the account
  deletes all owned registries (already true through `user_id` cascade; check). `/account/export.json` includes every
  owned registry (with its items, claims etc. as today for the single one), as a list.
- **Emails.** Anything per-account that assumed one registry (weekly summary, owner notifications) must loop over the
  account's registries: notifications already go per registry; the weekly summary sends one email per account with a
  section per registry that has news (keep "at most one a week per person"). Read the code and keep behaviour identical
  for single-registry accounts.
- **Admin.** Where users are listed, show how many registries each owns.
- Guest-facing pages do not change.

## Copy
All new strings in `T_EN` and `T_HE` (Hebrew plural אתם, natural Israeli Hebrew). No banned words (safe/secure/best/top/
leading; Hebrew בטוח/בטיחות/מאובטח/מוביל/הכי טוב). "registry" in English, "רשימה" in Hebrew.

## Tests (tests/test_multi_registry.py)
Create a second registry; switch between them (dashboard shows the active one; items added go to the active one);
switching to someone else's registry → 404; stale `rid` (registry deleted) falls back; the 10 cap; a helper of A accepts
an invite to B and can switch between them; export lists both; delete account removes both; weekly summary for an
account with two registries sends one email covering both; migration 43 keeps existing memberships.
