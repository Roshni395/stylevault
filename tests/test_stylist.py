import itertools

import pytest

from stylevault import rules, stylist
from stylevault.colors import PALETTE
from stylevault.taxonomy import BOTTOMS, ONE_PIECES, TOPS, category_kind, formality_of

_ids = itertools.count(1)


def make(category: str, colour: str = "black", occasions: list[str] | None = None, worn: int = 0, **extra) -> dict:
    return {
        "id": f"i{next(_ids):03d}", "kind": category_kind(category), "category": category,
        "name": f"{colour.title()} {category}", "colours": [{"hex": PALETTE[colour], "name": colour, "share": 1.0}],
        "pattern": "solid", "occasions": occasions or [], "formality": formality_of(category), "season": "all-season",
        "shade": PALETTE[colour] if category_kind(category) == "makeup" else None, "notes": "", "times_worn": worn, **extra,
    }


@pytest.fixture
def inventory() -> list[dict]:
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


def assert_complete(look: dict, by_id: dict[str, dict]) -> None:
    cats = [by_id[i]["category"] for i in look["outfit_ids"]]
    has_one_piece = any(c in ONE_PIECES for c in cats)
    assert has_one_piece or (any(c in TOPS for c in cats) and any(c in BOTTOMS for c in cats))
    for slot, kind in rules.SLOT_KINDS.items():
        assert all(by_id[i]["kind"] == kind for i in look[slot])
    assert look["why"] and look["hair"] and look["makeup_look"]


def test_rules_return_complete_distinct_looks(inventory):
    by_id = {i["id"]: i for i in inventory}
    looks = rules.suggest_looks(inventory, stylist_profile(), "sangeet", "evening")
    assert len(looks) == 3
    mains = [rules.main_piece_ids(look, by_id) for look in looks]
    assert not mains[0] & mains[1] and not mains[0] & mains[2] and not mains[1] & mains[2]
    for look in looks:
        assert_complete(look, by_id)


def test_sangeet_prefers_ethnic_and_full_jewellery(inventory):
    by_id = {i["id"]: i for i in inventory}
    top = rules.suggest_looks(inventory, stylist_profile(), "sangeet", "evening")[0]
    assert any(by_id[i]["category"] in {"saree", "lehenga", "anarkali"} for i in top["outfit_ids"])
    jewellery = {by_id[i]["category"] for i in top["jewellery_ids"]}
    assert {"jhumkas", "bangles", "maang tikka"} <= jewellery


def test_casual_gets_single_jewellery_and_western(inventory):
    by_id = {i["id"]: i for i in inventory}
    look = rules.suggest_looks(inventory, stylist_profile(), "casual")[0]
    assert len(look["jewellery_ids"]) == 1
    assert not any(by_id[i]["category"] in {"saree", "lehenga"} for i in look["outfit_ids"])


def test_avoid_list_respected(inventory):
    looks = rules.suggest_looks(inventory, stylist_profile(avoid=["maroon", "saree"]), "wedding")
    by_id = {i["id"]: i for i in inventory}
    for look in looks:
        for slot in rules.SLOT_KINDS:
            assert all(by_id[i]["category"] != "saree" and by_id[i]["colours"][0]["name"] != "maroon" for i in look[slot])


def test_no_complete_outfit_gives_no_looks():
    assert rules.suggest_looks([make("heels"), make("jeans")], stylist_profile(), "casual") == []


def test_saree_gets_blouse_and_kurta_gets_dupatta(inventory):
    ctx = rules.Context(inventory, stylist_profile(), "wedding")
    saree = next(i for i in inventory if i["category"] == "saree")
    kurta = next(i for i in inventory if i["category"] == "kurta")
    palazzo = next(i for i in inventory if i["category"] == "palazzo")
    assert [e["category"] for e in rules.outfit_extras([saree], ctx)] == ["blouse"]
    assert [e["category"] for e in rules.outfit_extras([kurta, palazzo], ctx)] == ["dupatta"]


def test_validator_fixes_bad_ids(inventory):
    by_id = {i["id"]: i for i in inventory}
    saree = next(i for i in inventory if i["category"] == "saree")
    heels = next(i for i in inventory if i["category"] == "heels")
    lipstick = next(i for i in inventory if i["category"] == "lipstick")
    raw = {
        "title": "Evening glam", "outfit_ids": [saree["id"], "ghost-id", heels["id"]],
        "footwear_ids": [heels["id"], lipstick["id"], "nope"], "jewellery_ids": "not-a-list",
        "makeup_ids": [lipstick["id"]], "accessory_ids": [], "why": "",
    }
    ctx = rules.Context(inventory, stylist_profile(), "wedding")
    look = stylist.validate_look(raw, inventory, stylist_profile(), ctx)
    assert look["footwear_ids"] == [heels["id"]]
    assert look["jewellery_ids"] == [] and look["makeup_ids"] == [lipstick["id"]]
    assert look["outfit_ids"][0] == saree["id"] and by_id[look["outfit_ids"][1]]["category"] == "blouse"
    assert look["why"]
    assert look["title"] == "Evening glam"


def test_validator_rejects_incomplete_outfit(inventory):
    jeans = next(i for i in inventory if i["category"] == "jeans")
    ctx = rules.Context(inventory, stylist_profile(), "casual")
    assert stylist.validate_look({"outfit_ids": [jeans["id"]]}, inventory, stylist_profile(), ctx) is None


def test_llm_output_mixed_with_rules(inventory, monkeypatch, settings):
    saree = next(i for i in inventory if i["category"] == "saree")
    good = {"title": "Saree", "outfit_ids": [saree["id"]], "why": "classic", "hair": "bun", "makeup_look": "bold"}
    bad = {"outfit_ids": ["ghost"]}
    monkeypatch.setattr(stylist, "ask_ollama", lambda *_: [good, bad])
    result = stylist.suggest(inventory, stylist_profile(), {"occasion": "wedding"}, settings)
    assert result["source"] == "llm" and len(result["looks"]) == 3
    assert result["looks"][0]["title"] == "Saree"
    by_id = {i["id"]: i for i in inventory}
    for look in result["looks"]:
        assert_complete(look, by_id)


def test_unreachable_ollama_falls_back_to_rules(inventory, settings):
    result = stylist.suggest(inventory, stylist_profile(), {"occasion": "party"}, settings)
    assert result["source"] == "rules" and len(result["looks"]) == 3


def test_stylist_route_and_worn(client):
    from conftest import png_bytes

    for kind, colour in [("clothing", (200, 30, 30)), ("clothing", (20, 20, 120)), ("footwear", (240, 240, 240))]:
        client.post("/api/items", files=[("files", ("a.png", png_bytes(colour), "image/png"))], data={"kind": kind})
    items = client.get("/api/items").json()
    top, bottom = items[2], items[1]
    client.patch(f"/api/items/{top['id']}", json={"category": "shirt"})
    client.patch(f"/api/items/{bottom['id']}", json={"category": "jeans"})
    res = client.post("/api/stylist", json={"description": "college fest", "occasion": "college"}).json()
    assert res["source"] == "rules" and len(res["looks"]) == 1
    look = res["looks"][0]
    assert client.get(f"/api/looks/{look['id']}").json()["event"]["occasion"] == "college"
    assert client.post(f"/api/looks/{look['id']}/worn").json()["updated"] >= 2
    assert client.get(f"/api/items/{top['id']}").json()["times_worn"] == 1


def test_stylist_needs_items(client):
    assert client.post("/api/stylist", json={"description": "x"}).status_code == 400


def stylist_profile(**overrides) -> dict:
    return {"undertone": "warm", "styles": [], "avoid": [], "note": "", **overrides}
