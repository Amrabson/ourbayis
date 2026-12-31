# -*- coding: utf-8 -*-
"""The store's own delivery charge, for the "We'll order it for you" quote (2026-12-13, SPEC_CONCIERGE_DELIVERY.md).

When the operator orders ONE gift for a guest, the store charges the operator for delivery, so the quote has to
include it. Pure functions, no I/O: `delivery_quote(store, price_nis, item)` -> (shekels, exact).

Table keys are the catalog's `store` names. Every rule was read from the store's own delivery page on 2026-12-13
(the URL is in `source`). A store with no published rule falls back to a flat estimate, flagged `exact=False`, and
the operator corrects it on the admin page once the store has said what it charges at checkout.

Rule fields (all optional):
  tiers      [(below, fee), ...]  price < below -> fee (checked in order)
  rest       fee once every tier is passed (0 = free)
  pct, minimum   percentage of the price with a floor (IKEA)
  free_from  price >= free_from -> free; below it the charge is unknown (estimate) when `tiers`/`rest` are absent
  large      (shekels, exact) the store's own rule for big items; absent -> the large-item estimate
  covers_large   the normal rule already applies to furniture and appliances (IKEA)
  estimate_only  nothing usable is published: always an estimate
  foreign    ships from abroad: import charges may apply
"""
import os


def _env_int(name, default):
    try:
        return max(0, int(float(os.environ.get(name, "").strip() or default)))
    except ValueError:
        return default


DELIVERY_ESTIMATE_SMALL = _env_int("OB_DELIVERY_ESTIMATE_SMALL", 40)
DELIVERY_ESTIMATE_LARGE = _env_int("OB_DELIVERY_ESTIMATE_LARGE", 250)

LARGE_APPLIANCE_FROM = 1000  # shekels: an `appliances` item at or above this is a big appliance

# option groups (catalog `option_group`) that are furniture or big appliances, whatever they cost
LARGE_GROUPS = frozenset((
    "fridge", "washing-machine", "dryer", "dishwasher", "oven", "air-conditioner", "small-freezer",
    "couch", "bed-frame", "bed-frame-single", "guest-bed", "wardrobe", "mattress", "mattress-single",
    "dining-set", "dining-chair", "chest-of-drawers", "baby-crib", "stroller", "bookcase", "desk",
    "coffee-table", "bedside-table", "shoe-cabinet", "bathroom-cabinet", "sukkah", "area-rug",
))

RULES = {
    "KSP": dict(rest=35, source="https://ksp.co.il/files/policy_w/pdf_687e2fa0da5ff.pdf"),
    "IKEA": dict(pct=5, minimum=290, covers_large=True,
                 source="https://www.ikea.com/il/he/customer-service/services/delivery/"),
    "Heichal Menachem": dict(tiers=[(251, 35), (401, 30)], rest=22,
                             source="https://www.heichal.co.il/articles/משלוחים/11"),
    "Bug": dict(tiers=[(249, 29), (399, 19)], rest=0, source="https://www.bug.co.il/delivery/"),
    "Vardinon": dict(tiers=[(299, 30)], rest=0, source="https://www.vardinon.co.il/customer-service/orders"),
    "Golf & Co": dict(tiers=[(199, 24), (349, 14)], rest=0,
                      source="https://www.golfco.co.il/customer-service/deliveries"),
    "Shilav": dict(tiers=[(199, 29)], rest=0, large=(200, False),  # furniture: carrier charges 200-850
                   source="https://www.shilav.co.il/pages/%D7%9E%D7%93%D7%99%D7%A0%D7%99%D7%95%D7%AA-"
                          "%D7%9E%D7%A9%D7%9C%D7%95%D7%97%D7%99%D7%9D"),
    "Fox Home": dict(tiers=[(249, 25)], rest=0, source="https://www.foxhome.co.il/pages/deliveries"),
    "Hazorfim": dict(tiers=[(399, 39)], rest=0,
                     source="https://hazorfim.co.il/customer%20service/shipping/shipping.html"),
    "Homestyle": dict(tiers=[(299, 25)], rest=0, source="https://www.homestyle.co.il/policies/shipping-policy"),
    "Kdusha": dict(free_from=599, source="https://www.kdusha.co.il"),
    # shipping page: ₪29, free from ₪349 (a banner says 199; the page's figure is used); furniture priced per product
    "Baby Star": dict(tiers=[(349, 29)], rest=0, source='https://www.baby-star.co.il/pages/%D7%9E%D7%A9%D7%9C%D7%95%D7%97%D7%99%D7%9D'),
    "Motsesim": dict(free_from=199,
                     source="https://motsesim.co.il/pages/%D7%AA%D7%A7%D7%A0%D7%95%D7%9F-"
                            "%D7%9E%D7%A9%D7%9C%D7%95%D7%97%D7%99%D7%9D"),
    # appliances are "free delivery" only per product, and stairs / crane / fridge-door extras are paid to the
    # carrier: nothing dependable, so every quote is an estimate (large items use the large estimate)
    "Machsanei Chashmal": dict(estimate_only=True, source="https://www.payngo.co.il/delivery_terms"),
    # ships from abroad: USD 9.95, about 35 shekels, plus possible import charges
    "Judaica WebStore": dict(rest=35, foreign=True, source="https://www.judaicawebstore.com/shippingpolicy.aspx"),
    # read in the browser 2026-12-14
    "Judaica Gifts": dict(rest=59, source='https://www.judaicagifts.co.il/product/%D7%92%D7%91%D7%99%D7%A2-%D7%9C%D7%A7%D7%99%D7%93%D7%95%D7%A9-%D7%9E%D7%AA%D7%9B%D7%AA-%D7%A2%D7%9D-%D7%94%D7%91%D7%A8%D7%9B%D7%94-%D7%9E%D7%94%D7%95%D7%93%D7%A8/'),
    "Moonled": dict(rest=35, source='https://moonled.co.il/he/questions-and-answers'),   # free from ₪250 only with a coupon: not assumed
    "Classica Asher": dict(tiers=[(350, 35)], rest=0, source='https://classica-asher.co.il/%D7%9E%D7%A9%D7%9C%D7%95%D7%97%D7%99%D7%9D/'),
    # the charge is printed on each product page (per unit), so there is no flat figure to quote
    "ACE": dict(per_product=True, source='https://www.ace.co.il/terms-of-use'),
    "Cookshop": dict(per_product=True, source='https://cookshop.co.il/%d7%aa%d7%a7%d7%a0%d7%95%d7%9f-%d7%94%d7%97%d7%91%d7%a8%d7%94/'),
    "Lastprice": dict(per_product=True, source='https://www.lastprice.co.il/userTerms'),
    "Avi Sofer": dict(per_product=True, source='https://www.soferavi.co.il/%D7%9E%D7%95%D7%A6%D7%A8%D7%99%D7%9D/%d7%98%d7%95%d7%a1%d7%98%d7%a8-%d7%90%d7%95%d7%91%d7%9f-%d7%9e%d7%95%d7%a8%d7%a4%d7%99-%d7%a8%d7%99%d7%a6%d7%90%d7%a8%d7%93-444002-%d7%a9%d7%97%d7%95%d7%a8/'),
    # charge shown only at checkout (2026-12-14): Kdusha (free from ₪599 above), Pomeranz Books, Hakol LaBait,
    # Culinartica, Home Center, Lev HaBayit -> estimate
}


def _rule(store):
    return RULES.get((store or "").strip())


def is_large(item, price_nis=None):
    """True for furniture and big appliances: an `appliances` item from LARGE_APPLIANCE_FROM shekels, or an option
    group (fridge, couch, bed frame, mattress, crib, stroller ...) on the large list."""
    if item is None:
        return False
    try:
        group = (item["option_group"] or "").strip()
    except (KeyError, IndexError, TypeError):
        group = ""
    if group in LARGE_GROUPS:
        return True
    try:
        cat = item["category"]
        price = price_nis if price_nis is not None else item["price_nis"]
    except (KeyError, IndexError, TypeError):
        return False
    return cat == "appliances" and (price or 0) >= LARGE_APPLIANCE_FROM


def is_foreign(store):
    """True when the store ships from abroad, so import charges may come on top of the delivery charge."""
    rule = _rule(store)
    return bool(rule and rule.get("foreign"))


def delivery_quote(store, price_nis, item=None):
    """(shekels, exact) for ONE item at `price_nis` from `store`. A known rule gives its charge with exact=True
    (0 = free); an unknown store, or a price a store's page doesn't cover, gives a flat estimate with exact=False."""
    price = int(price_nis or 0)
    rule = _rule(store)
    if is_large(item, price) and not (rule and rule.get("covers_large")):
        if rule and rule.get("large"):
            return int(rule["large"][0]), bool(rule["large"][1])
        return DELIVERY_ESTIMATE_LARGE, False
    if not rule or rule.get("estimate_only") or rule.get("per_product"):
        return DELIVERY_ESTIMATE_SMALL, False
    if rule.get("pct") is not None:
        return max(int(rule.get("minimum", 0)), int(round(price * rule["pct"] / 100.0))), True
    if "rest" not in rule:  # only a free threshold is known
        if price >= rule["free_from"]:
            return 0, True
        return DELIVERY_ESTIMATE_SMALL, False
    for below, fee in rule.get("tiers", ()):
        if price < below:
            return int(fee), True
    return int(rule["rest"]), True


def quotes_together(goods):
    """[(shekels, exact)] for several things ordered at once, from [(store, price_nis, item[, how many]), ...], the
    price being that of them all: a store delivers its things together, so its charge (by its rule for their sum) sits
    on the first of them and the others are free. Furniture, big appliances and stores that charge per product keep a
    charge for each piece."""
    out, by_store = [None] * len(goods), {}
    for i, (store, price, item, *more) in enumerate(goods):
        n = max(1, more[0] if more else 1)
        each = int(price or 0) // n
        store, rule = (store or "").strip(), _rule(store)
        alone = is_large(item, each) and not (rule and rule.get("covers_large"))
        if alone or (rule and rule.get("per_product")):
            nis, exact = delivery_quote(store, each, item)
            out[i] = (nis * n, exact)
        elif not store:
            out[i] = delivery_quote(store, price, item)
        else:
            by_store.setdefault(store, []).append(i)
    for store, idx in by_store.items():
        for n, i in enumerate(idx):
            out[i] = (0, True) if n else delivery_quote(store, sum(int(goods[k][1] or 0) for k in idx))
    return out


def free_from(store):
    """The order value from which `store` delivers for free, when its page says so; else None."""
    rule = _rule(store)
    if not rule or rule.get("estimate_only") or rule.get("per_product") or rule.get("pct") is not None:
        return None
    if "free_from" in rule:
        return int(rule["free_from"])
    if rule.get("rest") == 0 and rule.get("tiers"):
        return int(rule["tiers"][-1][0])
    return None


def guest_note(store, price_nis, item=None):
    """What a guest buying ONE item should know about delivery, for the item pages: a dict with `kind` ('free',
    'fee' or 'checkout'), `fee` (shekels, for 'fee'), `free_from` (or None) and `foreign`. Unlike the concierge quote
    this never shows our own estimate as if it were the store's charge: an unknown charge is 'checkout'."""
    fee, exact = delivery_quote(store, price_nis, item)
    rule = _rule(store) or {}
    large = is_large(item, int(price_nis or 0)) and not rule.get("covers_large")
    # a store's free-delivery threshold is for parcels; furniture and big appliances have their own terms
    out = dict(kind="checkout", fee=None, free_from=None if large else free_from(store), foreign=is_foreign(store))
    if exact:
        out["kind"] = "free" if fee == 0 else "fee"
        out["fee"] = fee
    elif rule.get("per_product"):
        out["kind"] = "product"   # the store prints the charge on the product page itself
    return out


DEAR_FROM = 100   # shekels: below this a delivery charge is what people expect to pay


def out_of_proportion(fee, price_nis):
    """Is this charge a lot next to the price of what it brings?"""
    return bool(price_nis) and fee >= DEAR_FROM and fee * 2 >= int(price_nis)


def dear(store, price_nis, item=None):
    """The store's charge when it is out of proportion to a gift bought on its own (IKEA's 290 shekels for a 69 shekel
    scale), else 0. Only a published charge counts."""
    fee, exact = delivery_quote(store, price_nis, item)
    return fee if exact and out_of_proportion(fee, price_nis) else 0


def one_parcel(store, item, price_nis=None):
    """Would this gift come in the same delivery, for the same charge, as other things from its store?"""
    rule = _rule(store) or {}
    return bool((store or "").strip()) and not rule.get("per_product") and not (
        is_large(item, price_nis) and not rule.get("covers_large"))
