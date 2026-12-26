"""One gift to several homes (2026-12-26): reads a pasted list of names and addresses, one home per line. Pure, no Flask.

A line is a row copied from a spreadsheet (tabs) or typed with commas: "Levi family, Herzl 12, apt 3, Jerusalem, 052-1234567".
The name comes first and the city last; a phone number is found wherever it is. What can't be told is left empty for the
person to fill in: a guess is always shown before anything is ordered."""
import re

FIELDS = ("name", "street", "apt", "city", "phone")
CAPS = dict(name=160, street=160, apt=80, city=80, phone=40)
MAX = 40
_COUNTRY = {"israel", "ישראל", "il"}
_HEADS = {"name", "names", "family", "street", "address", "city", "town", "phone", "mobile", "apt", "apartment", "שם", "משפחה",
          "שם משפחה", "רחוב", "כתובת", "עיר", "טלפון", "נייד", "דירה"}


def _phone(cell):
    """The cell as a phone number, or "". A postcode (5 or 7 digits, no 0 in front) isn't one; a spreadsheet drops the 0."""
    if re.search(r"[^\d\s()+.\-/]", cell):
        return ""
    d = re.sub(r"\D", "", cell)
    if len(d) == 9 and d[0] in "57" and "+" not in cell:
        return "0" + d
    return cell if 9 <= len(d) <= 15 else ""


def _postcode(cell):
    return bool(re.fullmatch(r"\d{5}|\d{7}", cell))


def _line(line):
    cells = [" ".join(c.split()).strip(" \"'") for c in (line.split("\t") if "\t" in line else re.split(r"[,;|،]", line))]
    cells = [c for c in cells if c]
    if not cells or sum(c.lower().strip(" *:") in _HEADS for c in cells) >= 2:
        return None
    out = dict.fromkeys(FIELDS, "")
    rest = []
    for c in cells:
        p = "" if out["phone"] else _phone(c)
        if p:
            out["phone"] = p
        elif c.lower() not in _COUNTRY and not _postcode(c):
            rest.append(c)
    if not rest:
        return None
    out["name"], rest = rest[0], rest[1:]
    if len(rest) > 2 and not re.search(r"\d", rest[0]) and re.fullmatch(r"\d{1,4}[a-zא-ת]?(/\d+)?", rest[1], re.I):   # the house number had a column of its own
        rest[:2] = [rest[0] + " " + rest[1]]
    if len(rest) >= 2:
        out["street"], out["city"], out["apt"] = rest[0], rest[-1], ", ".join(rest[1:-1])
    elif rest:
        out["street" if re.search(r"\d", rest[0]) else "city"] = rest[0]
    return clean(out)


def clean(row):
    return {k: " ".join(str(row.get(k) or "").split())[:CAPS[k]] for k in FIELDS}


def parse(text):
    """The homes in a pasted list, in order."""
    return [r for r in (_line(ln) for ln in (text or "")[:20000].splitlines()) if r]


def pack(rows):
    """The list as the form carries it to its second step: one home per line, a tab between fields."""
    return "\n".join("\t".join(r[k] for k in FIELDS) for r in rows)


def unpack(text):
    out = []
    for ln in (text or "")[:40000].splitlines():
        cells = ln.split("\t")
        if len(cells) == len(FIELDS):
            out.append(clean(dict(zip(FIELDS, cells))))
    return out


def missing(row):
    """What a store can't deliver without."""
    return [k for k in ("name", "street", "city") if not row[k]]


def tidy(rows):
    """Without empty rows, and each home once."""
    out, seen = [], set()
    for r in rows:
        key = tuple(r[k].lower() for k in ("name", "street", "apt", "city"))
        if any(key) and key not in seen:
            seen.add(key)
            out.append(r)
    return out
