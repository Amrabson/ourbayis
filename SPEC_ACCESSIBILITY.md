# SPEC: accessibility audit, fixes and statement (2026-12-10)

## Why
Israeli law (the Equal Rights for Persons with Disabilities accessibility regulations for services, 2013) expects a
public website to meet Israeli Standard IS 5568, which follows WCAG 2.0 level AA, and to publish an accessibility
statement. It also makes the site easier for older relatives abroad who are a large share of the guests.
No accessibility "overlay" widget: fix the pages themselves.

## Audit (public and couple-facing templates; admin pages only for labels and keyboard use)
Check and fix, recording each finding and fix in the CHANGELOG entry:
1. **Images.** Every `<img>` has an `alt`: product pictures use the product name; purely decorative images and SVG icons
   `alt=""` / `aria-hidden="true"`. Inline SVG drawings that carry meaning get `role="img"` + an `aria-label`.
2. **Forms.** Every input/select/textarea has a visible `<label>` (or `aria-label` when a visible label is not possible);
   required fields marked with `required` and a visible marker; error messages tied to fields where practical
   (`aria-describedby`); the honeypot field stays hidden from assistive tech (`aria-hidden`, `tabindex=-1`, already so —
   verify).
3. **Keyboard.** Every control works by keyboard: the room filter buttons, carousels, the currency/language switches,
   the menu button (`aria-expanded`), `<details>` blocks, copy buttons, modal dialogs (`<dialog>`: focus moves in on open,
   Esc closes, focus returns to the opener). Visible focus style on every interactive element (`:focus-visible` outline
   with enough contrast in both themes of the pastel bands).
4. **Skip link.** "Skip to main content" / "דילוג לתוכן הראשי" as the first focusable element, visible on focus,
   targeting `<main id="main">`.
5. **Structure.** One `<h1>` per page; headings in order; landmarks (`header`, `nav` with `aria-label`, `main`,
   `footer`); lists as lists; tables (if any) with headers.
6. **Language.** `<html lang dir>` already set; English fragments inside Hebrew pages (and the reverse) that a screen
   reader would mispronounce get `lang="en"`/`lang="he"` where they are whole phrases (brand names may stay).
7. **Contrast.** Compute contrast for the main text/background pairs in static/style.css (body text, muted/hint text,
   button text, links, text on each pastel band, the price colour, badges). Fix anything under 4.5:1 for normal text
   (3:1 for large text and UI component boundaries) by adjusting the colour variable, keeping the v5 look. List the
   pairs and ratios in the CHANGELOG entry.
8. **Motion and zoom.** Respect `prefers-reduced-motion` (turn off carousel auto-scroll/animations); the viewport meta
   must not block zoom (no `maximum-scale`/`user-scalable=no`); text reflows at 200% zoom without horizontal scrolling
   on the main pages.
9. **Status messages.** Flash messages are announced (`role="status"` or `aria-live="polite"`; errors `role="alert"`).
10. **Links.** Links that open a new tab say so to screen readers (visually hidden "(opens in a new tab)" /
    "(נפתח בכרטיסייה חדשה)"); no empty links; "↗" arrows `aria-hidden`.

## Accessibility statement page
- Route `/accessibility` (EN + HE, in the sitemap, footer link "Accessibility" / "הצהרת נגישות" on every page).
- Content, plain language, sections: what we did (standard IS 5568 / WCAG 2.0 AA as the target, the main
  adjustments above); how the site works with assistive tech (keyboard, screen readers, zoom); known limits (store
  pages and payment providers are other sites we don't control; product pictures come from the stores and are
  described by the product name; some older couple-entered text may lack a language mark); how to report a problem
  (the contact page, topic "Accessibility" added to the contact form's topic list, and — when set — the contact named in
  `OB_ACCESSIBILITY_CONTACT`, free text like "Name, phone, email", shown as is after escaping); the date the statement was
  last updated (`ACCESSIBILITY_UPDATED = "2026-12-10"` constant in i18n.py like `TERMS_UPDATED`).
- `manage.py check` warns when `OB_ACCESSIBILITY_CONTACT` is not set (the regulations expect a named contact).
- No claims of full compliance: say the site aims to meet the standard and was reviewed on the date shown.

## Copy rules
EN + HE for everything; no banned words (safe/secure/best/top/leading; בטוח/בטיחות/מאובטח/מוביל/הכי טוב); Hebrew plural.

## Tests (tests/test_accessibility.py)
Statement page in both languages and in the sitemap; footer link on home; skip link is the first link in `<body>` and
targets `#main`; on home, /catalog, a catalog item, /sample, /send, a guide, signup and the registry form: every `<img>`
has an alt attribute, every visible input/select/textarea has a label or aria-label, exactly one `<h1>`; flash container
has role/aria-live; viewport meta has no maximum-scale; the contact form offers the Accessibility topic; `check` warns
without `OB_ACCESSIBILITY_CONTACT`.
