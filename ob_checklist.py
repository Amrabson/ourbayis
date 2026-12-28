# -*- coding: utf-8 -*-
"""The public new-home checklist (/checklist): which product TYPES are listed, in which room section.

A line is either
  ("g", <option_group>)                       a comparison group of the catalog (name = cmp_name_<group>)
  ("h", <id>, (<seed_key>, ...), <search>)    a hand-written type for something the catalog has no group
                                              for; name = i18n key ckl_<id>; price range + registry item come
                                              from the listed seed_keys; the link is a /catalog search
  ("h", <id>, (<seed_key>, ...), <search>, ("collection", <slug>))   same, linking to a collection page
Line ids are language independent (the group slug, or "h-<id>"): they are the localStorage keys of the
ticks, so never rename one that has shipped. app.checklist_sections() turns this into page data.
"""

SECTION_ORDER = ("kitchen", "shabbos", "dining", "bedbath", "appliances", "furniture", "cleaning", "baby")
COLLAPSED = ("baby",)  # sections that start closed (the page opens them for print)

LINES = {
    "kitchen": [
        ("g", "pots-set"), ("g", "frying-pan"), ("g", "saucepan"), ("g", "roasting-pan"),
        ("g", "knife-block"), ("g", "cutting-board"),
        ("h", "mixing_bowls", ("mixing-bowls-set", "mixing-bowls-ikea-vispad-set-of-2-white"), "mixing bowls"),
        ("h", "baking_pans", ("baking-pans-cookie-sheets",), "baking pans"),
        ("h", "colander", ("colander-strainers",), "colander"),
        ("h", "spice_rack", ("spice-rack-with-spices",), "spice rack"),
        ("g", "food-containers-glass"),
    ],
    "shabbos": [
        ("g", "candlesticks"), ("g", "kiddush-cup"), ("g", "challah-board"), ("g", "challah-cover"),
        ("g", "havdalah-set"), ("g", "besamim"), ("g", "netilas-yadayim"),
        ("g", "platta"), ("g", "shabbos-urn"), ("g", "shabbos-timer"),
        ("h", "shabbos_lamp", ("shabbos-lamp",), "shabbos lamp"),
        ("h", "folding_table", ("folding-table-6-chairs-shabbos-guests",), "folding table"),
        ("g", "sukkah"),
        ("h", "pesach", ("pesach-dinnerware-arcosteel-english-rose-18",
                         "pesach-pots-set-wmf-comfort-line-4-pots-casserole"), "pesach", ("collection", "pesach-kitchen")),
    ],
    "dining": [
        ("g", "dinnerware-fleishig"), ("g", "dinnerware-milchig"), ("g", "cutlery"),
        ("h", "glassware", ("glassware-set",), "glassware"),
        ("h", "wine_glasses", ("wine-glasses-12", "wine-glasses-ikea-svalka-6", "wine-glasses-ikea-storsint-red-6"), "wine glasses"),
        ("h", "serving_platters", ("serving-platters-bowls", "glass-serving-bowls"), "serving"),
        ("h", "tablecloths", ("shabbos-tablecloths-2", "shabbos-tablecloth-embroidered-premium"), "tablecloth"),
        ("g", "teapot"),
    ],
    "bedbath": [
        ("g", "bed-frame"), ("g", "mattress"), ("g", "mattress-protector"), ("g", "sheet-set"),
        ("g", "duvet"), ("g", "pillow"), ("g", "towels"),
        ("h", "winter_blankets", ("winter-blankets",), "blankets"),
        ("h", "bath_mats", ("bath-mats-shower-caddy", "bath-mat-non-slip", "bath-mat-backmara-black-50x80",
                            "bath-mat-cotton-50x90-golf-nir"), "bath mat"),
        ("g", "shower-head"), ("g", "bathroom-cabinet"), ("g", "toilet-brush"), ("g", "guest-bed"),
    ],
    "appliances": [
        ("g", "fridge"), ("g", "oven"),
        ("h", "gas_hob", ("gas-hob-sauter-she7250ix-5-burner",), "gas hob"),
        ("g", "microwave"), ("g", "dishwasher"), ("g", "washing-machine"), ("g", "dryer"),
        ("g", "kettle"), ("g", "toaster"), ("g", "coffee-machine"), ("g", "blender"),
        ("g", "food-processor"), ("g", "fryer"), ("g", "vacuum"), ("g", "iron"), ("g", "air-conditioner"),
    ],
    "furniture": [
        ("g", "couch"), ("g", "coffee-table"), ("g", "dining-set"), ("g", "wardrobe"),
        ("g", "shoe-cabinet"), ("g", "bookcase"), ("g", "desk"), ("g", "area-rug"), ("g", "lamp"),
        ("h", "curtains", ("curtains-2-rooms", "blackout-curtains-majgull-grey-145x300"), "curtains"),
        ("h", "storage_boxes", ("storage-boxes-organizers", "storage-box-set-ikea-skubb-6-white"), "storage"),
        ("g", "smoke-detector"), ("g", "hand-tool-set"),
    ],
    "cleaning": [
        ("h", "sponja", ("sponja-set-squeegee-bucket-broom",), "sponja"),
        ("h", "mop_bucket", ("mop-bucket-set-vileda-ace",), "mop"),
        ("h", "broom_dustpan", ("silicone-broom-140cm-ace", "dustpan-brush-set-vileda-ace"), "broom"),
        ("g", "drying-rack"), ("g", "laundry-basket"), ("g", "ironing-board"), ("g", "pedal-bin"),
    ],
    "baby": [
        ("g", "baby-crib"),
        ("h", "cot_mattress", ("cot-mattress-ikea-krummelur",), "cot mattress"),
        ("h", "changing_table", ("changing-table-ikea-sniglar",), "changing table"),
        ("g", "stroller"),
        ("h", "car_seat", ("car-seat-infant-shilav-alpha-i-grey",), "car seat"),
        ("g", "high-chair"),
        ("h", "baby_bath", ("baby-bath-ikea-laettsam",), "baby bath"),
        ("h", "bottle_sterilizer", ("sterilizer-baby-brezza-electric-dryer-shilav",
                                    "bottle-warmer-nip-2in1-steriliser-shilav"), "bottle"),
    ],
}

START_CAP = 60  # most catalog ids /checklist/start carries into session['pending_add']


def line_id(spec):
    return spec[1] if spec[0] == "g" else "h-" + spec[1].replace("_", "-")
