# -*- coding: utf-8 -*-
"""Paste-your-list matching (SPEC_PASTE_LIST.md, 2026-12-11): pure functions, no network, no database.

parse_lines(text)            -> [{"text": "plata", "qty": 1}, ...]   one dict per pasted gift
build_index(catalog_rows)    -> Index  (build once per request; rows are sqlite3.Row or dict)
match(line, rows_or_index)   -> {"best": {"id", "score"} | None, "alternatives": [{"id", "score"}, ...]}

A line is matched to catalog items by token overlap with the item's name, name_he, model, model_he, brand,
its comparison group (slug words and the group's EN/HE name) and, weakly, its category label. English is
lower-cased and plural-folded; Hebrew loses niqqud, quote marks and the ה/ו/ל/ב prefixes. Sizes such as
160x200 / 160×200 are normalised and only add to the score (a sheet set without that size still matches).
"""
import re
import unicodedata

import ob_search

MAX_CHARS = 4000
MAX_LINES = 80
MAX_QTY = 10
THRESHOLD = 0.7          # share of the line's words the item must cover
MAX_ALTERNATIVES = 2
ALT_MARGIN = 0.3         # an alternative must score within this of the best match

# ---------------------------------------------------------------- parsing
_BULLET_RE = re.compile(r"^\s*(?:[-–—•*·▪●◦➢>]+|\d{1,3}[.)])\s+")
_BULLET_BARE_RE = re.compile(r"^\s*[•·▪●◦➢]+\s*")
_TRAIL_PUNCT_RE = re.compile(r"[\s.,;:!?\-–—]+$")
_LEAD_PUNCT_RE = re.compile(r"^[\s.,;:!?\-–—]+")
_QTY_LEAD_X = re.compile(r"^(\d{1,3})\s*(?:×\s*(?!\d)|x(?=\s|$))\s*")
_QTY_TRAIL_X = re.compile(r"^(.*?[^\d\s])\s*[x×]\s*(\d{1,3})$")
_QTY_PAREN_LEAD = re.compile(r"^\((\d{1,3})\)\s*")
_QTY_PAREN_TRAIL = re.compile(r"\s*\((\d{1,3})\)$")
_QTY_LEAD_NUM = re.compile(r"^(\d{1,3})\s+(?=\S)")
_UNIT_WORDS = {"cm", "mm", "m", "ml", "l", "w", "kg", "g", "inch", "liter", "litre", "watt", "גרם", "ליטר", "וואט"}
_ONLY_SIZE_RE = re.compile(r"^[\d\s.,x×*/-]+$")


def _split_pieces(line):
    """A line with commas/semicolons becomes several gifts only when every piece is short (<= 4 words);
    a piece that is only numbers or a size ("160x200") belongs to the piece before it."""
    if not re.search(r"[,;،]", line):
        return [line]
    pieces = [p.strip() for p in re.split(r"[,;،]", line) if p.strip()]
    if len(pieces) < 2 or any(len(p.split()) > 4 for p in pieces):
        return [line]
    out = []
    for p in pieces:
        if out and _ONLY_SIZE_RE.match(p):
            out[-1] += " " + p
        else:
            out.append(p)
    return out


def _take_qty(piece):
    """(text without the quantity, qty)."""
    qty = None
    m = _QTY_LEAD_X.match(piece)
    if m:
        qty, piece = int(m.group(1)), piece[m.end():]
    if qty is None:
        m = _QTY_PAREN_LEAD.match(piece)
        if m:
            qty, piece = int(m.group(1)), piece[m.end():]
    if qty is None:
        m = _QTY_PAREN_TRAIL.search(piece)
        if m:
            qty, piece = int(m.group(1)), piece[:m.start()]
    if qty is None:
        m = _QTY_TRAIL_X.match(piece)
        if m:
            qty, piece = int(m.group(2)), m.group(1)
    if qty is None:
        m = _QTY_LEAD_NUM.match(piece)
        if m:
            rest = piece[m.end():]
            first = (re.split(r"\s+", rest, maxsplit=1)[0] or "").lower().strip(".,")
            if first not in _UNIT_WORDS and not re.match(r"^[x×]\s*\d", rest):
                qty, piece = int(m.group(1)), rest
    qty = max(1, min(qty or 1, MAX_QTY))
    return piece, qty


def parse_lines(text, max_lines=MAX_LINES, max_chars=MAX_CHARS):
    """Pasted text -> [{"text", "qty"}] (at most `max_lines`). Bullets and numbering are stripped, short
    comma/semicolon lists are split, a quantity (2x, x2, 2 ×, (2), "2 sets of ...") is read (cap 10), and
    lines under 2 characters are dropped."""
    out = []
    for raw in (text or "")[:max_chars].replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = _BULLET_RE.sub("", raw, count=1) if _BULLET_RE.match(raw) else _BULLET_BARE_RE.sub("", raw, count=1)
        line = " ".join(line.split())
        if not line:
            continue
        for piece in _split_pieces(line):
            piece, qty = _take_qty(piece.strip())
            piece = _LEAD_PUNCT_RE.sub("", _TRAIL_PUNCT_RE.sub("", " ".join(piece.split())))
            if len(piece) < 2:
                continue
            out.append({"text": piece, "qty": qty})
            if len(out) >= max_lines:
                return out
    return out


# ---------------------------------------------------------------- normalising
_NIQQUD_RE = re.compile("[֑-ׇ]")
_QUOTES_RE = re.compile("[\"'`‘’׳״]")
_SIZE_SRC_RE = re.compile(r"(\d{2,3})\s*[x×*]\s*(\d{2,3})")
_SIZE_TOKEN_RE = re.compile(r"^\d{2,3}x\d{2,3}$")
_TOKEN_RE = re.compile(r"[^\W_]+")
_HEB_RE = re.compile("[֐-׿]")
_FINALS = str.maketrans("ךםןףץ", "כמנפצ")


def _stem(tok):
    if _HEB_RE.search(tok):
        for _ in range(2):
            if len(tok) >= 4 and tok[0] in "הולב":
                tok = tok[1:]
        for suf in ("ים", "ות"):
            if tok.endswith(suf) and len(tok) - 2 >= 3:
                tok = tok[:-2]
                break
        return tok.translate(_FINALS)
    if tok.endswith("ies") and len(tok) > 4:
        return tok[:-3] + "y"
    if tok.endswith(("shes", "ches", "xes", "sses")) and len(tok) > 4:
        return tok[:-2]
    if tok.endswith("s") and not tok.endswith("ss") and len(tok) > 3:
        return tok[:-1]
    return tok


def tokens(text):
    """Stemmed words of `text`, in order; sizes come out as '160x200'; bare numbers are dropped."""
    s = unicodedata.normalize("NFKC", text or "")
    s = _QUOTES_RE.sub("", _NIQQUD_RE.sub("", s)).lower()
    s = _SIZE_SRC_RE.sub(r"\1x\2", s)
    out = []
    for tok in _TOKEN_RE.findall(s):
        if _SIZE_TOKEN_RE.match(tok):
            out.append(tok)
        elif tok.isdigit() or len(tok) < 2:
            continue
        else:
            out.append(_stem(tok))
    return out


_STOP = set(map(_stem, """a an the of and for with my our to in on or some x
    של עם או גם את על לי""".split()))
# words that make a product an accessory of another one ("mattress protector", "platta cover", "dish drainer")
_ACCESSORY = set(map(_stem, """protector cover drainer rack holder stand organizer organiser case bag mat
    dishwasher כיסוי מגן מדיח מתקן מעמד מתלה נרתיק מתקן""".split()))
_WEAK = set(map(_stem, """set sets pair pairs new white black nice big small large gift gifts סט""".split()))

# ---------------------------------------------------------------- synonyms
# Each family is one concept written the ways couples write it; any phrase finds the whole family.
_FAMILIES = [
    ["plata", "platta", "blech", "hot plate", "shabbos plate", "פלטה", "פלטת"],
    ["meicham", "mei cham", "urn", "water urn", "hot water urn", "מיחם"],
    ["becher", "bechers", "kiddush cup", "kiddush cups", "wine cup", "גביע", "גביע קידוש"],
    ["leichter", "leuchter", "candlesticks", "candlestick", "candle sticks", "פמוטים", "פמוט"],
    ["mixer", "מיקסר"],
    ["sheets", "sheet", "sheet set", "bed sheets", "bedsheets", "מצעים", "מצע"],
    ["towels", "towel", "מגבות", "מגבת"],
    ["pots", "pot", "pots and pans", "pots pans", "cookware", "סירים", "סיר"],
    ["dishes", "dinnerware", "dish set", "כלים", "כלי אוכל", "צלחות"],
    ["cutlery", "silverware", "flatware", "סכום"],
    ["fridge", "refrigerator", "מקרר"],
    ["washing machine", "washer", "מכונת כביסה"],
    ["dryer", "clothes dryer", "tumble dryer", "מייבש", "מייבש כביסה"],
    ["microwave", "מיקרוגל"],
    ["kettle", "electric kettle", "קומקום"],
    ["toaster oven", "טוסטר אובן"],
    ["vacuum", "vacuum cleaner", "hoover", "שואב אבק", "שואב"],
    ["iron", "מגהץ"],
    ["mattress", "מזרן"],
    ["duvet", "comforter", "שמיכה"],
    ["pillow", "pillows", "כרית"],
    ["havdalah", "havdallah", "הבדלה"],
    ["challah board", "challah plate", "challah tray", "קרש חלה"],
    ["menorah", "chanukiah", "chanukia", "חנוכייה", "חנוכיה", "חנכיה"],
    ["siddur", "prayer book", "סידור"],
    ["stroller", "pram", "buggy", "עגלה", "עגלת תינוק"],
    ["crib", "cot", "baby bed", "מיטת תינוק"],
] + [list(typed + ours) for typed, ours in ob_search.WORDS]


def _build_synonyms():
    table, longest = {}, 1
    for fam in _FAMILIES:
        alts = []
        for phrase in fam:
            toks = tuple(t for t in tokens(phrase) if t)
            if toks and toks not in alts:
                alts.append(toks)
        for alt in alts:
            table.setdefault(alt, [])
            for other in alts:
                if other not in table[alt]:
                    table[alt].append(other)
            longest = max(longest, len(alt))
    return table, longest


SYNONYMS, _SYN_LONGEST = _build_synonyms()


def _units(line):
    """[(alternatives, weight)] and the line's sizes. An alternative is a tuple of stems that must all appear."""
    toks = tokens(line)
    sizes = [t for t in toks if _SIZE_TOKEN_RE.match(t)]
    words = [t for t in toks if not _SIZE_TOKEN_RE.match(t) and t not in _STOP]
    units, i = [], 0
    while i < len(words):
        for n in range(min(_SYN_LONGEST, len(words) - i), 0, -1):
            key = tuple(words[i:i + n])
            if key in SYNONYMS:
                units.append((SYNONYMS[key], 1.0))
                i += n
                break
        else:
            w = words[i]
            units.append((((w,),), 0.3 if w in _WEAK else 1.0))
            i += 1
    return units, sizes


# ---------------------------------------------------------------- the catalog index
def _get(row, key, default=""):
    try:
        v = row[key]
    except (KeyError, IndexError):
        return default
    return default if v is None else v


_TIER_RANK = {"standard": 0, "basic": 1, "premium": 2}
_AVAIL_RANK = {"in_stock": 0, "unknown": 1, "": 1, "unavailable": 2}


class Index:
    """The catalog rows turned into token sets once, so 80 lines don't re-tokenise 600 items each."""

    def __init__(self, rows):
        try:
            import i18n
            en, he, cats = i18n.T_EN, i18n.T_HE, i18n.CATEGORIES
        except Exception:  # noqa: BLE001  (matching still works without the labels)
            en, he, cats = {}, {}, {}
        self.entries = []
        label_cache = {}
        for r in rows:
            grp = _get(r, "option_group")
            if grp not in label_cache:
                lab = set(tokens(en.get("cmp_name_" + grp, "")) + tokens(he.get("cmp_name_" + grp, "")))
                label_cache[grp] = (lab, len(tokens(en.get("cmp_name_" + grp, "")) or [0]))
            labels, label_len = label_cache[grp] if grp else (set(), 0)
            core_text = " ".join(str(_get(r, f)) for f in ("name", "name_he", "model", "model_he", "brand"))
            core = set(tokens(core_text))
            if grp:
                core |= set(tokens(grp.replace("-", " "))) | labels
            c = cats.get(_get(r, "category"))
            cat = set(tokens(" ".join(c[1:]))) if c else set()
            self.entries.append({
                "id": _get(r, "id"), "group": grp, "core": core, "cat": cat - core, "labels": labels,
                "sizes": {t for t in core if _SIZE_TOKEN_RE.match(t)},
                "label_len": label_len, "name_len": len(tokens(str(_get(r, "name")))),
                "name_toks": {t for t in tokens(str(_get(r, "name"))) if t.isascii()},
                "accessory": set(tokens(str(_get(r, "name")) + " " + str(_get(r, "name_he")))) & _ACCESSORY,
                "tier": _TIER_RANK.get(_get(r, "tier"), 3), "avail": _AVAIL_RANK.get(_get(r, "availability"), 1),
                "featured": 0 if _get(r, "featured") else 1,
            })


def _score(units, sizes, e):
    total = sum(w for _, w in units)
    got = strong = hits = label_hits = 0.0
    for alts, w in units:
        if any(set(a) <= e["core"] for a in alts):
            got += w
            hits += 1
            if w >= 1.0:
                strong += 1
            if any(set(a) <= e["labels"] for a in alts):
                label_hits += 1
        elif any(set(a) <= (e["core"] | e["cat"]) for a in alts):
            got += 0.4 * w
    if not strong or total <= 0:
        return None
    recall = got / total
    if recall < THRESHOLD:
        return None
    score = recall + (0.1 * label_hits / hits if hits else 0)
    if sizes and any(s in e["sizes"] for s in sizes):
        score += 0.25
    return round(score, 2)


def build_index(rows):
    return Index(rows)


def match(line, catalog, lang="en"):
    """Match one pasted line. `catalog` is an Index or the active catalog rows. Ties prefer a comparison
    group's 'standard' tier, then in-stock, then featured. Returns the best item and up to 2 alternatives
    (other groups first, then other tiers of the same group); `best` is None below the threshold."""
    idx = catalog if isinstance(catalog, Index) else Index(catalog)
    text = line if isinstance(line, str) else line.get("text", "")
    units, sizes = _units(text)
    # only Latin-script words: a transliterated term ("meicham") points at the product that uses it, while a
    # generic Hebrew word ("עגלה") would just favour whichever product's Hebrew name happens to use that form
    typed_all = set(tokens(text))
    typed = {t for t in typed_all if t.isascii()}
    scored = []
    if units:
        for e in idx.entries:
            s = _score(units, sizes, e)
            if s is not None:
                # "mattress" should find a mattress before a mattress protector, "plata" a platta before its cover
                if e["accessory"] - typed_all:
                    s = round(s - 0.25, 2)
                # tie-break: a word typed exactly as it appears in the product's own name ("meicham" ->
                # "Shabbos urn (meicham)") wins over the standard-tier preference between equal scores
                scored.append((s, e, 0 if typed & e["name_toks"] else 1))
    if not scored:
        return {"best": None, "alternatives": []}
    scored.sort(key=lambda se: (-se[0], 0 if se[1]["group"] else 1, se[2], se[1]["label_len"], se[1]["tier"],
                                se[1]["avail"], se[1]["featured"], se[1]["name_len"], se[1]["id"]))
    scored = [(sc, e) for sc, e, _lit in scored]
    best_s, best = scored[0]
    rest = scored[1:]
    seen_groups = {best["group"]} if best["group"] else set()
    alts = []
    rest = [(s, e) for s, e in rest if s >= best_s - ALT_MARGIN]
    for s, e in rest:
        if len(alts) >= MAX_ALTERNATIVES:
            break
        if e["group"] and e["group"] in seen_groups:
            continue
        if e["group"]:
            seen_groups.add(e["group"])
        alts.append({"id": e["id"], "score": s})
    for s, e in rest:
        if len(alts) >= MAX_ALTERNATIVES:
            break
        if e["id"] not in {a["id"] for a in alts}:
            alts.append({"id": e["id"], "score": s})
    return {"best": {"id": best["id"], "score": best_s}, "alternatives": alts}


def ranked(line, catalog, limit=24):
    """Catalog ids that match `line`, best first (the same scoring and tie-breaks as `match`, without grouping
    alternatives). Used by the catalog search as a fallback when its word search finds little."""
    idx = catalog if isinstance(catalog, Index) else Index(catalog)
    units, sizes = _units(line or "")
    if not units:
        return []
    typed_all = set(tokens(line))
    typed = {t for t in typed_all if t.isascii()}
    scored = []
    for e in idx.entries:
        s = _score(units, sizes, e)
        if s is None:
            continue
        if e["accessory"] - typed_all:
            s = round(s - 0.25, 2)
        scored.append((s, e, 0 if typed & e["name_toks"] else 1))
    scored.sort(key=lambda se: (-se[0], 0 if se[1]["group"] else 1, se[2], se[1]["label_len"], se[1]["tier"],
                                se[1]["avail"], se[1]["featured"], se[1]["name_len"], se[1]["id"]))
    return [e["id"] for _s, e, _l in scored[:limit]]
