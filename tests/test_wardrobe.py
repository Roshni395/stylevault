from factories import png_bytes


def upload(client, color=(200, 30, 30), kind="clothing", name="shirt.png"):
    return client.post("/api/items", files=[("files", (name, png_bytes(color), "image/png"))], data={"kind": kind})


def test_upload_without_ml(client):
    body = upload(client).json()
    assert body["errors"] == [] and body["ml"] == {"clip": False, "rembg": False}
    item = body["items"][0]
    assert item["kind"] == "clothing" and item["colours"][0]["name"] == "red"
    assert item["auto_tagged"] is False and item["background_removed"] is False


def test_multi_upload_and_list_filter(client):
    client.post("/api/items", files=[("files", ("a.png", png_bytes(), "image/png")),
                                     ("files", ("b.png", png_bytes((10, 10, 200)), "image/png"))],
                data={"kind": "footwear"})
    upload(client)
    assert len(client.get("/api/items").json()) == 3
    assert len(client.get("/api/items", params={"kind": "footwear"}).json()) == 2


def test_makeup_shade_from_centre(client):
    item = upload(client, (180, 20, 60), kind="makeup").json()["items"][0]
    assert item["kind"] == "makeup" and item["shade"].startswith("#")


def test_edit_item(client):
    item_id = upload(client).json()["items"][0]["id"]
    res = client.patch(f"/api/items/{item_id}", json={"category": "kurta", "name": "Red kurta", "occasions": ["festival"]})
    assert res.status_code == 200 and res.json()["category"] == "kurta"
    assert client.patch(f"/api/items/{item_id}", json={"category": "heels"}).status_code == 400


def test_category_change_renames_only_auto_names(client):
    item = upload(client).json()["items"][0]
    assert item["name"] == "Red top"
    assert client.patch(f"/api/items/{item['id']}", json={"category": "kurta"}).json()["name"] == "Red kurta"
    client.patch(f"/api/items/{item['id']}", json={"name": "Mum's kurta"})
    assert client.patch(f"/api/items/{item['id']}", json={"category": "shirt"}).json()["name"] == "Mum's kurta"


def test_delete_item(client):
    item_id = upload(client).json()["items"][0]["id"]
    assert client.delete(f"/api/items/{item_id}").status_code == 200
    assert client.get(f"/api/items/{item_id}").status_code == 404
    assert client.get(f"/api/items/{item_id}/image").status_code == 404


def test_image_round_trip_is_private(client, settings):
    item_id = upload(client).json()["items"][0]["id"]
    res = client.get(f"/api/items/{item_id}/image")
    assert res.status_code == 200 and res.headers["cache-control"] == "no-store"
    assert res.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert (settings.data_dir / "files" / f"item-{item_id}.enc").read_bytes()[:8] != b"\x89PNG\r\n\x1a\n"


def test_non_image_rejected(client):
    res = client.post("/api/items", files=[("files", ("x.png", b"not an image", "image/png"))])
    assert res.json()["items"] == [] and len(res.json()["errors"]) == 1
