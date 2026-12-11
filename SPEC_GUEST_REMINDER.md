# SPEC: "Remind me before the simcha" (2026-12-11)

## Why
Guests open a registry when the invitation arrives, often weeks early, mean to buy later, and forget. One timely
reminder brings them back when they are ready to give — and store purchases are where the site earns.

## Guest side
- On the public registry page (`/r/<slug>`), not on `/sample`, not for draft or closed registries, only when the
  registry has an `event_date` at least 3 days away: a small block near the gift list, "Remind me before the simcha" /
  "תזכירו לי לפני השמחה", with one email field (labelled), a hidden honeypot, and a short line: "One email about a week
  before {date}, with the link to this registry. Nothing else, and you can cancel it from that email."
- POST `/r/<slug>/remind` (CSRF; rate-limited per IP and per registry; honeypot) → validates the email
  (`ob_security.valid_email`), computes `send_on = event_date − 7 days` (or `event_date − 2 days` when the event is
  less than 9 days away; never in the past: at least tomorrow), stores one row, and redirects back with a flash
  "We'll remind you on {date}." The same email for the same registry is stored once (a second request just keeps the
  row and shows the same flash — never reveal whether an email was already there).
- Never put the email in a URL.

## Data
Migration 46: `guest_reminders` (id, registry_id → registries ON DELETE CASCADE, email, lang, send_on TEXT date,
token_hash (sha256 of a random token, for the cancel link), created_at). UNIQUE(registry_id, email). Rows are
**deleted** right after the email is queued, or when cancelled — nothing is kept afterwards.

## Sending
- `manage.py remind-guests` (also called from `manage.py daily`, after `remind-claims`): for each row with
  `send_on <= today` whose registry is still open and whose event_date has not passed: queue one email in the guest's
  language through `ob_mail.enqueue` (the designed HTML version via `ob_mailhtml.safe_html` like other mails) and
  delete the row; rows for closed/passed registries are deleted without sending. Needs `OB_BASE_URL` (refuse like
  remind-claims does without it).
- Email: subject "{couple}'s {event} is on {date}" / Hebrew equivalent; body: the date (Hebrew date too via
  `ob_hebcal` when available, like elsewhere), how many gifts are still available ("{n} gifts are still open"), the
  registry link button, and a one-line note that this was the only reminder. Cancel link `/reminders/<token>/off`
  (GET shows a confirm button; POST with CSRF deletes the row — one click from email clients must not delete on a
  prefetch).

## Couple side
Dashboard: "{n} guests asked to be reminded before the simcha" (count only — the couple never sees the emails).

## Legal pages
Privacy "What we store" (EN + HE): reminder emails are kept only until the reminder is sent or cancelled, are not shown
to the couple, and are used for nothing else.

## Rules
EN + HE for every string; no banned words; accessibility (labelled field, status flash announced). No new dependency.

## Tests (tests/test_guest_reminder.py)
Form shows only for a public/unlisted open registry with a date ≥ 3 days away (not sample, draft, closed, no date, too
close); POST stores one row with the right send_on (7 days / 2 days / tomorrow rules); duplicate keeps one row and
same flash; invalid email and honeypot; CSRF; rate limit; remind-guests sends due rows in the right language and deletes
them, skips/deletes closed or passed ones, refuses without OB_BASE_URL; `daily` includes it; cancel link GET does not
delete, POST deletes; dashboard count; migration 46; privacy text in both languages.
