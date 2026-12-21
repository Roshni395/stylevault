"""Runs the real CLIP and rembg models. Skipped when the ML extras are not installed."""
import io
import sys
from pathlib import Path

import pytest
from factories import png_bytes
from PIL import Image

from stylevault import vision

pytestmark = pytest.mark.ml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


@pytest.fixture(autouse=True)
def require_extras(no_ml):
    if not all(vision.ml_status().values()):
        pytest.skip("ML extras (torch, open_clip, rembg) are not installed")


def sample_kurta() -> Image.Image:
    from make_sample_assets import kurta

    background = Image.new("RGBA", (400, 400), (235, 235, 235, 255))
    background.alpha_composite(kurta("#00897b"))
    return background


def test_background_is_removed():
    cutout, removed = vision.remove_background(sample_kurta())
    assert removed and cutout.mode == "RGBA"
    assert cutout.getpixel((5, 5))[3] < 60
    assert cutout.getpixel((200, 250))[3] > 200


def test_clip_tags_a_hinted_kurta():
    tags = vision.tag_image(sample_kurta(), "clothing")
    assert tags["tagged"] and tags["category"] == "kurta"
    assert len(tags["occasions"]) == 2 and tags["pattern"] in vision.PATTERNS


def test_clip_respects_the_kind_hint():
    tags = vision.tag_image(sample_kurta(), "footwear")
    assert tags["kind"] == "footwear"


def test_upload_runs_the_full_pipeline(client):
    buf = io.BytesIO()
    sample_kurta().convert("RGB").save(buf, "PNG")
    body = client.post("/api/items", files=[("files", ("k.png", buf.getvalue(), "image/png"))], data={"kind": "clothing"}).json()
    item = body["items"][0]
    assert body["ml"] == {"clip": True, "rembg": True}
    assert item["background_removed"] and item["auto_tagged"]
    assert item["category"] in {"kurta", "kurti", "dress", "top"}
    stored = Image.open(io.BytesIO(client.get(f"/api/items/{item['id']}/image").content))
    assert stored.mode == "RGBA" and stored.getpixel((5, 5))[3] < 60


def test_makeup_skips_background_removal(client):
    body = client.post("/api/items", files=[("files", ("l.png", png_bytes((170, 20, 60)), "image/png"))], data={"kind": "makeup"}).json()
    assert body["items"][0]["background_removed"] is False and body["items"][0]["shade"]
