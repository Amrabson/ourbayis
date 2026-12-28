"""Catalog search: forgiving word matching for the catalog and the couple's "add gifts" list.

Every word the person types must match somewhere (name, Hebrew name, brand, model line), but each
word may match in several spellings: plurals are folded ("sheets" -> "sheet", "knives" -> "knife",
"מגבות" -> "מגב"), and common alternative words/transliterations map to the catalog's own wording
("shabbat" -> "shabbos", "plata" -> "platta", "refrigerator" -> "fridge", "פלטה" -> "פלטת").
SQL LIKE (GLOB where a word must not be found inside another) — no FTS table to keep in sync for ~600 rows.
"""
import re

# alternative word -> extra spellings to try (the catalog's own words). Keys are lowercase.
SYNONYMS = {
    "shabbat": ("shabbos",), "shabbas": ("shabbos",), "shabbes": ("shabbos",), "sabbath": ("shabbos",),
    "plata": ("platta", "hot plate"), "hotplate": ("hot plate", "platta"),
    "warming": ("hot plate", "platta"), "blech": ("hot plate", "platta"),
    "urn": ("meicham", "urn"), "mechem": ("meicham",), "hot water": ("urn", "meicham", "pump pot"),
    "refrigerator": ("fridge",), "frig": ("fridge",),
    "silverware": ("cutlery",), "flatware": ("cutlery",), "utensil": ("cutlery",), "fork": ("cutlery",),
    "spoon": ("cutlery", "spoon"),
    "dish": ("dinnerware", "dish"), "plates": ("dinnerware", "platter"), "china": ("porcelain", "dinnerware"),
    "becher": ("kiddush",), "goblet": ("kiddush",),
    "candle": ("candlestick", "candle"), "leichter": ("candlestick",),
    "washer": ("washing", "washer"), "laundry": ("washing", "laundry", "dryer"),
    "linen": ("linen", "sheet", "duvet"), "bedding": ("sheet", "duvet", "pillow", "blanket", "bedspread"),
    "linens": ("linen", "sheet", "duvet"), "comforter": ("duvet",), "quilt": ("duvet", "quilted"),
    "sofa": ("couch",), "settee": ("couch",), "carpet": ("rug",),
    "cholent": ("slow cooker", "cholent"), "crockpot": ("slow cooker",), "crock pot": ("slow cooker",),
    "airfryer": ("air fryer",),
    "pan": ("pan", "pots", "saucepan"), "skillet": ("frying pan",), "pot": ("pots", "pot", "stockpot"),
    "glasses": ("glassware",), "cups": ("cup", "glass"),
    "seforim": ("sefarim",), "sforim": ("sefarim",), "bookshelf": ("bookcase",), "books": ("bookcase", "sefarim"),
    "siddur": ("siddurim",), "chumash": ("chumashim",), "bencher": ("bentcher",), "bentscher": ("bentcher",),
    "etrog": ("esrog",), "hanukkah": ("chanukah", "menorah"), "chanukiah": ("menorah",),
    "hanukiah": ("menorah",), "netilat": ("netilas",), "washing cup": ("netilas",), "havdala": ("havdalah",),
    "mezuza": ("mezuzah",), "mezuzos": ("mezuzah",), "mezuzot": ("mezuzah",),
    "challa": ("challah",), "chala": ("challah",), "hallah": ("challah",),
    "squeegee": ("sponja",), "mop": ("sponja",), "sponga": ("sponja",),
    "heater": ("heater",), "radiator": ("heater",),
    # Hebrew: everyday words -> the wording used in name_he
    "פלטה": ("פלטת",), "פלאטה": ("פלטת",), "מיחם": ("מיחם",), "סכום": ("סכו״ם",), "סכו\"ם": ("סכו״ם",),
    "מקרר": ("מקרר",), "צלחות": ("כלי אוכל", "פורצלן"), "כלים": ("כלי אוכל", "כלים"),
    "מצעים": ("מצעים",), "שמיכה": ("שמיכ",), "כוס": ("כוס", "גביע"), "גביע": ("גביע",),
    "ספונג'ה": ("ספונג׳ה",), "ספונגה": ("ספונג׳ה",), "חנוכיה": ("חנוכייה",), "פמוטים": ("פמוט",),
    "שבת": ("שבת", "לשבת"), "ספרים": ("ספרי", "ספרייה"),
}

# What people call a thing, and what the catalog calls it, a line for each thing. A phrase counts as one word. ob_match reads this too,
# for pasted lists. Only words for something we have: a search for what we don't should say so.
WORDS = (
    # rooms
    ("nightstand, night stand, night table, bedside cabinet", "bedside table"),
    ("dresser, קומודה", "chest of drawers"),
    ("closet, armoire", "wardrobe"),
    ("book shelf, seforim shelf, sefarim shelf, ארון ספרים, ארון לספרים, מדף ספרים, ספריה", "bookcase"),
    ("matress, mattres", "mattress"), ("מזרון", "מזרן"),
    ("double mattress, queen mattress, מזרן זוגי, מזרון זוגי", "mattress — 160"),
    ("double bed, queen bed, מיטה זוגית", "bed frame — 160, bed frame with storage — 160"),
    ("desk lamp, bedside lamp, מנורת לילה", "table lamp, מנורת שולחן"),
    ("doormat, welcome mat, שטיח כניסה", "door mat"),
    ("bath rug, bathroom rug", "bath mat"),
    ("bed sheets, fitted sheet, flat sheet, כלי מיטה", "sheet set"),
    ("shelving", "wall shelf, bookcase"),
    ("shoe shelf, מתקן נעליים, מתקן לנעליים, מדף נעליים", "shoe rack, shoe cabinet"),
    ("ac, ac unit, aircon, air con", "air conditioner"),
    ("standing fan", "pedestal fan"),
    ("torch", "flashlight"),
    ("arm chair, armchairs, armchair, easy chair, lounge chair, accent chair, כורסא", "armchair, wing chair, recliner, כורסה"),
    ("window blind, window shade, window shades, תריס גלילה, וילונות גלילה", "roller blind, וילון גלילה"),
    ("photo frame, photo frames, מסגרת תמונה, מסגרות, מסגרות לתמונות", "picture frame, מסגרת לתמונה"),
    ("toilet paper holder, toilet roll holder, toilet roll stand, מחזיק נייר טואלט, מתקן לנייר טואלט", "toilet paper stand"),
    ("bulletin board, notice board, pin board, לוח שעם", "memo board"),
    ("luggage, suitcase set, travel bag, מזוודה, סט מזוודות", "suitcases"),
    ("scales, weighing scale, weighing scales", "scale"),
    ("air cleaner, air filter", "air purifier"),
    ("full length mirror", "standing mirror"),
    ("pouf, footstool, פוף", "ottoman"),
    ("end table, שולחן צד", "coffee table, bedside table, side table"),
    ("כסא משרדי, כסא מחשב, כיסא מחשב, כסא לשולחן כתיבה", "desk chair"),
    ("מכתבה", "שולחן כתיבה"), ("כסא", "כיסא"), ("כסאות", "כיסאות"),
    ("robe, dressing gown, חלוק רחצה", "bathrobe"),
    ("hairdryer, blow dryer, פן", "hair dryer"),
    ("surge protector, מפצל, מפצל חשמל", "power strip"),
    ("shabbos clock, shabbat clock", "shabbos timer"),
    ("toolbox, tool box, tool kit, ארגז כלים, כלי עבודה", "tool set"),
    # kitchen
    ("garbage can, garbage, trash can, trash, rubbish bin, dustbin, wastebasket, פח אשפה, פח זבל, פחים", "bin"),
    ("stove, stovetop, stove top, cooktop, gas range", "gas hob, induction hob"),
    ("תנור בילד אין, תנור משולב", "oven — built-in"),
    ("refridgerator, refrigirator", "fridge"),
    ("water dispenser, tami4, tami 4, תמי4, תמי 4", "water bar"),
    ("espresso, nespresso, espresso machine, אספרסו, נספרסו, מכונת אספרסו, coffee maker", "coffee machine"),
    ("bread machine, מכונת לחם", "bread maker"),
    ("hand blender, stick blender, בלנדר יד", "immersion blender"),
    ("soup pot, stock pot, סיר מרק", "stockpot"),
    ("fleishig pots, milchig pots, meat pots, dairy pots, סירים בשריים, סירים חלביים", "pots & pans, pot set, stockpot"),
    ("dishes, dish set, dishes set, plate set, set of dishes, dinner set, סט צלחות, מערכת אוכל, סט ארוחה", "dinnerware"),
    ("drinking glasses, כוסות שתייה, כוסות שתיה", "glassware"),
    ("water pitcher, קראפה", "pitchers & carafes, water jug"),
    ("kitchen table, שולחן מטבח", "dining table"),
    ("sieve, strainer", "colander"),
    ("cup, coffee cup, coffee mug, tea cup, tea mug, כוס קפה, כוסות קפה, כוס לקפה", "mug, ספל"),
    ("place mat, place mats, פלייסמטים, פלסמט", "placemat, פלייסמט"),
    ("pot stand, pot stands, hot pad, hot pads, תחתית לסיר, תחתית לסיר חם", "trivet"),
    ("muffin pan, muffin tin, muffin tins, cupcake tin, cupcake pan, תבנית קאפקייקס", "muffin"),
    ("coffee press, cafetiere, פרנץ' פרס, פרנץ פרס", "french press"),
    ("vacuum packer, vacuum packing machine, food saver, מכונת ואקום, ואקום", "vacuum sealer"),
    ("breakfast tray, מגש לארוחת בוקר", "bed tray"),
    ("tiered stand, tiered tray, cupcake stand, מעמד קומות", "serving stand"),
    ("drinking bottle, drink bottle, reusable bottle, בקבוק שתייה, בקבוק שתיה", "water bottle"),
    ("serviette holder, napkins holder, מחזיק מפיות", "napkin holder"),
    ("tupperware, food containers, קופסאות אוכל", "food storage container"),
    ("dish towels, tea towels, מגבת מטבח", "kitchen towel"),
    ("bread board, לוח חיתוך", "cutting board"),
    ("cheese grater, פומפיה, מגררת", "box grater"),
    ("oven gloves, potholder, pot holder, כפפות אפייה", "oven mitts"),
    ("סיר טיגון ללא שמן, מטגן ללא שמן", "air fryer"),
    ("סלטייה, סלטיה", "salad bowl"),
    ("fruit bowl", "serving bowl"), ("serving dish", "serving platter, serving bowl, serving plate"),
    ("cake plate, מגש עוגות", "cake stand, cake dome"),
    ("spice rack", "spice jars"),
    ("cookie jar, צנצנת עוגיות", "glass storage jar"),
    ("pepper mill, salt and pepper mill, pepper grinder, מטחנת פלפל", "spice mill"),
    ("lasagna pan, תבנית קוגל, תבנית פשטידה", "kugel pans, glass baking dishes"),
    ("tea pot, תיון, קומקום תה", "teapot"),
    ("סבוניה", "soap dispenser"),
    # washing
    ("clothes horse, clothesline, laundry rack, מתלה כביסה, מתלה לכביסה", "clothes drying rack"),
    ("laundry bin, פח לכביסה", "laundry basket, laundry hamper"),
    ("vacum, vaccum, vaccuum", "vacuum"),
    ("מטאטא ויעה, יעה ומטאטא", "dustpan"),
    ("steam mop", "steam floor cleaner"),
    # Shabbos, Yom Tov, sefarim
    ("בלעך, בלך", "platta"),
    ("מפה לשבת", "shabbos tablecloth"),
    ("נרתיק, נרתיק טלית, נרתיק לטלית", "tallis bag, tallis and tefillin bags"),
    ("meichem, מייחם", "meicham"),
    ("חמין, סיר חמין", "slow cooker"),
    ("licht, lichter", "candlestick"), ("tea light, tea lights, tealight, tealights, tea candles, נרונים", "tealights"), ("פמוטים מכסף", "פמוטי כסף"),
    ("besamim box, spice box, קופסת בשמים", "besamim holder"),
    ("chanukiya", "menorah"),
    ("mezuzah cover, נרתיק מזוזה, נרתיק למזוזה", "mezuzah case"),
    ("birchas habayis, birkat habayit, home blessing", "birkas habayis"),
    ("tehilim, תהלים", "tehillim"), ("chumashim", "chumash"),
    ("negel vasser, negel vaser, neggel vasser, wash cup, washing bowl, כוס נטילת ידיים, כוס נטילת ידים, כוס נטילה", "netilas yadayim"),
    ('gemara, talmud, גמרא, גמרות, ש"ס', "shas"),
    ("mishna berurah, mishnah berurah, mishnah berura, mishna brura, mishnah brurah", "mishna berura"),
    ("mishnayot, mishnayos", "mishnayos"),
    ("zemirot, zmiros, zmirot", "zemiros"),
    ("birkon, בנטשער", "bentcher"),
    ("shtander, lectern, שטענדער, סטענדער", "shtender"),
    ("succah, sukah", "sukkah"),
    # a new baby
    ("pack n play, pack and play, travel crib", "playpen"),
    ("bassinet, cradle", "baby crib"),
    ("onesie, onesies, baby clothes", "bodysuits"),
    ("crib sheet, סדינים למיטת תינוק", "crib bedding"),
    ("burp cloth, חיתולי טטרה, חיתולי בד", "muslin"),
    # makers, as they're written in Hebrew
    ("kitchen aid, קיטשן אייד, קיטשנאייד, קיצ'נאייד", "kitchenaid"), ("קנווד", "kenwood"), ("בוש", "bosch"), ("נינג'ה, נינגה", "ninja"),
    ("מג'ימיקס, מגימיקס", "magimix"), ("בריטה", "brita"), ("טפאל", "tefal"), ("דלונגי", "delonghi"), ("סמסונג", "samsung"),
    ("פיליפס", "philips"), ("יוניברס", "universe"), ("יונדאי, היונדאי", "hyundai"), ("איקאה", "ikea"), ("סולתם", "soltam"),
    ("ורדינון", "vardinon"), ("נעמן", "naaman"), ("ארקוסטיל", "arcosteel"),
)
WORDS = tuple((tuple(typed.split(", ")), tuple(ours.split(", "))) for typed, ours in WORDS)
for _typed, _ours in WORDS:
    for _w in _typed:
        SYNONYMS[_w] = SYNONYMS.get(_w, ()) + _ours

# Words that are also found inside others: "shas" in Shabbos (as a plural), "bin" in cabinet, "תה" in תהילים, "קלחת" in מקלחת. They have to be
# a word by themselves, and lose no plural ending. app.js FIND_WHOLE is the same list.
WHOLE = {"shas", "dishes", "glasses", "bin", "hob", "cot", "ac", "iron", "robe", "hammer", "פן", "תה", "לול", "בוש", "מגב", "פוך", "קלחת", 'ש"ס'}
# A name with one of these before its " — " is something for the thing, not the thing: it comes after, unless it's what was typed.
FOR_THE_THING = ("cover", "protector", "organizer", "sharpener", "flask", "sealer", "holder")     # a vacuum flask isn't a vacuum

_HE = re.compile(r"[֐-׿]")
_EDGE = "[^a-zא-ת]"     # beside a word: anything that isn't a letter
# names + brand take every spelling; the long model line only the word as typed, or a stem like
# "glass" would hit every "ceramic glass" / "tempered glass" description
SEARCH_FIELDS = ("name", "name_he", "brand")
LITERAL_FIELDS = ("model", "model_he")


def _singular(w):
    """English/Hebrew plural -> a shorter stem that still appears inside the singular."""
    out = []
    if w in WHOLE:
        return out
    if _HE.search(w):
        if len(w) > 5 and w.endswith(("ות", "ים")):   # stems >= 4 letters: מגבות must not hit מגב (squeegee)
            out.append(w[:-2])
        if len(w) > 2 and w.endswith("ה"):
            out.append(w[:-1] + "ת")       # construct form: פלטה -> פלטת שבת
        return out
    if len(w) > 4 and w.endswith("ves"):
        out += [w[:-3] + "fe", w[:-3] + "f"]   # knives -> knife, shelves -> shelf
    if len(w) > 4 and w.endswith("ies"):
        out.append(w[:-3] + "y")
    if len(w) > 4 and w.endswith(("ches", "shes", "sses", "xes")):
        out.append(w[:-2])
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        out.append(w[:-1])
    return out


def _plain(word):
    """As the lists here write it: small letters, and " and ' for the Hebrew marks."""
    return word.lower().replace("״", '"').replace("׳", "'")


def terms(q):
    """What was typed, in words; a phrase the lists know is one of them ("kitchen garbage can" -> kitchen, garbage can)."""
    words = [w for w in re.split(r"[\s,/]+", _plain((q or "").strip())) if w][:8]   # bounded SQL size
    out, i = [], 0
    while i < len(words):
        for n in range(min(4, len(words) - i), 1, -1):
            phrase = " ".join(words[i:i + n])
            if any(p in SYNONYMS for p in [phrase] + _singular(phrase)):
                break
        else:
            n = 1
        out.append(" ".join(words[i:i + n]))
        i += n
    return [t for t in out if len(t) > 1] or out


def word_variants(word):
    w = _plain(word)
    vs = [w] + list(SYNONYMS.get(w, ()))
    for s in _singular(w):
        vs += [s] + list(SYNONYMS.get(s, ()))
    seen, out = set(), []
    for v in vs:
        if v and v not in seen:
            seen.add(v)
            out.append(v)
    return out


def page_find_map():
    """SYNONYMS for the in-page find boxes. app.js `findParts` splits what is typed as `terms` does, and folds plurals itself, by the
    same rules as `_singular`."""
    return {k: list(v) for k, v in SYNONYMS.items()}


def strong_variants(word):
    """The word as typed plus the catalog words it stands for — not the bare plural stem, which is
    what makes "plates" also hit "hot plate"."""
    w = _plain(word)
    vs = [w] + list(SYNONYMS.get(w, ()))
    for s in _singular(w):
        vs += [x for x in SYNONYMS.get(s, ()) if x != s]
    return list(dict.fromkeys(vs))


def rank_expr(q, fields=("name", "name_he")):
    """(SQL expression, params) to ORDER BY ahead of the normal order. Per typed word: 0 when a name
    starts with it in any spelling ("Sheet sets" for "sheets"), 1 when a name contains it or a
    synonym ("Dinnerware" for "plates"), 2 otherwise (a stem inside a name, or the model line)."""
    typed = [t for t in terms(q) if len(t) > 1]
    if not typed:
        return "", []        # never "0": a bare integer in ORDER BY means "column 0"
    parts, params = [], []
    for strong, every in ((strong_variants(t), word_variants(t)) for t in typed):
        starts, anywhere = [], []
        for v in every:                       # "Sheet sets", "Towel set", "Dinnerware…" open with it
            _add(starts, params, fields, v, start=True)
        for v in strong:
            _add(anywhere, params, fields, v)
        parts.append(f"(CASE WHEN {' OR '.join(starts)} THEN 0 WHEN {' OR '.join(anywhere)} THEN 1 ELSE 2 END)")
    known = {v for t in typed for v in word_variants(t)}
    if not any(a in v for a in FOR_THE_THING for v in known):
        what = "lower(substr(name, 1, instr(name || ' —', ' —')))"
        parts.append("(CASE WHEN " + " OR ".join([what + " GLOB ?"] * len(FOR_THE_THING)) + " THEN 2 ELSE 0 END)")
        params += [f"* {a}*" for a in FOR_THE_THING]
    return "(" + " + ".join(parts) + ")", params


def _like(v):
    return "%" + v.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _add(ors, params, fields, v, start=False):
    """Append the test that a field has `v` (`start`: opens with it), for each field, and its parameter. A word in WHOLE has to be a
    word by itself; another of up to three letters has to open one ("pan" isn't "dustpan")."""
    for form in dict.fromkeys((v, v.replace('"', "״").replace("'", "׳"))):    # the catalog writes both ש״ס and נינג'ה
        whole, short = v in WHOLE, re.fullmatch(r"[a-z]{1,3}", v)
        for f in fields:
            if whole or (short and not start):
                ors.append(f"' ' || lower({f}) || ' ' GLOB ?")
                params.append((" " if start else f"*{_EDGE}") + form + (_EDGE if whole else "") + "*")
            else:
                ors.append(f"{f} LIKE ? ESCAPE '\\'")
                params.append(_like(form)[1:] if start else _like(form))


def search_clause(q, fields=SEARCH_FIELDS, literal_fields=LITERAL_FIELDS):
    """(" AND (...) AND (...)", params) for a free-text query; ("", []) when there's nothing to match."""
    sql, params = "", []
    for typed in terms(q):
        ors = []
        for v in word_variants(typed):
            _add(ors, params, fields, v)
        _add(ors, params, literal_fields, typed)
        sql += " AND (" + " OR ".join(ors) + ")"
    return sql, params


# shown on the search page before anything is typed, and when nothing was found
POPULAR = {"en": ("platta", "urn", "towels", "pots", "candlesticks", "dinnerware", "vacuum", "sheets"),
           "he": ("פלטה", "מיחם", "מגבות", "סירים", "פמוטים", "כלי אוכל", "שואב אבק", "מצעים")}
