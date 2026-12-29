"""Order packet for "We'll order it for you" (2026-12-16): turns a concierge request into the exact fields an
Israeli store checkout asks for, so the operator can copy them one by one. Pure functions, no Flask.

Israeli checkouts (KSP, Shufersal, IKEA IL, ...) usually ask for first name / last name separately, the street and
the house number in separate boxes, a 10-digit mobile starting 05, and a city chosen from a Hebrew list. Guests
abroad type all of that freely, often in English, so this module splits and normalises it. Every helper keeps the
original text available: a guess is shown beside what the guest typed, never instead of it.
"""
import re

# English spellings guests use -> the Hebrew name the store's city list shows. Keys are normalised by _city_key
# (lower case, no punctuation, no spaces), so "Beit-Shemesh", "beit shemesh" and "Bet Shemesh" all match.
_CITIES = {
    "ירושלים": ("jerusalem", "yerushalayim", "yerushalaim", "yerushalim"),
    "בית שמש": ("beitshemesh", "betshemesh", "bethshemesh", "ramatbeitshemesh", "rbs"),
    "בני ברק": ("bneibrak", "beneibrak", "bneibraq"),
    "מודיעין עילית": ("modiinillit", "modiinilit", "kiryatsefer"),
    "מודיעין-מכבים-רעות": ("modiin", "modiinmaccabimreut", "modiinmakabimreut"),
    "ביתר עילית": ("beitarillit", "betarillit", "beitar", "betar", "beitarilit"),
    "אלעד": ("elad",),
    "תל אביב-יפו": ("telaviv", "telavivyafo", "telavivjaffa", "tlv"),
    "חיפה": ("haifa", "chaifa"),
    "פתח תקווה": ("petahtikva", "petachtikva", "petachtikvah", "petahtikvah", "petahtiqwa"),
    "רמת גן": ("ramatgan",),
    "גבעתיים": ("givatayim", "givataim"),
    "רעננה": ("raanana", "ranana"),
    "כפר סבא": ("kfarsaba", "kfarsava"),
    "הרצליה": ("herzliya", "herzliyah", "hertzliya"),
    "נתניה": ("netanya", "natanya", "netanyah"),
    "אשדוד": ("ashdod",),
    "אשקלון": ("ashkelon", "ashqelon"),
    "רחובות": ("rehovot", "rechovot"),
    "ראשון לציון": ("rishonlezion", "rishonletzion", "rishon"),
    "חולון": ("holon", "cholon"),
    "בת ים": ("batyam",),
    "באר שבע": ("beersheva", "beersheba", "beershevah"),
    "צפת": ("tzfat", "safed", "tsfat", "zefat"),
    "טבריה": ("tiberias", "teveria", "tveria"),
    "עפולה": ("afula",),
    "חדרה": ("hadera", "chadera"),
    "רמלה": ("ramla",),
    "לוד": ("lod",),
    "אפרת": ("efrat", "efrata"),
    "מעלה אדומים": ("maaleadumim", "maaleiadumim"),
    "גבעת זאב": ("givatzeev",),
    "קרית גת": ("kiryatgat",),
    "קרית מלאכי": ("kiryatmalachi",),
    "קרית אתא": ("kiryatata",),
    "קרית ביאליק": ("kiryatbialik",),
    "קרית שמונה": ("kiryatshmona",),
    "קרית יערים": ("kiryatyearim", "telzstone", "telstone"),
    "אור יהודה": ("oryehuda",),
    "יבנה": ("yavne", "yavneh"),
    "נס ציונה": ("nesziona", "nesstziona", "nestziona"),
    "הוד השרון": ("hodhasharon",),
    "כרמיאל": ("karmiel", "carmiel"),
    "נהריה": ("nahariya", "nahariyya"),
    "עכו": ("akko", "acre", "acco"),
    "אילת": ("eilat", "elat"),
    "דימונה": ("dimona",),
    "שוהם": ("shoham",),
    "גבעת שמואל": ("givatshmuel",),
    "קצרין": ("katzrin", "qatsrin"),
    "עמנואל": ("emmanuel", "emanuel", "immanuel"),
    "חשמונאים": ("hashmonaim", "chashmonaim"),
    "גני תקווה": ("ganeitikva", "ganeytikva"),
    "זכרון יעקב": ("zichronyaakov", "zikhronyaakov", "zichron"),
    "קרית ארבע": ("kiryatarba",),
}
_CITY_INDEX = {alias: he for he, aliases in _CITIES.items() for alias in aliases}
_CITY_INDEX.update({_he: _he for _he in _CITIES})  # a Hebrew name typed as is maps to itself


def _city_key(text):
    t = (text or "").strip().lower()
    t = re.sub(r"^(the\s+)?(city\s+of\s+)", "", t)
    t = re.sub(r"[\s\-'\"`’.,_]+", "", t)
    t = t.replace("qiryat", "kiryat").replace("kiriat", "kiryat").replace("kiryath", "kiryat")
    return t


def city_he(city):
    """The Hebrew city name a store's list shows, for a city typed in English or Hebrew; "" when unknown."""
    raw = (city or "").strip()
    if not raw:
        return ""
    if raw in _CITY_INDEX:
        return _CITY_INDEX[raw]
    return _CITY_INDEX.get(_city_key(raw), "")


# The same cities on the site's own pages: how people write them, not how a store's list does. An area people name on its
# own keeps its name.
_CITY_EN = {
    "ירושלים": "Yerushalayim", "בית שמש": "Beit Shemesh", "רמת בית שמש": "Ramat Beit Shemesh", "בני ברק": "Bnei Brak",
    "מודיעין עילית": "Modiin Illit", "קרית ספר": "Kiryat Sefer", "מודיעין": "Modiin", "מודיעין-מכבים-רעות": "Modiin",
    "ביתר עילית": "Beitar Illit", "ביתר": "Beitar", "אלעד": "Elad", "תל אביב": "Tel Aviv", "תל אביב-יפו": "Tel Aviv",
    "חיפה": "Haifa", "פתח תקווה": "Petach Tikva", "רמת גן": "Ramat Gan", "גבעתיים": "Givatayim", "רעננה": "Raanana",
    "כפר סבא": "Kfar Saba", "הרצליה": "Herzliya", "נתניה": "Netanya", "אשדוד": "Ashdod", "אשקלון": "Ashkelon",
    "רחובות": "Rechovot", "ראשון לציון": "Rishon LeZion", "חולון": "Holon", "בת ים": "Bat Yam", "באר שבע": "Beer Sheva",
    "צפת": "Tzfat", "טבריה": "Teveria", "עפולה": "Afula", "חדרה": "Hadera", "רמלה": "Ramla", "לוד": "Lod", "אפרת": "Efrat",
    "מעלה אדומים": "Maale Adumim", "גבעת זאב": "Givat Zeev", "קרית גת": "Kiryat Gat", "קרית מלאכי": "Kiryat Malachi",
    "קרית אתא": "Kiryat Ata", "קרית ביאליק": "Kiryat Bialik", "קרית שמונה": "Kiryat Shmona", "קרית יערים": "Kiryat Yearim",
    "אור יהודה": "Or Yehuda", "יבנה": "Yavne", "נס ציונה": "Nes Ziona", "הוד השרון": "Hod Hasharon", "כרמיאל": "Karmiel",
    "נהריה": "Nahariya", "עכו": "Akko", "אילת": "Eilat", "דימונה": "Dimona", "שוהם": "Shoham", "גבעת שמואל": "Givat Shmuel",
    "קצרין": "Katzrin", "עמנואל": "Emmanuel", "חשמונאים": "Chashmonaim", "גני תקווה": "Ganei Tikva",
    "זכרון יעקב": "Zichron Yaakov", "קרית ארבע": "Kiryat Arba",
}
_CITY_HE = {"ramatbeitshemesh": "רמת בית שמש", "rbs": "רמת בית שמש", "kiryatsefer": "קרית ספר", "modiin": "מודיעין",
            "telaviv": "תל אביב", "telavivyafo": "תל אביב", "telavivjaffa": "תל אביב", "tlv": "תל אביב"}


def city_shown(city, lang):
    """A couple's city for a reader of `lang`: typed once, in either script, and shown in the page's own when it's a city we
    know. Anything else ("Lakewood, NJ") stays as they typed it."""
    typed = (city or "").strip()
    if bool(re.search("[א-ת]", typed)) == (lang == "he"):
        return typed
    if lang == "he":
        return _CITY_HE.get(_city_key(typed)) or city_he(typed) or typed
    return _CITY_EN.get(re.sub(r"\s+", " ", typed).replace("קריית", "קרית"), typed)


_STREET_WORDS = r"(?:rechov|rehov|st|st\.|street|rd|rd\.|road|ave|ave\.|avenue|blvd|boulevard|רח'|רחוב|שד'|שדרות)"


def split_street(street):
    """("Herzl", "12") from "Herzl 12", "12 Herzl St", "רחוב הרצל 12", "Nachal Dolev 23/4". The number keeps any
    letter or slash ("12א", "23/4"); ("<as typed>", "") when no house number is found."""
    s = re.sub(r"\s+", " ", (street or "").strip()).strip(" ,")
    if not s:
        return "", ""
    num = r"(\d{1,4}(?:\s?[a-zA-Zא-ת](?![a-zA-Zא-ת]))?(?:/\d{1,4})?)"
    m = re.match(r"^(.*?\D)[\s,]+" + num + r"$", s)  # name then number (the Israeli order)
    if m:
        name, number = m.group(1), m.group(2)
    else:
        m = re.match(r"^" + num + r"[\s,]+(.+)$", s)  # number then name (how guests from abroad write it)
        if not m:
            return s, ""
        number, name = m.group(1), m.group(2)
    name = re.sub(r"(^|\s)" + _STREET_WORDS + r"(?=\s|$)", " ", name, flags=re.I)
    name = re.sub(r"\s+", " ", name).strip(" ,.")
    return (name or s), number.replace(" ", "")


def split_apt(apt):
    """("4", "2") from "apt 4, floor 2", "Apartment 4 / 2nd floor", "דירה 4 קומה 2"; a bare "4" -> ("4", "");
    "3rd floor" -> ("", "3"). Anything it can't read comes back whole as the apartment."""
    s = re.sub(r"\s+", " ", (apt or "").strip())
    if not s:
        return "", ""
    if re.fullmatch(r"\d{1,4}[a-zA-Zא-ת]?", s):
        return s, ""
    floor = ""
    m = (re.search(r"(?:floor|fl\.?|קומה)\s*#?\s*(-?\d{1,3})", s, flags=re.I)
         or re.search(r"(-?\d{1,3})(?:st|nd|rd|th)?\s*floor", s, flags=re.I))
    if m:
        floor = m.group(1)
        s = (s[:m.start()] + " " + s[m.end():]).strip(" ,/;-")
    a = re.search(r"(?:apt\.?|apartment|flat|unit|דירה|#)\s*#?\s*(\d{1,4}[a-zA-Zא-ת]?)", s, flags=re.I)
    if a:
        return a.group(1), floor
    if re.fullmatch(r"\d{1,4}[a-zA-Zא-ת]?", s):
        return s, floor
    if floor and not s:
        return "", floor
    return (apt or "").strip(), ""


def split_name(full):
    """("Dina", "Levi") from "Dina Levi"; a family name, "The Levi family" -> ("", "Levi"); one word -> (word, "").
    Several given names go to the first box: "Chaya Sara Levi" -> ("Chaya Sara", "Levi")."""
    s = re.sub(r"\s+", " ", (full or "").strip())
    if not s:
        return "", ""
    fam = re.match(r"^(?:the\s+)?(.+?)\s+family$", s, flags=re.I) or re.match(r"^משפחת\s+(.+)$", s)
    if fam:
        return "", fam.group(1).strip()
    parts = s.split(" ")
    if len(parts) == 1:
        return s, ""
    return " ".join(parts[:-1]), parts[-1]


def phone_il(phone):
    """(local "052-1234567", digits "0521234567") for an Israeli number typed any way ("+972 52 123 4567",
    "00972-52-1234567", "052.123.4567"); ("", "") when it doesn't look Israeli (a store wants a local number)."""
    d = re.sub(r"\D", "", phone or "")
    if d.startswith("00972"):
        d = "0" + d[5:]
    elif d.startswith("972"):
        d = "0" + d[3:]
    elif len(d) in (8, 9) and not d.startswith("0"):
        d = "0" + d
    if re.fullmatch(r"05\d{8}", d) or re.fullmatch(r"07\d{8}", d):
        return d[:3] + "-" + d[3:], d
    if re.fullmatch(r"0[2-489]\d{7}", d):
        return d[:2] + "-" + d[2:], d
    return "", ""


def fields(row, item=None):
    """The copy-ready fields for the operator, in checkout order: a list of dicts with key, label, value and an
    optional hint (what the guest typed, when the value is a guess). Empty values are left out."""
    out = []

    def add(key, label, value, hint=""):
        value = (value or "").strip()
        if value:
            out.append(dict(key=key, label=label, value=value, hint=hint))

    if row["registry_id"]:
        return out  # the address is the couple's delivery note; the page shows it whole
    first, last = split_name(row["recipient_name"])
    add("first", "First name", first)
    add("last", "Last name", last, hint=("typed: " + row["recipient_name"]) if first or last else "")
    if not first and not last:
        add("name", "Name", row["recipient_name"])
    street, number = split_street(row["street"])
    typed_street = "typed: " + row["street"] if number else ""
    add("street", "Street", street, hint=typed_street)
    add("number", "House number", number)
    apt, floor = split_apt(row["apt"])
    split = (apt, floor) != ((row["apt"] or "").strip(), "")
    add("apt", "Apartment", apt, hint=("typed: " + row["apt"]) if split and apt else "")
    add("floor", "Floor", floor, hint=("typed: " + row["apt"]) if split and not apt else "")
    he = city_he(row["city"])
    if he and he != (row["city"] or "").strip():
        add("city", "City (Hebrew)", he, hint="typed: " + row["city"])
    else:
        add("city", "City", row["city"], hint="" if he else "not in the city list: check the store's spelling")
    local, digits = phone_il(row["recipient_phone"])
    if local:
        add("phone", "Phone", digits, hint=local)
    else:
        add("phone", "Phone (not an Israeli number?)", row["recipient_phone"])
    return out


def packet_text(row, item, store_url, delivery_note="", want=""):
    """Everything in one plain-text block, for a note or a WhatsApp to a helper placing the order. `want`: the colour, size or
    model the couple asked for."""
    lines = ["Order #%d" % row["id"]]
    if item is not None:
        lines.append("Item: %s%s" % (item["name"], (" / " + item["name_he"]) if item["name_he"] else ""))
        lines.append("Store: %s" % (item["store"] or "-"))
    if want:
        lines.append("The couple asked for: %s" % want)
    if store_url:
        lines.append("Link: %s" % store_url)
    n = max(1, (row["qty"] if "qty" in row.keys() else 1) or 1)
    price = row["item_price_nis"] or 0
    if n > 1:
        lines.append("Quantity: %d" % n)
    lines.append("Expected price: ₪%s" % "{:,}".format(price) + (" (%d x ₪%s)" % (n, "{:,}".format(price // n)) if n > 1 else ""))
    if row["registry_id"]:
        lines.append("Deliver to the couple: %s" % (delivery_note or "(no delivery note: ask the couple)"))
    else:
        for f in fields(row, item):
            lines.append("%s: %s" % (f["label"], f["value"]))
    if row["note"]:
        lines.append("Gift note: %s" % row["note"])
    return "\n".join(lines)
