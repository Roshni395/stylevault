"""Helpers shared by the browser tests."""
import tempfile
import urllib.request
from pathlib import Path

import pytest
from PIL import Image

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
