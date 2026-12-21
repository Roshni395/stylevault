from factories import png_bytes

from stylevault.tryon import NullBackend


class FakeBackend:
    def available(self) -> bool:
        return True

    def render(self, person_png: bytes, garment_png: bytes, category: str) -> bytes:
        return png_bytes((1, 2, 3))


def make_look(client) -> str:
    for kind, colour in [("clothing", (200, 30, 30)), ("clothing", (20, 20, 120))]:
        client.post("/api/items", files=[("files", ("a.png", png_bytes(colour), "image/png"))], data={"kind": kind})
    items = client.get("/api/items").json()
    client.patch(f"/api/items/{items[1]['id']}", json={"category": "shirt"})
    client.patch(f"/api/items/{items[0]['id']}", json={"category": "jeans"})
    return client.post("/api/stylist", json={"occasion": "casual"}).json()["looks"][0]["id"]


def test_default_backend_returns_501_with_gpu_message(client):
    look_id = make_look(client)
    res = client.post(f"/api/looks/{look_id}/tryon")
    assert res.status_code == 501 and "NVIDIA GPU" in res.json()["detail"]
    assert client.get("/api/status").json()["tryon"] is False
    assert NullBackend().available() is False


def test_plugged_in_backend_is_used(client):
    look_id = make_look(client)
    client.app.state.tryon = FakeBackend()
    assert client.post(f"/api/looks/{look_id}/tryon").status_code == 400
    client.post("/api/profile/photo/body", files={"file": ("b.png", png_bytes(), "image/png")})
    res = client.post(f"/api/looks/{look_id}/tryon")
    assert res.status_code == 200 and res.content[:4] == b"\x89PNG"
