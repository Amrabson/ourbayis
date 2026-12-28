# -*- coding: utf-8 -*-
"""What kind of thing a catalog item is, inside its category: the sections of /gifts/<category> and their own pages,
/gifts/<category>/<type> (2026-12-25).

TYPES = {category: [(slug, English, Hebrew, words)]} in the order shoppers see. An item belongs to the first type whose
words are found in its option group, else in its seed_key, else in its English name; an item no type knows is "more".
The slugs are public addresses: don't rename one. `tests/test_types.py` keeps "more" small.
"""
import re

MORE = "more"

TYPES = {
    "kitchen": [
        ("pots-and-pans", "Pots and pans", "סירים ומחבתות",
         r"pots-|pots-set|frying-pan|saucepan|stockpot|dutch-oven|\bwok|pressure-cooker"),
        ("knives-and-boards", "Knives and boards", "סכינים וקרשי חיתוך",
         r"knife|cutting-board|scissors|shears"),
        ("baking", "Baking", "אפייה",
         r"cake-pan|baking|roasting-pan|oven-dish|kugel|rolling-pin|mixing-bowl|measuring|scale|whisk|muffin"),
        ("tools", "Cooking tools", "כלי עזר לבישול",
         r"utensil|peeler|opener|corkscrew|grater|garlic|chopper|thermometer|spice-mill|colander|spinner|salad-bowl|mitts|apron|tongs|french-press"),
        ("storage", "Storage", "אחסון למטבח",
         r"food-containers|food-storage|jar|canister|spice-rack|bread-box|organi[sz]er|cutlery-tray|trolley|lunch-box"),
        ("sink-and-water", "Sink and water", "כיור ומים",
         r"dish-d|dish-rack|dish-soap|water|\bkitchen-bin"),
    ],
    "appliances": [
        ("for-shabbos", "For Shabbos", "לשבת", r"platta|shabbos-urn|slow-cooker"),
        ("kettles-and-coffee", "Kettles and coffee", "קומקומים וקפה", r"kettle|coffee|milk-frother|soda-maker"),
        ("mixers-and-processors", "Mixers and processors", "מיקסרים ומעבדי מזון",
         r"mixer|blender|food-processor|juicer|grinder|ice-cream|food-sealer"),
        ("small-ovens-and-cookers", "Small ovens and cookers", "תנורים קטנים ומכשירי בישול",
         r"fryer|microwave|toaster|grill|rice-cooker|steamer-tefal-mini|egg-cooker|sandwich|waffle|popcorn|bread-maker|hob-single"),
        ("large-appliances", "Large appliances", "מוצרי חשמל גדולים",
         r"fridge|freezer|dishwasher|washing-machine|^dryer|^oven|gas-hob"),
        ("cleaning-and-ironing", "Cleaning, ironing and sewing", "ניקיון, גיהוץ ותפירה",
         r"vacuum|iron|garment-steamer|floor-cleaner|sewing"),
        ("heating-and-cooling", "Heating and cooling", "חימום וקירור", r"air-conditioner|\bfan\b|heater|humidifier|purifier"),
    ],
    "dining": [
        ("plates-and-cutlery", "Plates and cutlery", "צלחות וסכו״ם", r"dinnerware|cutlery|bowls-set"),
        ("serving", "Serving", "כלי הגשה",
         r"serving|cake-|cheese|platter|gravy|tray|salt|salad|oil-bottle|trivet|coaster"),
        ("glasses-and-jugs", "Glasses, jugs and tea", "כוסות, קנקנים ותה",
         r"glassware|wine-glass|water-jug|teapot|tea-set|pitcher|drinks|flask|pump-pot|carbonator|\bmug|water-bottle"),
        ("tablecloths", "Tablecloths and napkins", "מפות ומפיות", r"tablecloth|napkin|table-cover|runner|placemat"),
        ("chairs", "Dining chairs", "כיסאות לפינת אוכל", r"dining-chair"),
    ],
    "bedding": [
        ("sheets", "Sheets", "מצעים", r"sheet|linen-set"),
        ("duvets-and-pillows", "Duvets, pillows and blankets", "שמיכות וכריות",
         r"duvet|pillow|blanket|bedspread|mattress-protector"),
        ("beds-and-mattresses", "Beds and mattresses", "מיטות ומזרנים", r"bed-frame|guest-bed|mattress"),
        ("towels-and-bathroom", "Towels and bathroom", "מגבות ואמבטיה", r"towel|bath|shower|toothbrush"),
        ("laundry", "Drying and laundry", "ייבוש וכביסה", r"drying|laundry|clothes-rack"),
    ],
    "judaica": [
        ("shabbos-table", "Shabbos and havdalah", "שבת והבדלה",
         r"candle|challah|kiddush|havdalah|besamim|shabbos-set|be?nt?cher|zemiros|brachon|platta"),
        ("washing", "Netilas yadayim", "נטילת ידיים", r"netilas|mayim-achronim"),
        ("door-and-wall", "For the door and the wall", "לפתח הבית ולקיר", r"mezuzah|birkas|eishes|tzedakah"),
        ("yom-tov", "Yom Tov", "חגים",
         r"menorah|chanukah|seder|matzah|haggadah|eliyahu|esrog|schach|sukkah|rosh-hashanah|machzor"),
        ("tallis-and-tefillin", "Tallis and tefillin", "טלית ותפילין", r"tallis"),
        ("seforim", "Seforim", "ספרי קודש",
         r"chumash|ein-yaakov|kitzur|gedolos|mishn|rambam|\bshas|siddur|tanach|tehillim|midrash|shtender"),
    ],
    "home": [
        ("sofas-and-shelves", "Sofas and shelves", "ספות ומדפים", r"couch|coffee-table|bookcase|wall-shelf|ottoman|armchair|footstool|tray-table|bookend"),
        ("tables-and-chairs", "Tables, chairs and desks", "שולחנות, כיסאות ומכתבות",
         r"desk|dining-set|folding-chair|folding-table|guest-bed"),
        ("bathroom", "For the bathroom", "לחדר הרחצה", r"toilet|bathroom|shower-head"),
        ("wardrobes-and-storage", "Wardrobes and storage", "ארונות ואחסון",
         r"wardrobe|chest-of|shoe|storage|hanger|hook-rack|coat-stand|cabinet|bedside|suitcase|umbrella"),
        ("lamps-and-decor", "Lamps, mirrors and rugs", "מנורות, מראות ושטיחים",
         r"lamp|vase|clock|mirror|rug|curtain|door-mat|roller-blind|picture-frame|memo-board"),
        ("cleaning", "Cleaning and laundry", "ניקיון וכביסה",
         r"iron|laundry|pedal-bin|bucket|broom|dustpan|mop|sponja"),
        ("tools-and-electrics", "Tools and electrics", "כלי עבודה וחשמל",
         r"drill|tool|extension|timer|smoke|ladder|step-stool|power-strip|flashlight"),
        ("heating-and-air", "Heating and air", "חימום ואוויר", r"heater|dehumidifier|\bfans"),
    ],
    "baby": [
        ("sleep", "Cribs and sleep", "עריסות ושינה", r"crib|cot|playpen|blanket|swaddle|bouncer"),
        ("feeding", "Feeding", "האכלה", r"high-chair|bottle|steriliz|food-blender|nursing"),
        ("bath-and-changing", "Bath and changing", "אמבטיה והחתלה", r"bath|towel|changing|step-stool"),
        ("out-and-about", "Out and about", "יוצאים מהבית", r"stroller|carrier|car-seat|diaper-bag"),
        ("bris", "Bris and first clothes", "ברית ובגדים ראשונים", r"bris|bodysuit"),
    ],
}
_RULES = {cat: [(slug, re.compile(words)) for slug, _en, _he, words in types] for cat, types in TYPES.items()}
NAMES = {(cat, slug): {"en": en, "he": he} for cat, types in TYPES.items() for slug, en, he, _w in types}
NAMES.update({(cat, MORE): {"en": "More", "he": "עוד"} for cat in TYPES})


def type_of(row):
    """The type slug of a catalog row (or a registry row that copied one), MORE when none fits."""
    keys = row.keys()
    texts = [row[k] or "" for k in ("option_group", "seed_key") if k in keys]
    texts.append(re.sub(r"[^a-z0-9]+", "-", (row["name"] or "").lower()).strip("-"))
    for text in filter(None, texts):
        for slug, words in _RULES.get(row["category"], ()):
            if words.search(text):
                return slug
    return MORE


def name(cat, slug, lang):
    return NAMES[(cat, slug)][lang if lang in ("en", "he") else "en"]


def by_type(rows, cat):
    """[(slug, [rows])] in the order of TYPES, "more" last, empty ones left out. Rows keep their order."""
    found = {}
    for r in rows:
        found.setdefault(type_of(r), []).append(r)
    return [(slug, found[slug]) for slug in [t[0] for t in TYPES.get(cat, ())] + [MORE] if slug in found]
