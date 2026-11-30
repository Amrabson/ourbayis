# -*- coding: utf-8 -*-
"""Share-card images (1200x630) in the site's own design, drawn by headless Chrome:

    python tools/make_og_cards.py

writes static/og-home-en.png, og-home-he.png (homepage and every page without its own card) and
static/og-registry-en.png, og-registry-he.png (any couple's registry link). Since the 2026-11-30
redesign the card is the homepage's product table (HERO_KEYS) beside the headline, styled by static/style.css. Needs
Chrome or Edge (like tools/screenshots.py) and network for the Google Fonts; no pip dependencies.
Rerun after changing the plan drawing or these words (i18n `og_*`).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_tmp = Path(tempfile.mkdtemp())
os.environ["OB_DB_PATH"] = str(_tmp / "og.db")  # never touch the real database
os.environ.setdefault("OB_SECRET_KEY", "og-cards")
os.environ["OB_ENV_FILE"] = str(_tmp / "none.env")

import app as A  # noqa: E402
from flask import render_template_string, session  # noqa: E402
from tools.screenshots import find_browser  # noqa: E402

FILLS = {"salon": dict(done=5, total=8, pct=.62), "kitchen": dict(done=4, total=9, pct=.44),
         "bedroom": dict(done=3, total=4, pct=.75), "entry": dict(done=1, total=3, pct=.33)}

PAGE = """<!doctype html>
<html lang="{{ lang }}" dir="{{ 'rtl' if rtl else 'ltr' }}"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Heebo:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{{ css }}">
<style>
  html, body { margin: 0; width: 1200px; height: 630px; overflow: hidden; background: #fff; }
  .og { width: 1200px; height: 630px; box-sizing: border-box; display: grid; grid-template-columns: 540px 1fr;
        align-items: center; gap: 44px; padding: 56px 60px; }
  .og .pill { display: inline-block; background: var(--accent-soft); color: var(--accent-deep); font-weight: 700;
              border-radius: 999px; padding: 8px 18px; font-size: 22px; margin: 0 0 22px; }
  .og h1 { font-size: 74px; line-height: 1.02; letter-spacing: -.035em; margin: 0 0 22px; color: var(--ink); }
  html[dir="rtl"] .og h1 { letter-spacing: 0; line-height: 1.1; }
  .og p.line { font-size: 26px; line-height: 1.35; color: var(--ink-soft); margin: 0 0 30px; }
  .og .mark { display: flex; align-items: center; gap: 12px; font-weight: 800; font-size: 34px; letter-spacing: -.03em; margin: 0; }
  .og .mark span { width: 44px; height: 44px; border-radius: 11px; background: var(--ink); display: grid; place-items: center; }
  .og .hx-table { aspect-ratio: auto; height: 518px; }
  .og .hx-tag { font-size: 15px; }
</style></head>
<body><div class="og">
  <div>
    <p class="pill">{{ t('og_' ~ kind ~ '_kicker') }}</p>
    <h1>{{ t('og_' ~ kind ~ '_a') }} {{ t('og_' ~ kind ~ '_em') }}</h1>
    <p class="line">{{ t('og_' ~ kind ~ '_line') }}</p>
    <p class="mark"><span><svg viewBox="0 0 24 24" width="44" height="44" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="round"><path d="M6 11.5 12 7l6 4.5V18H6z"/><path d="M10.5 18v-3.5h3V18"/></svg></span>OurBayis</p>
  </div>
  <div class="hx-table">
    {% for c in items %}
    <div class="hx-tile hx-tile-{{ loop.index }}"><img src="{{ c['image'] }}" alt="" referrerpolicy="no-referrer">
      <span class="hx-tag"><span class="hx-dot"></span><span class="hx-tag-text">{{ pick(c, 'name') | truncate(18, True, '…') }} <strong>₪{{ '{:,}'.format(c['price_nis'] or 0) }}</strong></span></span></div>
    {% endfor %}
  </div>
</div></body></html>
"""


def main():
    exe = find_browser()
    out = _tmp / "cards"
    out.mkdir()
    css = (ROOT / "static" / "style.css").as_uri()
    for kind in ("home", "registry"):
        for lang in ("en", "he"):
            with A.app.test_request_context(f"/?lang={lang}"):
                session["lang"] = lang
                db = A.get_db()
                items = [r for k in A.HERO_KEYS for r in [db.execute(
                    "SELECT * FROM catalog_items WHERE active=1 AND seed_key=? AND image != ''", (k,)).fetchone()] if r]
                html = render_template_string(PAGE, kind=kind, css=css, items=items)
            src = out / f"{kind}-{lang}.html"
            src.write_text(html, encoding="utf-8")
            target = ROOT / "static" / f"og-{kind}-{lang}.png"
            subprocess.run([exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=15000",
                            "--window-size=1200,630", f"--screenshot={target}", src.as_uri()],
                           check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
            print("wrote", target, target.stat().st_size if target.exists() else "MISSING")
    shutil.rmtree(_tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
