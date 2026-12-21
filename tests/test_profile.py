from factories import png_bytes


def test_profile_defaults_and_update(client):
    assert client.get("/api/profile").json()["undertone"] == "neutral"
    res = client.put("/api/profile", json={"undertone": "warm", "styles": ["elegant"], "avoid": [" Yellow "], "note": "hi"})
    body = res.json()
    assert body["undertone"] == "warm" and body["avoid"] == ["yellow"] and body["has_face"] is False
    assert client.put("/api/profile", json={"undertone": "green"}).status_code == 400


def test_photos_encrypted_round_trip(client, settings):
    res = client.post("/api/profile/photo/face", files={"file": ("me.png", png_bytes(), "image/png")})
    assert res.status_code == 200
    got = client.get("/api/profile/photo/face")
    assert got.content[:4] == b"\x89PNG" and got.headers["cache-control"] == "no-store"
    assert (settings.data_dir / "files" / "profile-face.enc").read_bytes()[:4] != b"\x89PNG"
    assert client.get("/api/profile").json()["has_face"] is True
    assert client.get("/api/profile/photo/body").status_code == 404
    assert client.post("/api/profile/photo/hand", files={"file": ("x.png", png_bytes(), "image/png")}).status_code == 404
