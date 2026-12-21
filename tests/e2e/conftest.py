"""Browser tests: start the real server in a subprocess and drive it with Chromium."""
import io
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest
from PIL import Image

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
ASSET_DIR = Path(tempfile.gettempdir()) / "stylevault-e2e-assets"
SAMPLES = {"face.jpg": "https://storage.googleapis.com/mediapipe-assets/portrait.jpg",
           "pose.jpg": "https://storage.googleapis.com/mediapipe-assets/pose.jpg"}
SCREENSHOTS = ASSET_DIR / "screenshots"
PASSPHRASE = "e2e-test-passphrase"


def sample_image(name: str) -> Path:
    """MediaPipe's public sample images, cached outside the repo and never committed."""
    path = ASSET_DIR / name
    if not path.exists():
        ASSET_DIR.mkdir(parents=True, exist_ok=True)
        try:
            urllib.request.urlretrieve(SAMPLES[name], path)
        except OSError:
            pytest.skip(f"cannot download MediaPipe sample {name}")
    return path


def make_fake_camera(source: Path, target: Path, seconds: int = 4, fps: int = 15) -> Path:
    """Write a .y4m video that repeats one image, for Chromium's fake camera."""
    import cv2

    frame = cv2.imread(str(source))
    frame = cv2.resize(frame, (640, 360))
    yuv = cv2.cvtColor(frame, cv2.COLOR_BGR2YUV_I420).tobytes()
    with open(target, "wb") as out:
        out.write(f"YUV4MPEG2 W640 H360 F{fps}:1 Ip A1:1 C420jpeg\n".encode())
        for _ in range(seconds * fps):
            out.write(b"FRAME\n" + yuv)
    return target


def solid_png(path: Path, colour: tuple[int, int, int], size: tuple[int, int] = (240, 320)) -> Path:
    Image.new("RGB", size, colour).save(path, "PNG")
    return path


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    port = free_port()
    env = {**os.environ, "STYLEVAULT_DATA_DIR": str(tmp_path_factory.mktemp("e2e-data")), "STYLEVAULT_PASSPHRASE": PASSPHRASE,
           "STYLEVAULT_PORT": str(port), "STYLEVAULT_NO_BROWSER": "1", "STYLEVAULT_DISABLE_ML": "1",
           "STYLEVAULT_OLLAMA_URL": "http://127.0.0.1:1"}
    proc = subprocess.Popen([sys.executable, "-m", "stylevault"], cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    base = f"http://127.0.0.1:{port}"
    for _ in range(60):
        try:
            urllib.request.urlopen(f"{base}/api/taxonomy", timeout=3)
            break
        except OSError:
            time.sleep(0.5)
    else:
        proc.kill()
        pytest.fail("server did not start: " + proc.stdout.read())
    yield base
    proc.terminate()


@pytest.fixture(scope="session")
def fake_camera() -> Path:
    pytest.importorskip("cv2")
    return make_fake_camera(sample_image("pose.jpg"), ASSET_DIR / "pose.y4m")


@pytest.fixture(scope="session")
def browser(fake_camera):
    with sync_playwright() as p:
        try:
            chromium = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                               f"--use-file-for-fake-video-capture={fake_camera}"])
        except Exception as exc:
            pytest.skip(f"Chromium is not installed: {exc}")
        yield chromium
        chromium.close()


@pytest.fixture
def page(browser, server):
    context = browser.new_context(permissions=["camera"], viewport={"width": 1280, "height": 1000})
    page = context.new_page()
    page.on("pageerror", lambda err: print("PAGE ERROR:", err))
    page.goto(server, wait_until="domcontentloaded")
    page.wait_for_selector("body[data-ready]", state="attached", timeout=60_000)
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    yield page
    context.close()
