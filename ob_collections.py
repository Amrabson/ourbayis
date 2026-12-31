# -*- coding: utf-8 -*-
"""Seasonal / themed product collections listed on /gift-ideas and served at /collections/<slug>.

Named ob_collections (not "collections": that would shadow the standard library).

Like guides.py this is a bilingual data module: every English string has a Hebrew twin (`*_he`) and
the renderer falls back to English if a Hebrew field is ever left empty. Content rules: no prices,
no store claims, no halachic rulings ("ask your rav"), never safe/secure/best/top/leading.

Shape of a collection:
    slug, icon (a <symbol> id in base.html's sprite), title / intro / meta (+ _he)
    rules   {"keys": [seed_keys, shown first, in this order],
             "match": [lowercase words looked for in name, name_he and seed_key],
             "starter_group": optional catalog starter_group (always included),
             "categories": optional list that limits "match"}
    season  optional {"month", "day", "weeks_before", "days_after"}: the Yom Tov's first day as
            ob_hebcal numbers it (1 = Nisan ... 7 = Tishrei, 9 = Kislev). The collection is "in
            season" from `weeks_before` weeks before it to `days_after` days after it.
"""
import re
from datetime import date, timedelta

import ob_hebcal

MAX_ITEMS = 48

COLLECTIONS = [
    {
        "slug": "pesach-kitchen",
        "icon": "ill-seder",
        "title": "A Pesach kitchen",
        "title_he": "מטבח לפסח",
        "intro": ("Many families keep a separate set of pots and dishes for Pesach, and some kasher what they "
                  "already own. Ask your rav what to kasher and what to buy new, then use this page to see the "
                  "pots, dishes, seder plate and covers in one place. Check sizes, materials and the store's own "
                  "details before you order."),
        "intro_he": ("הרבה משפחות מחזיקות סט נפרד של סירים וכלים לפסח, ויש שמכשירים את מה שכבר יש להן. כדאי לשאול "
                     "את הרב מה להכשיר ומה לקנות חדש, ואז לראות כאן במקום אחד סירים, צלחות, קערת סדר וכיסויים. "
                     "לפני שמזמינים, כדאי לבדוק מידות, חומרים ופרטים באתר החנות."),
        "meta": ("Pesach pots, dinnerware, a seder plate and matzah and seder covers, gathered in one place for a "
                 "home in Israel."),
        "meta_he": "סירים וכלים לפסח, קערת סדר וכיסויים למצות ולסדר, במקום אחד לבית בישראל.",
        "rules": {
            "keys": ["pesach-pots-set-wmf-comfort-line-4-pots-casserole",
                     "pesach-dinnerware-arcosteel-english-rose-18",
                     "seder-plate",
                     "seder-set-4-pieces-cover-afikoman-cushion-towel-771926",
                     "seder-cover-satin-silver-43cm-770890",
                     "seder-cover-impala-kohen-levi-yisrael-770893",
                     "matzah-cover-afikomen-bag"],
            "match": ["pesach", "seder", "matz", "haggad", "פסח", "הגדה"],
        },
        "season": {"month": 1, "day": 15, "weeks_before": 10, "days_after": 8},
    },
    {
        "slug": "shabbos-table",
        "icon": "ill-candlesticks",
        "title": "The Shabbos table",
        "title_he": "שולחן השבת",
        "intro": ("Candlesticks, kiddush cups, challah boards and covers, an urn and a platta: the things a "
                  "Shabbos table runs on. Check sizes and what is included in each set, and ask your rav about "
                  "anything that depends on how you keep Shabbos."),
        "intro_he": ("פמוטים, גביעי קידוש, קרשי חלה וכיסויים, מיחם ופלטה: מה ששולחן השבת צריך. כדאי לבדוק מידות "
                     "ומה כלול בכל פריט, ולשאול את הרב על כל מה שתלוי באופן שבו שומרים שבת."),
        "meta": ("Candlesticks, kiddush cups, challah boards, an urn, a platta, tablecloths and a havdalah set for "
                 "a Shabbos table."),
        "meta_he": "פמוטים, גביעי קידוש, קרשי חלה, מיחם, פלטה, מפות ומערכת הבדלה לשולחן שבת.",
        "rules": {
            "keys": ["shabbos-candlesticks", "candlesticks-linea-silver-plated-15cm-hazorfim",
                     "candlesticks-hashalva-silver-plated-7cm-hazorfim",
                     "candlesticks-silver-plated-17cm-pair-3459", "candlesticks-sterling-silver",
                     "candle-tray-acrylic-glass-holders-25cm", "candle-tray-acrylic-crystal-holders-25cm",
                     "kiddush-cup-silver-plated", "kiddush-cup-stainless-hammered-7cm-772272",
                     "kiddush-cup-elkant-silver-dipped-hazorfim", "kiddush-cup-sterling-silver",
                     "kiddush-cups-for-guests-6", "kiddush-fountain-set",
                     "kiddush-fountain-aluminium-marble-8-cups-21cm",
                     "kiddush-fountain-crystal-gold-8-cups-23x24cm",
                     "challah-board-knife", "challah-board-mango-wood-marble-knife",
                     "challah-board-mango-wood-epoxy-knife-41x27", "challah-tray-wood-silver-plated-38cm-hazorfim",
                     "challah-knife-engraved", "challah-cover", "challah-cover-velvet-silver-50x40",
                     "challah-cover-faux-leather-embroidered-55x45",
                     "shabbos-urn-meicham", "shabbos-urn-universe-nr713-13l", "shabbos-urn-universe-nr508-8l",
                     "shabbos-urn-40-cup", "shabbos-kettle-or-le-shabat", "shabbos-kettle-topson",
                     "shabbos-kettle-universe-nri5020", "hot-water-pump-pot-for-shabbos",
                     "shabbos-hot-plate-platta", "shabbos-hot-plate-large-family-size",
                     "shabbos-platta-universe-nri856", "shabbos-platta-universe-nri-956x4",
                     "platta-hot-plate-cover",
                     "shabbos-tablecloths-2", "shabbos-tablecloth-embroidered-premium",
                     "havdalah-set", "havdalah-set-borei-3-piece", "havdalah-set-crystal-20cm",
                     "bentchers-set-of-20", "bentcher-stand-wood-silver-plated-vechalta",
                     "shabbos-lamp", "shabbos-timer-syenergy-24h", "shabbos-timer-syenergy-48h",
                     "shabbos-timer-digital-moonled-3680w"],
            "match": ["candlestick", "candle tray", "kiddush", "challah", "havdalah", "bentcher", "shabbos urn",
                      "shabbos kettle", "shabbos tablecloth", "shabbos timer", "shabbos lamp", "platta"],
        },
    },
    {
        "slug": "sukkos",
        "icon": "ill-sukkah",
        "title": "Sukkos",
        "title_he": "סוכות",
        "intro": ("A sukkah, a box for the esrog, a folding table and chairs for guests, and an extension cord for "
                  "the lights. Measure the space you have before you order. Ask your rav about the sukkah itself."),
        "intro_he": ("סוכה, קופסה לאתרוג, שולחן וכיסאות מתקפלים לאורחים וכבל מאריך לתאורה. כדאי למדוד את המקום "
                     "שיש לכם לפני שמזמינים. את השאלות על הסוכה עצמה כדאי להפנות לרב."),
        "meta": "A folding sukkah, esrog boxes, a folding table and chairs and extension cords for a sukkah in Israel.",
        "meta_he": "סוכה מתקפלת, קופסאות לאתרוג, שולחן וכיסאות מתקפלים וכבלים מאריכים לסוכה בישראל.",
        "rules": {
            "keys": ["pop-up-sukkah", "esrog-box", "esrog-box-wood-branches-11-5x20x10",
                     "esrog-box-faux-leather-plaque-lock-12x19x12",
                     "folding-table-6-chairs-shabbos-guests", "folding-chair-ikea-gunde-black",
                     "folding-chair-ikea-froesvi-beech", "extension-cord-nisko-3m-homecenter",
                     "extension-cord-nisko-5m-homecenter", "extension-reel-nisko-4-socket-10m-homecenter"],
            "match": ["sukk", "esrog", "סוכה", "אתרוג"],
        },
        "season": {"month": 7, "day": 15, "weeks_before": 6, "days_after": 8},
    },
    {
        "slug": "chanukah",
        "icon": "ill-menorah",
        "title": "Chanukah",
        "title_he": "חנוכה",
        "intro": ("Menorahs and an oil kit for the eight nights. Check the size and whether it suits a window, a "
                  "doorway or a table. Ask your rav about the setup if you are unsure."),
        "intro_he": ("חנוכיות וערכת שמן לשמונת הימים. כדאי לבדוק את הגודל ואם החנוכייה מתאימה לחלון, לפתח הדלת או "
                     "לשולחן. אם אתם לא בטוחים איך להציב אותה, שאלו את הרב."),
        "meta": "Chanukah menorahs and an oil kit, gathered in one place for a home in Israel.",
        "meta_he": "חנוכיות וערכת שמן לחנוכה, במקום אחד לבית בישראל.",
        "rules": {
            "keys": ["menorah-chanukah", "menorah-chanukah-diamond-36cm-silver-colour",
                     "menorah-ohr-a-silver-plated-39cm-hazorfim", "chanukah-oil-kit-solid-olive-44-cups"],
            "match": ["menorah", "chanukah", "חנוכיה", "חנוכה"],
        },
        "season": {"month": 9, "day": 25, "weeks_before": 5, "days_after": 7},
    },
    {
        "slug": "first-week",
        "icon": "i-house",
        "title": "The first week in a new apartment",
        "title_he": "השבוע הראשון בדירה חדשה",
        "intro": ("Pots, dishes, a kettle, an urn and a platta, towels and sheets: what a couple reaches for in the "
                  "first days after getting the keys. Check what the apartment already has and what is arriving "
                  "with the move."),
        "intro_he": ("סירים, צלחות, קומקום, מיחם ופלטה, מגבות וסדינים: מה שזוג צריך בימים הראשונים אחרי קבלת "
                     "המפתח. כדאי לבדוק מה כבר יש בדירה ומה מגיע עם ההובלה."),
        "meta": ("The basics for the first week in a new apartment in Israel: pots, dishes, a kettle, a platta, "
                 "towels and sheets."),
        "meta_he": "הבסיס לשבוע הראשון בדירה חדשה בישראל: סירים, צלחות, קומקום, פלטה, מגבות וסדינים.",
        "rules": {"keys": [], "match": [], "starter_group": "first_week"},
    },
    {
        "slug": "little-things",
        "icon": "ill-coffee",
        "title": "The little things",
        "title_he": "הדברים הקטנים",
        "intro": ("Mugs, trivets, an apron, a toilet brush, an umbrella: what every home needs and nobody thinks of until "
                  "it is missing. They also give your guests something small to choose."),
        "intro_he": ("ספלים, תחתיות לסירים, סינר, מברשת לאסלה, מטרייה: מה שצריך בכל בית ונזכרים בו רק כשהוא חסר. "
                     "וככה יש לאורחים גם מתנות קטנות לבחור מהן."),
        "meta": "Small everyday things for a new home in Israel: mugs, trivets, aprons, kitchen tools, things for the bathroom and the door.",
        "meta_he": "דברים קטנים ליום-יום בבית חדש בישראל: ספלים, תחתיות לסירים, סינרים, כלי מטבח, דברים לחדר הרחצה ולכניסה.",
        "rules": {
            "keys": ["mug-ikea-gladelig-grey", "mug-ikea-graerev-2-pack", "trivet-ikea-heat-cork-3-pack", "apron-ikea-rinnig-striped",
                     "colander-strainers", "measuring-cups-spoons", "garlic-press-peelers-set", "grater-box-fox-home-boxi-cream",
                     "hand-whisk-fox-home-splendid", "tongs-ikea-finmat-steel-32", "kitchen-scissors-arcos-19-5",
                     "corkscrew-food-appeal-winged", "oven-mitts-set-2-golf-ella", "magnetic-knife-holder-45cm-ace",
                     "napkin-holder-ikea-liksidig-white", "coasters-ikea-glattis-brass-6", "trivet-ikea-laemplig-steel-50x28",
                     "salad-servers-skallknekt-birch", "french-press-ikea-upphetta-0-4l", "lunch-box-ikea-utbjuda-stackable",
                     "water-bottle-ikea-enkelsparig-0-5l", "toilet-brush-ikea-enudden-white", "toilet-roll-stand-ikea-krokfjorden",
                     "toothbrush-holder-ekoln", "bathroom-scale-gold-line-atl-8610", "bath-mat-non-slip", "umbrella-ikea-knalla-black",
                     "picture-frame-ikea-roedalm-oak-30x40", "memo-board-ikea-svensas-black-40x60", "bookends-ikea-relatera-pair-green",
                     "step-stool", "extension-cord-nisko-3m-homecenter", "smoke-detector-gpt-tss912b", "shabbos-timer-syenergy-24h",
                     "candles-tealights-ikea-glimma-100", "netilas-yadayim-cup-plastic-silver-13cm"],
            "match": [],
        },
    },
]

BY_SLUG = {c["slug"]: c for c in COLLECTIONS}


def today():
    """Today's date in Israel; the single seam tests patch (ob_collections.today) to fix the calendar."""
    return ob_hebcal.il_now().date()


def pick(obj, field, lang):
    """Bilingual field with an English fallback (same contract as guides.pick)."""
    if lang == "he":
        he = obj.get(field + "_he")
        if he:
            return he
    return obj.get(field, "")


def first_sentence(text):
    """The first sentence of a short plain-text intro (for index cards)."""
    m = re.search(r"[.!?]\s", text or "")
    return text[:m.start() + 1] if m else (text or "")


# ---------------------------------------------------------------- season
def occurrence(coll, on=None):
    """The collection's next (or current) season as {"date": first day of the Yom Tov, "start", "end",
    "in_season"}, looking at the Hebrew years around `on`; None for a collection with no season.
    "Next" = the first occurrence whose window has not yet ended."""
    s = coll.get("season")
    if not s:
        return None
    on = on or today()
    year = ob_hebcal.to_hebrew(on)[0]
    for y in (year - 1, year, year + 1):
        try:
            yt = ob_hebcal.from_hebrew(y, s["month"], s["day"])
        except ValueError:
            continue
        start = yt - timedelta(weeks=s["weeks_before"])
        end = yt + timedelta(days=s["days_after"])
        if end >= on:
            return {"date": yt, "start": start, "end": end, "in_season": start <= on, "started": yt <= on}
    return None


def in_season(coll, on=None):
    occ = occurrence(coll, on)
    return bool(occ and occ["in_season"])


def seasonal(on=None):
    """[(collection, occurrence)] for every collection in season on `on`, soonest Yom Tov first."""
    out = []
    for c in COLLECTIONS:
        occ = occurrence(c, on)
        if occ and occ["in_season"]:
            out.append((c, occ))
    return sorted(out, key=lambda co: co[1]["date"])


# ---------------------------------------------------------------- items
def _text(row):
    keys = row.keys()
    return " ".join(((row[k] or "") if k in keys else "") for k in ("name", "name_he", "seed_key")).lower()


def _buyable(row):
    return bool(row["url"]) and bool(row["price_nis"]) and (row["availability"] or "") != "unavailable"


def belongs(row, coll):
    """Whether one catalog row falls under the collection's rules (no database, no cap)."""
    r = coll["rules"]
    if row["seed_key"] and row["seed_key"] in r.get("keys", ()):
        return True
    if r.get("starter_group") and (row["starter_group"] or "") == r["starter_group"]:
        return True
    cats = r.get("categories")
    if cats and row["category"] not in cats:
        return False
    text = _text(row)
    return any(w in text for w in r.get("match", ()))


def active_rows(db):
    return db.execute("SELECT * FROM catalog_items WHERE active=1 ORDER BY featured DESC, sort, id").fetchall()


def resolve(coll, rows):
    """The collection's items out of `rows` (all active catalog rows): explicit keys in their order, then
    matches in catalog order; buyable ones (store link, price, not unavailable) before the rest; at most
    MAX_ITEMS."""
    by_key = {r["seed_key"]: r for r in rows if r["seed_key"]}
    out, seen = [], set()
    for k in coll["rules"].get("keys", ()):
        r = by_key.get(k)
        if r is not None and r["id"] not in seen:
            out.append(r)
            seen.add(r["id"])
    for r in rows:
        if r["id"] not in seen and belongs(r, coll):
            out.append(r)
            seen.add(r["id"])
    out = [r for r in out if _buyable(r)] + [r for r in out if not _buyable(r)]
    return out[:MAX_ITEMS]


def collection_items(db, coll):
    return resolve(coll, active_rows(db))


def in_season_for_item(row, on=None):
    """Titles-first lookup for a product page: the in-season collections this catalog row belongs to."""
    return [c for c, _ in seasonal(on) if belongs(row, c)]
