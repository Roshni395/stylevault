"""Dominant-colour extraction (k-means in NumPy), colour naming and harmony scoring."""
import colorsys

import numpy as np
from PIL import Image

PALETTE: dict[str, str] = {
    "black": "#111111", "white": "#f5f5f5", "grey": "#808080", "beige": "#d9c7a7", "brown": "#6b4423",
    "red": "#d32f2f", "maroon": "#800000", "pink": "#f06292", "peach": "#ffb38a", "orange": "#f57c00",
    "mustard": "#d4a017", "yellow": "#fdd835", "olive": "#6b7a2a", "green": "#2e7d32", "teal": "#00897b",
    "sky blue": "#64b5f6", "blue": "#1976d2", "navy": "#1a2a5e", "purple": "#7b1fa2", "lavender": "#b39ddb",
    "gold": "#c9a227", "silver": "#c0c0c0",
}
NEUTRALS = {"black", "white", "grey", "beige", "brown", "navy", "gold", "silver"}

_PALETTE_RGB = {name: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype=float) for name, h in PALETTE.items()}


def rgb_to_hex(rgb: np.ndarray | tuple) -> str:
    r, g, b = (int(round(float(v))) for v in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def color_name(rgb: np.ndarray | tuple) -> str:
    point = np.asarray(rgb, dtype=float)
    return min(_PALETTE_RGB, key=lambda n: float(np.sum((_PALETTE_RGB[n] - point) ** 2)))


def _kmeans(points: np.ndarray, k: int, iterations: int = 12) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(0)
    centers = points[rng.choice(len(points), size=k, replace=False)].astype(float)
    labels = np.zeros(len(points), dtype=int)
    for _ in range(iterations):
        dist = ((points[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        labels = dist.argmin(axis=1)
        for i in range(k):
            members = points[labels == i]
            if len(members):
                centers[i] = members.mean(axis=0)
    return centers, labels


def dominant_colors(image: Image.Image, k: int = 3, mask_alpha: bool = True) -> list[dict]:
    """Return up to k colours as {hex, name, share}, largest first, using opaque pixels only."""
    rgba = image.convert("RGBA")
    rgba.thumbnail((128, 128))
    arr = np.asarray(rgba)
    pixels = arr[..., :3].reshape(-1, 3)
    if mask_alpha:
        pixels = pixels[arr[..., 3].reshape(-1) > 128]
    if len(pixels) == 0:
        return []
    k = max(1, min(k, len(np.unique(pixels, axis=0))))
    centers, labels = _kmeans(pixels.astype(float), k)
    counts = np.bincount(labels, minlength=k)
    merged: dict[str, dict] = {}
    for center, count in zip(centers, counts):
        if count == 0:
            continue
        name = color_name(center)
        share = count / len(pixels)
        if name in merged:
            merged[name]["share"] += share
        else:
            merged[name] = {"hex": rgb_to_hex(center), "name": name, "share": share}
    result = sorted(merged.values(), key=lambda c: -c["share"])
    for entry in result:
        entry["share"] = round(entry["share"], 3)
    return result


def _hue(hex_value: str) -> tuple[float, float, float]:
    r, g, b = (v / 255 for v in hex_to_rgb(hex_value))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    return h * 360, s, v


def harmony(a: dict, b: dict) -> float:
    """Score 0..1 for how well two colours work together."""
    if a["name"] in NEUTRALS or b["name"] in NEUTRALS:
        return 0.85
    ha, sa, _ = _hue(a["hex"])
    hb, sb, _ = _hue(b["hex"])
    if sa < 0.15 or sb < 0.15:
        return 0.85
    diff = abs(ha - hb)
    diff = min(diff, 360 - diff)
    if diff < 15:
        return 0.75
    if diff <= 45:
        return 0.9
    if 150 <= diff <= 210:
        return 0.9
    if 100 <= diff < 150:
        return 0.55
    return 0.35


def palette_harmony(first: list[dict], second: list[dict]) -> float:
    if not first or not second:
        return 0.6
    return harmony(first[0], second[0])
