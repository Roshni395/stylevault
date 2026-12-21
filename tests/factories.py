"""Hand-built wardrobe data shared by the stylist tests."""
import io
import itertools

from stylevault.colors import PALETTE
from PIL import Image

from stylevault import rules
from stylevault.taxonomy import BOTTOMS, ONE_PIECES, TOPS, category_kind, formality_of

_ids = itertools.count(1)


def make(category: str, colour: str = "black", occasions: list[str] | None = None, worn: int = 0, **extra) -> dict:
    return {
        "id": f"i{next(_ids):03d}", "kind": category_kind(category), "category": category,
        "name": f"{colour.title()} {category}", "colours": [{"hex": PALETTE[colour], "name": colour, "share": 1.0}],
        "pattern": "solid", "occasions": occasions or [], "formality": formality_of(category), "season": "all-season",
        "shade": PALETTE[colour] if category_kind(category) == "makeup" else None, "notes": "", "times_worn": worn, **extra,
    }


def sample_inventory() -> list[dict]:
    return [
        make("saree", "maroon", ["wedding", "sangeet"]), make("lehenga", "pink", ["sangeet"]),
        make("anarkali", "teal", ["festival"]), make("kurta", "mustard"), make("palazzo", "white"),
        make("jeans", "navy"), make("t-shirt", "white"), make("blouse", "gold"), make("dupatta", "maroon"),
        make("dress", "black", ["party"]),
        make("heels", "gold"), make("juttis", "beige"), make("sneakers", "white"),
        make("jhumkas", "gold"), make("necklace", "gold"), make("bangles", "gold"), make("maang tikka", "gold"),
        make("studs", "silver"),
        make("lipstick", "maroon"), make("lipstick", "pink"), make("kajal", "black"), make("blush", "peach"),
        make("clutch", "gold"), make("bag", "brown"),
    ]


def profile(**overrides) -> dict:
    return {"undertone": "warm", "styles": [], "avoid": [], "note": "", **overrides}


def assert_complete(look: dict, by_id: dict[str, dict]) -> None:
    cats = [by_id[i]["category"] for i in look["outfit_ids"]]
    has_one_piece = any(c in ONE_PIECES for c in cats)
    assert has_one_piece or (any(c in TOPS for c in cats) and any(c in BOTTOMS for c in cats))
    for slot, kind in rules.SLOT_KINDS.items():
        assert all(by_id[i]["kind"] == kind for i in look[slot])
    assert look["why"] and look["hair"] and look["makeup_look"]


def png_bytes(color: tuple[int, int, int] = (200, 30, 30), size: tuple[int, int] = (120, 160)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()
