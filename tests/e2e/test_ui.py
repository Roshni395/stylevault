import httpx
import pytest
from e2e_helpers import SCREENSHOTS, sample_image, solid_png

pytestmark = pytest.mark.e2e

OPAQUE_PIXELS = """(selector) => {
  const c = document.querySelector(selector);
  const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
  let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 0) n++;
  return n;
}"""

CHANGED_BOX = """([a, b]) => new Promise((resolve) => {
  const load = (src) => new Promise((r) => { const i = new Image(); i.onload = () => r(i); i.src = src; });
  Promise.all([load(a), load(b)]).then(([x, y]) => {
    const w = x.width, h = x.height, grab = (img) => { const c = document.createElement('canvas'); c.width = w; c.height = h;
      const g = c.getContext('2d'); g.drawImage(img, 0, 0); return g.getImageData(0, 0, w, h).data; };
    const p = grab(x), q = grab(y); let x0 = w, y0 = h, x1 = 0, y1 = 0, n = 0;
    for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const k = (j * w + i) * 4;
      if (Math.abs(p[k] - q[k]) + Math.abs(p[k+1] - q[k+1]) + Math.abs(p[k+2] - q[k+2]) > 30) { n++; x0 = Math.min(x0, i); y0 = Math.min(y0, j); x1 = Math.max(x1, i); y1 = Math.max(y1, j); } }
    resolve({ w, h, x0, y0, x1, y1, n });
  });
})"""


def seed(base: str, tmp_path) -> None:
    """Fill the wardrobe through the API so tests do not depend on each other."""
    specs = [("clothing", "shirt", (0, 137, 123)), ("clothing", "jeans", (26, 42, 94)), ("footwear", "flats", (217, 199, 167)),
             ("jewellery", "earrings", (201, 162, 39)), ("jewellery", "necklace", (201, 162, 39)),
             ("makeup", "lipstick", (200, 20, 60)), ("makeup", "kajal", (20, 20, 20)), ("accessory", "bag", (110, 70, 40))]
    with httpx.Client(base_url=base, timeout=30) as client:
        if len(client.get("/api/items").json()) >= len(specs):
            return
        for kind, category, colour in specs:
            path = solid_png(tmp_path / f"{category}.png", colour)
            item = client.post("/api/items", files={"files": (path.name, path.read_bytes(), "image/png")}, data={"kind": kind}).json()["items"][0]
            client.patch(f"/api/items/{item['id']}", json={"category": category})


def test_upload_through_the_ui(page, tmp_path):
    files = [str(solid_png(tmp_path / f"u{i}.png", c)) for i, c in enumerate([(200, 30, 30), (30, 30, 200)])]
    page.select_option("#upload-kind", "clothing")
    page.set_input_files("#upload-files", files)
    page.wait_for_function("document.querySelectorAll('#grid .tile').length >= 2")
    assert "Added 2 item(s)" in page.inner_text("#upload-msg")
    assert "CLIP isn't installed" in page.inner_text("#upload-msg")
    page.screenshot(path=SCREENSHOTS / "wardrobe.png")


def test_stylist_renders_look_cards(page, server, tmp_path):
    seed(server, tmp_path)
    page.reload()
    page.wait_for_selector("body[data-ready]", state="attached", timeout=60_000)
    page.click('[data-tab="stylist"]')
    page.select_option("#event-form select[name=occasion]", "college")
    page.fill("#event-form textarea[name=description]", "college fest, daytime")
    page.click("#event-form button[type=submit]")
    page.wait_for_selector("#looks .look")
    card = page.locator("#looks .look").first
    assert card.locator("img").count() >= 3
    for label in ("Board", "Makeup preview", "Poses", "Mark worn"):
        assert card.get_by_role("button", name=label).count() == 1
    page.screenshot(path=SCREENSHOTS / "stylist.png")


def open_first_look(page, server, tmp_path):
    seed(server, tmp_path)
    page.reload()
    page.wait_for_selector("body[data-ready]", state="attached", timeout=60_000)
    page.click('[data-tab="stylist"]')
    page.select_option("#event-form select[name=occasion]", "party")
    page.click("#event-form button[type=submit]")
    page.wait_for_selector("#looks .look")
    return page.locator("#looks .look").first


def test_makeup_preview_detects_face_and_paints_lips(page, server, tmp_path):
    page.click('[data-tab="profile"]')
    page.set_input_files('input[data-photo="face"]', str(sample_image("face.jpg")))
    page.wait_for_selector("#photo-face[src]")
    card = open_first_look(page, server, tmp_path)
    card.get_by_role("button", name="Makeup preview").click()
    status = page.locator("#view-body p.note")
    page.wait_for_function("document.querySelector('#view-body p.note')?.textContent.includes('Toggle pieces') || "
                           "document.querySelector('#view-body p.note')?.textContent.includes('No face') || "
                           "document.querySelector('#view-body p.note')?.textContent.includes('Could not')", timeout=180_000)
    assert "Toggle pieces" in status.inner_text(), status.inner_text()

    boxes = page.locator("#view-body .toggles input[type=checkbox]")
    for i in range(boxes.count()):
        if boxes.nth(i).is_checked():
            boxes.nth(i).uncheck()
    bare = page.evaluate("document.querySelector('#preview-canvas').toDataURL()")
    page.locator("#view-body .toggles label", has_text="Lipstick").locator("input").check()
    lips = page.evaluate("document.querySelector('#preview-canvas').toDataURL()")
    assert bare != lips, "lipstick did not change the canvas"
    box = page.evaluate(CHANGED_BOX, [bare, lips])
    cx, cy = (box["x0"] + box["x1"]) / 2 / box["w"], (box["y0"] + box["y1"]) / 2 / box["h"]
    assert 0.3 < cx < 0.7 and 0.15 < cy < 0.5, f"lip overlay is off the lips: {box}"
    assert 0.05 < (box["x1"] - box["x0"]) / box["w"] < 0.25, f"lip overlay has an implausible width: {box}"
    assert box["n"] < 0.05 * box["w"] * box["h"], f"lip overlay too large: {box}"
    for i in range(boxes.count()):
        if boxes.nth(i).is_enabled():
            boxes.nth(i).check()
    page.screenshot(path=SCREENSHOTS / "makeup_preview.png")
    page.locator("#preview-canvas").screenshot(path=SCREENSHOTS / "makeup_canvas.png")


def test_pose_coach_runs_on_fake_camera(page, server, tmp_path):
    card = open_first_look(page, server, tmp_path)
    card.get_by_role("button", name="Poses").click()
    page.wait_for_selector(".pose-card")
    assert page.locator(".pose-card").count() == 5
    assert page.evaluate(OPAQUE_PIXELS, ".pose-card canvas") > 200
    page.get_by_role("button", name="Start camera").click()
    page.wait_for_function("/Match: \\d+%/.test(document.querySelector('.score')?.textContent || '')", timeout=180_000)
    page.wait_for_timeout(1500)
    hint = page.inner_text(".hint")
    assert hint and "Loading" not in hint and "Pick a pose" not in hint, hint
    assert page.evaluate(OPAQUE_PIXELS, "canvas.overlay") > 100, "no skeleton drawn"
    page.screenshot(path=SCREENSHOTS / "pose_coach.png")
