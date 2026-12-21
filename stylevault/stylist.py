"""Stylist agent: Ollama on localhost, validated strictly, with the rule engine as fallback."""
import json

import httpx

from . import rules
from .config import Settings
from .taxonomy import BOTTOMS, ETHNIC_OCCASIONS, LAYERS, OCCASIONS, ONE_PIECES, TOPS

SLOTS = list(rules.SLOT_KINDS)
SYSTEM_PROMPT = (
    "You are a personal stylist fluent in Indian and Western fashion (sarees, lehengas, kurtas, dupattas as well as "
    "jeans, dresses and blazers). Build 3 complete looks for the event using ONLY the item ids in the inventory. "
    "Never invent ids. Every look needs a full outfit: one one-piece (dress, gown, jumpsuit, co-ord set, anarkali, "
    "saree, lehenga), or one top plus one bottom. Respect the person's undertone, liked styles and avoid list. "
    "Answer with strict JSON only: {\"looks\": [{\"title\": str, \"outfit_ids\": [str], \"footwear_ids\": [str], "
    "\"jewellery_ids\": [str], \"makeup_ids\": [str], \"accessory_ids\": [str], \"makeup_look\": str, "
    "\"hair\": str, \"why\": str}]}. Looks must not share their main outfit piece. "
    "Dress to the target formality (1 casual, 3 smart, 5 very formal): at formality 1-2 use simple footwear "
    "(sneakers, flats, sandals) and at most two small jewellery pieces; at 4-5 use heels or juttis and a fuller "
    "jewellery set. Maang tikka, jhumkas and bangles only suit ethnic events such as sangeet, wedding, festival, "
    "pooja, mehendi. Never put sneakers with formal wear. In \"why\" mention only items you actually chose."
)


def ollama_available(settings: Settings) -> bool:
    try:
        resp = httpx.get(f"{settings.ollama_url}/api/tags", timeout=1.5)
        if resp.status_code != 200:
            return False
        names = {m.get("name", "") for m in resp.json().get("models", [])}
        return settings.llm_model in names or f"{settings.llm_model}:latest" in names
    except (httpx.HTTPError, ValueError):
        return False


def inventory_lines(items: list[dict]) -> str:
    rows = []
    for i in items:
        colours = "/".join(c["name"] for c in i["colours"][:2]) or "unknown"
        rows.append(f"{i['id']} | {i['kind']}/{i['category']} | {i['name']} | {colours} | {i['pattern']} | "
                    f"{','.join(i['occasions']) or '-'} | {i['formality']}")
    return "\n".join(rows)


def build_messages(items: list[dict], profile: dict, event: dict) -> list[dict]:
    user = (
        f"Inventory (id | kind/category | name | colours | pattern | occasions | formality):\n{inventory_lines(items)}\n\n"
        f"Profile: undertone={profile['undertone']}; likes={', '.join(profile['styles']) or '-'}; "
        f"avoids={', '.join(profile['avoid']) or '-'}; note={profile['note'] or '-'}\n"
        f"Event: {json.dumps(event)}\nTarget formality: {OCCASIONS.get(event.get('occasion', ''), 2)}"
    )
    return [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]


def ask_ollama(settings: Settings, messages: list[dict]) -> list[dict]:
    resp = httpx.post(
        f"{settings.ollama_url}/api/chat", timeout=settings.llm_timeout,
        json={"model": settings.llm_model, "messages": messages, "format": "json", "stream": False,
              "options": {"temperature": 0.4}},
    )
    resp.raise_for_status()
    looks = json.loads(resp.json()["message"]["content"]).get("looks", [])
    return [look for look in looks if isinstance(look, dict)]


def _clean_ids(raw: object, kind: str, by_id: dict[str, dict], avoid: list[str]) -> list[str]:
    ids = [i for i in raw if isinstance(i, str)] if isinstance(raw, list) else []
    kept: list[str] = []
    for item_id in ids:
        item = by_id.get(item_id)
        if item and item["kind"] == kind and item_id not in kept and not rules.is_avoided(item, avoid):
            kept.append(item_id)
    return kept


def _normalise_outfit(ids: list[str], by_id: dict[str, dict]) -> list[str] | None:
    """Keep one complete outfit (one-piece, or top + bottom) plus layers; None if impossible."""
    def of(group: set[str]) -> list[str]:
        return [i for i in ids if by_id[i]["category"] in group]

    one_pieces, tops, bottoms, layers = of(ONE_PIECES), of(TOPS), of(BOTTOMS), of(LAYERS)
    if one_pieces:
        core = one_pieces[:1] + (tops[:1] if by_id[one_pieces[0]]["category"] == "saree" else [])
    elif tops and bottoms:
        core = [tops[0], bottoms[0]]
    else:
        return None
    return core + layers[:2]


def _fit_jewellery(ids: list[str], by_id: dict[str, dict], ctx: rules.Context) -> list[str]:
    """Keep jewellery in proportion to the event: no maang tikka off ethnic occasions, at most two pieces when casual."""
    if ctx.occasion not in ETHNIC_OCCASIONS:
        ids = [i for i in ids if by_id[i]["category"] != "maang tikka"]
    return ids[:2] if ctx.target <= 2 else ids


def validate_look(raw: dict, items: list[dict], profile: dict, ctx: rules.Context) -> dict | None:
    by_id = {i["id"]: i for i in items}
    avoid = profile.get("avoid", [])
    slots = {slot: _clean_ids(raw.get(slot), kind, by_id, avoid) for slot, kind in rules.SLOT_KINDS.items()}
    outfit = _normalise_outfit(slots["outfit_ids"], by_id)
    if outfit is None:
        return None
    pieces = [by_id[i] for i in outfit]
    have = {p["category"] for p in pieces}
    if have & rules.DRESSABLE_WITH_DUPATTA and "dupatta" not in have:
        outfit += [e["id"] for e in rules.outfit_extras(pieces, ctx) if e["category"] == "dupatta"]
    if "saree" in have and not {"blouse"} & have:
        outfit += [e["id"] for e in rules.outfit_extras(pieces, ctx) if e["category"] == "blouse"]
    slots["outfit_ids"] = outfit
    slots["jewellery_ids"] = _fit_jewellery(slots["jewellery_ids"], by_id, ctx)
    fallback = rules.build_look([p for p in pieces if p["category"] not in LAYERS][:2], ctx)
    text = {key: str(raw.get(key) or "").strip() or fallback[key] for key in ("title", "makeup_look", "hair", "why")}
    return {**text, **slots}


def suggest(items: list[dict], profile: dict, event: dict, settings: Settings, use_llm: bool = True) -> dict:
    occasion = rules.infer_occasion(event.get("description", ""), event.get("occasion", ""))
    event = {**event, "occasion": occasion}
    ctx = rules.Context(items, profile, occasion, event.get("time_of_day", ""))
    by_id = {i["id"]: i for i in items}
    looks: list[dict] = []
    if use_llm and items:
        try:
            raw_looks = ask_ollama(settings, build_messages(rules.Context(items, profile, occasion).available(), profile, event))
            taken: set[str] = set()
            for raw in raw_looks:
                look = validate_look(raw, items, profile, ctx)
                main = rules.main_piece_ids(look, by_id) if look else set()
                if look and not main & taken:
                    looks.append(look)
                    taken |= main
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            looks = []
    source = "llm" if looks else "rules"
    if len(looks) < 3:
        taken = set().union(*(rules.main_piece_ids(look, by_id) for look in looks)) if looks else set()
        looks += rules.suggest_looks(items, profile, occasion, event.get("time_of_day", ""), 3 - len(looks), taken)
    return {"source": source, "looks": looks[:3], "event": event}
