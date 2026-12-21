"""Rule-based stylist: scores outfits and fills in footwear, jewellery, makeup and accessories."""
from dataclasses import dataclass, field
from itertools import product

from .colors import color_name, harmony, hex_to_rgb
from .taxonomy import (BOTTOMS, CATEGORIES, ETHNIC_OCCASIONS, GRAND_OCCASIONS, LAYERS, OCCASIONS, ONE_PIECES, TOPS,
                       is_ethnic)

SLOT_KINDS = {
    "outfit_ids": "clothing", "footwear_ids": "footwear", "jewellery_ids": "jewellery",
    "makeup_ids": "makeup", "accessory_ids": "accessory",
}
DRESSABLE_WITH_DUPATTA = {"kurta", "kurti", "anarkali", "salwar", "lehenga"}
WARM_HUES = {"red", "maroon", "orange", "peach", "mustard", "gold", "brown", "pink"}


@dataclass
class Context:
    items: list[dict]
    profile: dict
    occasion: str
    time_of_day: str = ""
    used: set[str] = field(default_factory=set)

    @property
    def target(self) -> int:
        return OCCASIONS.get(self.occasion, 2)

    @property
    def ethnic_occasion(self) -> bool:
        return self.occasion in ETHNIC_OCCASIONS

    def by_category(self, kind: str, categories: set[str] | list[str]) -> list[dict]:
        return [i for i in self.available() if i["kind"] == kind and i["category"] in categories]

    def available(self) -> list[dict]:
        return [i for i in self.items if not is_avoided(i, self.profile.get("avoid", []))]


def infer_occasion(description: str, occasion: str) -> str:
    if occasion in OCCASIONS:
        return occasion
    text = description.lower()
    return next((o for o in OCCASIONS if o in text), "casual")


def is_avoided(item: dict, avoid: list[str]) -> bool:
    terms = {a.lower() for a in avoid}
    if not terms:
        return False
    names = {c["name"] for c in item["colours"]}
    return item["category"] in terms or bool(names & terms) or any(t in item["name"].lower() for t in terms)


def primary_color(item: dict) -> dict | None:
    if item["kind"] == "makeup" and item.get("shade"):
        return {"hex": item["shade"], "name": color_name(hex_to_rgb(item["shade"])), "share": 1.0}
    return item["colours"][0] if item["colours"] else None


def pair_harmony(a: dict, b: dict) -> float:
    ca, cb = primary_color(a), primary_color(b)
    return harmony(ca, cb) if ca and cb else 0.6


def ethnic_fit(item: dict, ctx: Context) -> float:
    ethnic = is_ethnic(item["category"])
    if ctx.ethnic_occasion:
        return 1.0 if ethnic else 0.35
    return 0.55 if ethnic else 1.0


def piece_score(item: dict, ctx: Context) -> float:
    occ = 1.0 if ctx.occasion in item["occasions"] else (0.5 if not item["occasions"] else 0.0)
    form = 1 - abs(item["formality"] - ctx.target) / 4
    return 0.35 * occ + 0.4 * form + 0.25 * ethnic_fit(item, ctx)


def worn_penalty(items: list[dict]) -> float:
    return min(0.15, 0.03 * sum(i["times_worn"] for i in items) / len(items))


def outfit_score(pieces: list[dict], ctx: Context) -> float:
    base = sum(piece_score(p, ctx) for p in pieces) / len(pieces)
    mix = pair_harmony(pieces[0], pieces[1]) if len(pieces) == 2 else 0.85
    score = 0.8 * base + 0.2 * mix - worn_penalty(pieces)
    if len(pieces) == 2 and pieces[0]["category"] in {"kurta", "kurti"} and pieces[1]["category"] in {"skirt", "shorts"}:
        score -= 0.15
    return score


def candidate_outfits(ctx: Context) -> list[tuple[float, list[dict]]]:
    singles = [[p] for p in ctx.by_category("clothing", ONE_PIECES)]
    pairs = [list(p) for p in product(ctx.by_category("clothing", TOPS), ctx.by_category("clothing", BOTTOMS))]
    scored = [(outfit_score(o, ctx), o) for o in singles + pairs]
    return sorted(scored, key=lambda s: -s[0])


def best(candidates: list[dict], ctx: Context, anchor: dict, prefer: dict[str, float] | None = None) -> dict | None:
    """Pick the candidate that fits the formality and colour of the anchor piece, favouring unused items."""
    if not candidates:
        return None

    def score(item: dict) -> float:
        value = 0.5 * (1 - abs(item["formality"] - ctx.target) / 4) + 0.3 * pair_harmony(anchor, item)
        value += 0.2 * ethnic_fit(item, ctx) - worn_penalty([item])
        value += (prefer or {}).get(item["category"], 0.0)
        return value - (0.15 if item["id"] in ctx.used else 0.0)

    return max(candidates, key=score)


def outfit_extras(pieces: list[dict], ctx: Context) -> list[dict]:
    categories = {p["category"] for p in pieces}
    if categories & DRESSABLE_WITH_DUPATTA:
        dupatta = best(ctx.by_category("clothing", {"dupatta"}), ctx, pieces[0])
        return [dupatta] if dupatta else []
    if "saree" in categories:
        blouse = best(ctx.by_category("clothing", {"blouse"}), ctx, pieces[0])
        return [blouse] if blouse else []
    return []


def pick_jewellery(main: dict, ethnic: bool, ctx: Context) -> list[dict]:
    def pool(cats: list[str]) -> list[dict]:
        return ctx.by_category("jewellery", cats)

    chosen: list[dict] = []
    if ctx.target <= 2:
        for cats in (["studs", "earrings"], ["watch", "bracelet", "necklace"]):
            pick = best(pool(cats), ctx, main)
            if pick:
                return [pick]
        return []
    ears = ["jhumkas", "earrings", "studs"] if ethnic else ["earrings", "studs", "jhumkas"]
    ear_pick = next((best(pool([c]), ctx, main) for c in ears if pool([c])), None)
    neck_pick = best(pool(["necklace", "choker"]), ctx, main)
    chosen += [p for p in (ear_pick, neck_pick) if p]
    if ctx.occasion in GRAND_OCCASIONS:
        for cat in ("jhumkas", "bangles", "maang tikka"):
            pick = best(pool([cat]), ctx, main)
            if pick and pick not in chosen:
                chosen.append(pick)
    return chosen


def pick_makeup(main: dict, ethnic: bool, ctx: Context) -> list[dict]:
    warm = ctx.profile.get("undertone") == "warm"
    cool = ctx.profile.get("undertone") == "cool"

    def lip_score(item: dict) -> float:
        colour = primary_color(item)
        value = pair_harmony(main, item) + 0.3 * (1 - abs(item["formality"] - ctx.target) / 4)
        if colour and warm and colour["name"] in WARM_HUES:
            value += 0.15
        if colour and cool and colour["name"] not in WARM_HUES:
            value += 0.15
        return value

    lips = ctx.by_category("makeup", {"lipstick", "lip tint"})
    chosen = [max(lips, key=lip_score)] if lips else []
    eyes = ["kajal", "eyeliner"] if ethnic else ["eyeliner", "kajal"]
    for category in eyes:
        pool = ctx.by_category("makeup", {category})
        if pool:
            chosen.append(pool[0])
            break
    for category in ("blush", "bindi") if ethnic else ("blush",):
        pool = ctx.by_category("makeup", {category})
        if pool:
            chosen.append(pool[0])
    return chosen


def pick_accessory(main: dict, ethnic: bool, ctx: Context) -> list[dict]:
    prefer = {"clutch": 0.2, "potli": 0.25 if ethnic else 0.0} if ctx.target >= 4 else {"bag": 0.1}
    pick = best(ctx.by_category("accessory", {"bag", "clutch", "potli"}), ctx, main, prefer)
    return [pick] if pick else []


def hair_text(pieces: list[dict], ctx: Context, has_earrings: bool) -> str:
    ethnic = any(is_ethnic(p["category"]) for p in pieces)
    if ctx.target >= 4:
        base = "Soft curls or a neat low bun with a gajra" if ethnic else "Sleek waves or a polished low ponytail"
    elif ctx.target == 3:
        base = "A braid or half-up style with loose waves" if ethnic else "Loose waves or a high ponytail"
    else:
        base = "A relaxed ponytail or messy bun"
    return base + (", tucked behind one ear to show your earrings." if has_earrings else ".")


def makeup_text(lip: dict | None, ctx: Context) -> str:
    shade = f" with a {primary_color(lip)['name']} lip" if lip and primary_color(lip) else ""
    if ctx.target >= 4 or ctx.time_of_day in {"evening", "night"}:
        return f"Defined eyes with a small wing, rosy blush and a touch of highlighter{shade}."
    if ctx.target == 3:
        return f"Polished base, kajal or liner and soft blush{shade}."
    return f"Fresh, light base with mascara and a soft tint{shade}."


def why_text(pieces: list[dict], extras: dict[str, list[dict]], ctx: Context) -> str:
    names = " + ".join(p["name"] for p in pieces)
    gap = abs(round(sum(p["formality"] for p in pieces) / len(pieces)) - ctx.target)
    fit = "matches the formality" if gap == 0 else "is close to the formality"
    parts = [f"{names} {fit} of a {ctx.occasion}."]
    if len(pieces) == 2 and (value := pair_harmony(pieces[0], pieces[1])) >= 0.85:
        parts.append("The two colours work together easily.")
    elif len(pieces) == 2 and value >= 0.55:
        parts.append("The colours contrast without clashing.")
    if extras["footwear_ids"]:
        parts.append(f"{extras['footwear_ids'][0]['name']} keeps the look at the right dress level.")
    if extras["jewellery_ids"]:
        parts.append("Jewellery: " + ", ".join(j["name"] for j in extras["jewellery_ids"]) + ".")
    return " ".join(parts)


def build_look(pieces: list[dict], ctx: Context) -> dict:
    main = pieces[0]
    ethnic = any(is_ethnic(p["category"]) for p in pieces)
    outfit = pieces + outfit_extras(pieces, ctx)
    extras = {
        "footwear_ids": [f] if (f := best(ctx.by_category("footwear", CATEGORIES["footwear"]), ctx, main)) else [],
        "jewellery_ids": pick_jewellery(main, ethnic, ctx),
        "makeup_ids": pick_makeup(main, ethnic, ctx),
        "accessory_ids": pick_accessory(main, ethnic, ctx),
    }
    lip = next((m for m in extras["makeup_ids"] if m["category"] in {"lipstick", "lip tint"}), None)
    has_earrings = any(j["category"] in {"earrings", "jhumkas", "studs"} for j in extras["jewellery_ids"])
    ctx.used.update(i["id"] for group in extras.values() for i in group)
    colour = primary_color(main)
    return {
        "title": f"{colour['name'].title() + ' ' if colour else ''}{main['category']} look",
        "outfit_ids": [i["id"] for i in outfit],
        **{slot: [i["id"] for i in extras[slot]] for slot in extras},
        "makeup_look": makeup_text(lip, ctx), "hair": hair_text(pieces, ctx, has_earrings),
        "why": why_text(pieces, extras, ctx),
    }


def suggest_looks(items: list[dict], profile: dict, occasion: str, time_of_day: str = "",
                  count: int = 3, exclude_main: set[str] | None = None) -> list[dict]:
    ctx = Context(items, profile, occasion, time_of_day)
    taken: set[str] = set(exclude_main or ())
    looks: list[dict] = []
    for _, pieces in candidate_outfits(ctx):
        if len(looks) == count:
            break
        ids = {p["id"] for p in pieces}
        if ids & taken:
            continue
        taken |= ids
        looks.append(build_look(pieces, ctx))
    return looks


def main_piece_ids(look: dict, by_id: dict[str, dict]) -> set[str]:
    pieces = [by_id[i] for i in look["outfit_ids"] if by_id[i]["category"] not in LAYERS]
    if any(p["category"] == "saree" for p in pieces):
        pieces = [p for p in pieces if p["category"] != "blouse"]
    return {p["id"] for p in pieces}
