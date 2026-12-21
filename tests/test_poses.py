from factories import png_bytes

from stylevault import poses


def test_library_size_and_template_validity():
    assert 12 <= len(poses.POSES) <= 15
    assert len({p.id for p in poses.POSES}) == len(poses.POSES)
    for pose in poses.POSES:
        assert set(pose.joints) <= set(poses.JOINT_NAMES)
        assert all(0 <= angle <= 180 for angle in pose.joints.values())
        assert pose.mode in {"match", "burst"} and set(pose.tips) == {"angle", "framing", "light"}
    assert poses.POSES_BY_ID["twirl"].mode == "burst" and not poses.POSES_BY_ID["twirl"].joints


def ids(categories, occasion=""):
    return [p.id for p in poses.suggest_poses(set(categories), occasion)]


def test_suggestions_follow_the_outfit():
    assert "pallu_hold" in ids({"saree", "heels"}, "wedding")
    assert "pallu_hold" not in ids({"jeans", "t-shirt"}, "casual")
    assert "jacket_over_shoulder" in ids({"blazer", "trousers"}, "office")
    assert "hair_tuck" in ids({"dress", "earrings"}) and "hair_tuck" not in ids({"dress"})
    assert "skirt_flare" in ids({"lehenga"}, "sangeet") and "twirl" in ids({"lehenga"}, "sangeet")
    assert len(ids({"jeans"})) == 5


def test_poses_route_and_captures(client):
    for kind, colour in [("clothing", (200, 30, 30)), ("clothing", (20, 20, 120))]:
        client.post("/api/items", files=[("files", ("a.png", png_bytes(colour), "image/png"))], data={"kind": kind})
    items = client.get("/api/items").json()
    client.patch(f"/api/items/{items[1]['id']}", json={"category": "shirt"})
    client.patch(f"/api/items/{items[0]['id']}", json={"category": "jeans"})
    look = client.post("/api/stylist", json={"occasion": "casual"}).json()["looks"][0]
    body = client.get(f"/api/looks/{look['id']}/poses").json()
    assert len(body["poses"]) == 5 and "template" in body["poses"][0]
    assert client.get("/api/looks/nope/poses").status_code == 404

    saved = client.post("/api/captures", files={"file": ("c.png", png_bytes(), "image/png")},
                        data={"look_id": look["id"], "pose_id": "hand_on_waist"}).json()
    assert client.get(f"/api/captures/{saved['id']}").headers["cache-control"] == "no-store"
    assert [c["id"] for c in client.get("/api/captures").json()] == [saved["id"]]
    assert client.get("/api/captures/missing").status_code == 404
