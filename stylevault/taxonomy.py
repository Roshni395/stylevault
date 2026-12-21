"""Kinds, categories, formality levels, occasions and the slot sets the stylist works with."""

CATEGORIES: dict[str, dict[str, int]] = {
    "clothing": {
        "t-shirt": 1, "top": 2, "shirt": 3, "crop top": 2, "blouse": 3, "sweater": 2,
        "kurta": 3, "kurti": 2,
        "jeans": 1, "trousers": 3, "skirt": 2, "shorts": 1, "palazzo": 2, "leggings": 1, "salwar": 3,
        "dress": 3, "gown": 5, "jumpsuit": 3, "co-ord set": 3, "anarkali": 4, "saree": 5, "lehenga": 5,
        "dupatta": 3, "jacket": 2, "blazer": 4, "shrug": 2,
    },
    "footwear": {"sneakers": 1, "flats": 2, "sandals": 2, "juttis": 3, "kolhapuris": 2, "boots": 2, "heels": 4},
    "jewellery": {
        "earrings": 2, "studs": 1, "jhumkas": 4, "necklace": 3, "choker": 3, "bangles": 3,
        "bracelet": 2, "ring": 2, "maang tikka": 5, "nose pin": 2, "anklet": 2, "watch": 2,
    },
    "makeup": {
        "lipstick": 3, "lip tint": 1, "kajal": 2, "eyeliner": 3, "eyeshadow": 3, "mascara": 2,
        "blush": 2, "highlighter": 3, "foundation": 2, "compact": 2, "bindi": 3,
    },
    "accessory": {"bag": 2, "clutch": 4, "potli": 4, "sunglasses": 1, "belt": 2, "hair accessory": 3},
}

KINDS = list(CATEGORIES)

TOPS = {"t-shirt", "top", "shirt", "crop top", "blouse", "sweater", "kurta", "kurti"}
BOTTOMS = {"jeans", "trousers", "skirt", "shorts", "palazzo", "leggings", "salwar"}
ONE_PIECES = {"dress", "gown", "jumpsuit", "co-ord set", "anarkali", "saree", "lehenga"}
LAYERS = {"dupatta", "jacket", "blazer", "shrug"}
ETHNIC_CATEGORIES = {"kurta", "kurti", "palazzo", "salwar", "anarkali", "saree", "lehenga", "dupatta",
                     "juttis", "kolhapuris", "jhumkas", "maang tikka", "bindi", "potli"}

OCCASIONS: dict[str, int] = {
    "casual": 1, "college": 1, "travel": 1, "date": 3, "office": 3, "interview": 4, "party": 3,
    "festival": 3, "pooja": 3, "haldi": 2, "mehendi": 3, "sangeet": 4, "wedding": 5, "reception": 5,
}
ETHNIC_OCCASIONS = {"festival", "pooja", "haldi", "mehendi", "sangeet", "wedding"}
GRAND_OCCASIONS = {"sangeet", "wedding"}

PATTERNS = ["solid", "striped", "floral", "checked", "printed", "embroidered", "polka dot", "embellished"]
SEASONS = ["summer", "winter", "monsoon", "all-season"]
UNDERTONES = ["warm", "cool", "neutral"]
TIMES_OF_DAY = ["morning", "afternoon", "evening", "night"]


def category_kind(category: str) -> str | None:
    return next((kind for kind, cats in CATEGORIES.items() if category in cats), None)


def formality_of(category: str) -> int:
    kind = category_kind(category)
    return CATEGORIES[kind][category] if kind else 2


def is_ethnic(category: str) -> bool:
    return category in ETHNIC_CATEGORIES


def taxonomy_payload() -> dict:
    return {
        "categories": CATEGORIES, "occasions": OCCASIONS, "ethnic_occasions": sorted(ETHNIC_OCCASIONS),
        "patterns": PATTERNS, "seasons": SEASONS, "undertones": UNDERTONES, "times_of_day": TIMES_OF_DAY,
    }
