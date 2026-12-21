"""Browser tests: start the real server in a subprocess and drive it with Chromium."""
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

from e2e_helpers import ASSET_DIR, PASSPHRASE, REPO, SCREENSHOTS, make_fake_camera, sample_image  # noqa: E402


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
