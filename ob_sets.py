# -*- coding: utf-8 -*-
"""Gift sets (2026-12-25): a few catalog gifts that belong together, for a guest who doesn't know what to pick. We order the
whole set for one service fee (/sets, /sets/<slug>, /sets/<slug>/order in app.py).

Keep each set to ONE store: the store then charges one delivery. Look at that store's rule in ob_delivery.py first (IKEA
starts at 290 shekels, so it has none here). A gift that can't be ordered today drops out by itself, and a set with fewer
than MIN_GOODS left isn't shown. Leave out what depends on size or custom (sheets, a siddur's nusach). The slugs are
public addresses: don't rename one.
"""

MIN_GOODS = 3

SETS = [
    dict(slug="shabbos-table", occasions=("wedding", "home", "any"),
         name="The Shabbos table", name_he="שולחן השבת",
         line="Candlesticks, a challah board and cover, small cups for guests and a cup for washing.",
         line_he="פמוטים, קרש וכיסוי לחלה, כוסיות לאורחים ונטלה.",
         keys=("shabbos-candlesticks", "challah-board-knife", "challah-cover", "kiddush-cups-for-guests-6",
               "netilas-yadayim-cup-basin")),
    dict(slug="new-home", occasions=("home", "wedding", "any"),
         name="For a new home", name_he="לבית חדש",
         line="Mezuzah cases, a tzedakah box, a Havdalah set and bentchers for the table.",
         line_he="בתי מזוזה, קופת צדקה, סט הבדלה וברכונים לשולחן.",
         keys=("mezuzah-cases-set-of-5", "tzedakah-box-white-wood-gate-plaque-11x18cm", "havdalah-set", "bentchers-set-of-20")),
    dict(slug="baking", occasions=("any", "wedding", "home"),
         name="Baking for Shabbos", name_he="אופים לשבת",
         line="Bowls, measuring cups, and the pans for challah, cakes and kugel.",
         line_he="קערות, כוסות מדידה ותבניות לחלות, לעוגות ולקוגל.",
         keys=("mixing-bowls-set", "measuring-cups-spoons", "baking-pans-cookie-sheets", "loaf-kugel-pans",
               "glass-baking-dishes-pyrex-set")),
    dict(slug="first-kitchen", occasions=("chessed", "home"),
         name="A first kitchen", name_he="המטבח הראשון",
         line="What you reach for every day: boards for milchig and fleishig, knives, strainers, bowls and containers.",
         line_he="מה שצריך כל יום: קרשים לחלבי ולבשרי, סכינים, מסננות, קערות וקופסאות.",
         keys=("cutting-board-milchig-blue", "cutting-board-fleishig-red", "knife-set-with-block", "colander-strainers",
               "salad-bowl-set", "food-storage-container-set")),
    dict(slug="having-guests", occasions=("wedding",),
         name="Having guests", name_he="אירוח",
         line="A cheese board, a jug, dessert bowls and cloth napkins.",
         line_he="קרש גבינות, קנקן, קעריות לקינוח ומפיות בד.",
         keys=("cheese-board-fox-home-wood-3-knives-magnetic-stand", "water-jug-fox-home-kav-glass-1-5l-strainer-lid",
               "bowls-set-fox-home-connie-plate-5-bowls-glass", "cloth-napkins-fox-home-elena-4-white")),
    dict(slug="new-baby", occasions=("bris", "girl"),
         name="For a new baby", name_he="לתינוק או לתינוקת",
         line="Bodysuits, two big swaddles and a bath that folds flat.",
         line_he="בגדי גוף, שני חיתולי עיטוף גדולים ואמבטיה מתקפלת.",
         keys=("bodysuits-set-shilav-5-pack-cream", "swaddles-tiny-love-large-pair-boho",
               "baby-bath-foldable-silicone-blue-shilav")),
]
BY_SLUG = {s["slug"]: s for s in SETS}


def for_occasion(occ):
    """The sets that suit an occasion of /send, in order; all of them when `occ` is None."""
    return [s for s in SETS if occ is None or occ in s["occasions"]]
