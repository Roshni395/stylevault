import io

from factories import png_bytes
from PIL import Image


def test_board_is_valid_png_with_header_and_swatches(client):
    for kind, colour in [("clothing", (200, 30, 30)), ("clothing", (20, 20, 120)), ("footwear", (240, 240, 240)),
                         ("makeup", (170, 20, 60))]:
        client.post("/api/items", files=[("files", ("a.png", png_bytes(colour), "image/png"))], data={"kind": kind})
    items = client.get("/api/items").json()
    client.patch(f"/api/items/{items[3]['id']}", json={"category": "shirt"})
    client.patch(f"/api/items/{items[2]['id']}", json={"category": "jeans"})
    look = client.post("/api/stylist", json={"occasion": "casual"}).json()["looks"][0]
    res = client.get(f"/api/looks/{look['id']}/board.png")
    assert res.status_code == 200 and res.headers["content-type"] == "image/png"
    assert res.headers["cache-control"] == "no-store"
    image = Image.open(io.BytesIO(res.content))
    image.verify()
    assert image.size[0] == 1400 and image.size[1] > 400


def test_board_unknown_look(client):
    assert client.get("/api/looks/nope/board.png").status_code == 404
