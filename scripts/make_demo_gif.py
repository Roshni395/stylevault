"""Records docs/assets/demo.gif by driving the real UI with synthetic sample items. No personal photos are used.

Run from the repo root:  .\\.venv\\Scripts\\python -m scripts.make_demo_gif   (needs requirements-dev.txt and Chromium)
"""
import io
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import httpx
from PIL import Image
from playwright.sync_api import sync_playwright

from .make_sample_assets import OUT, clutch, juttis, jhumka, kurta, palazzo

REPO = Path(__file__).resolve().parent.parent
ITEMS = [
    ("clothing", "kurta", "Teal kurta", kurta("#00897b")),
    ("clothing", "palazzo", "White palazzo", palazzo("#f1ede6")),
    ("clothing", "dupatta", "Maroon dupatta", palazzo("#800000")),
    ("footwear", "juttis", "Beige juttis", juttis("#d9c7a7")),
    ("jewellery", "jhumkas", "Gold jhumkas", jhumka("#c9a227")),
    ("accessory", "clutch", "Gold clutch", clutch("#c9a227")),
    ("makeup", "lipstick", "Berry lipstick", Image.new("RGB", (300, 300), "#a3283d")),
    ("makeup", "kajal", "Black kajal", Image.new("RGB", (300, 300), "#1c1714")),
]
FRAME_MS = 2200


def png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, "PNG")
    return buf.getvalue()


def start_server() -> tuple[subprocess.Popen, str]:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "STYLEVAULT_DATA_DIR": tempfile.mkdtemp(prefix="sv-demo-"), "STYLEVAULT_PASSPHRASE": "demo-only",
           "STYLEVAULT_PORT": str(port), "STYLEVAULT_NO_BROWSER": "1", "STYLEVAULT_DISABLE_ML": "1", "STYLEVAULT_OLLAMA_URL": "http://127.0.0.1:1"}
    proc = subprocess.Popen([sys.executable, "-m", "stylevault"], cwd=REPO, env=env, stdout=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{base}/api/taxonomy", timeout=3)
            return proc, base
        except OSError:
            time.sleep(0.5)
    proc.kill()
    raise RuntimeError("server did not start")


def seed(base: str) -> None:
    with httpx.Client(base_url=base, timeout=30) as client:
        for kind, category, name, image in ITEMS:
            item = client.post("/api/items", files={"files": (f"{category}.png", png(image), "image/png")}, data={"kind": kind}).json()["items"][0]
            client.patch(f"/api/items/{item['id']}", json={"category": category, "name": name, "occasions": ["sangeet", "festival"]})


def shot(page) -> Image.Image:
    return Image.open(io.BytesIO(page.screenshot())).convert("RGB")


def main() -> None:
    proc, base = start_server()
    frames: list[Image.Image] = []
    try:
        seed(base)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1100, "height": 720})
            page.goto(base, wait_until="domcontentloaded")
            page.wait_for_selector("body[data-ready]", state="attached", timeout=60_000)
            page.wait_for_selector("#grid .tile")
            page.wait_for_timeout(500)
            frames.append(shot(page))

            page.click('[data-tab="stylist"]')
            page.select_option("#event-form select[name=occasion]", "sangeet")
            page.fill("#event-form textarea[name=description]", "Friend's sangeet, evening, outdoors, want to look elegant")
            page.fill("#event-form input[name=vibe]", "elegant")
            frames.append(shot(page))
            page.click("#event-form button[type=submit]")
            page.wait_for_selector("#looks .look")
            page.wait_for_timeout(600)
            frames.append(shot(page))

            page.get_by_role("button", name="Board").first.click()
            page.wait_for_selector("#view-body img")
            page.wait_for_timeout(800)
            frames.append(shot(page))
            page.keyboard.press("Escape")

            page.get_by_role("button", name="Poses").first.click()
            page.wait_for_selector(".pose-card")
            page.wait_for_timeout(400)
            frames.append(shot(page))
            browser.close()
    finally:
        proc.terminate()

    OUT.mkdir(parents=True, exist_ok=True)
    scaled = [f.resize((900, round(900 * f.height / f.width)), Image.LANCZOS).quantize(128, dither=Image.Dither.NONE) for f in frames]
    scaled[0].save(OUT / "demo.gif", save_all=True, append_images=scaled[1:], duration=FRAME_MS, loop=0, optimize=True)
    print(f"Wrote {OUT / 'demo.gif'} ({(OUT / 'demo.gif').stat().st_size // 1024} KB, {len(frames)} frames)")


if __name__ == "__main__":
    main()
