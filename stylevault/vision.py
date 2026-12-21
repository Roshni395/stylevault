"""Lazy-loaded background removal (rembg) and zero-shot tagging (open_clip), with plain fallbacks."""
import importlib.util
import io
import os
from functools import lru_cache

from PIL import Image

from .taxonomy import CATEGORIES, OCCASIONS, PATTERNS

DEFAULT_CATEGORY = {"clothing": "top", "footwear": "flats", "jewellery": "earrings", "makeup": "lipstick", "accessory": "bag"}
MAX_SIDE = 1024


def _disabled() -> bool:
    return os.environ.get("STYLEVAULT_DISABLE_ML") == "1"


def ml_status() -> dict[str, bool]:
    if _disabled():
        return {"clip": False, "rembg": False}
    return {
        "clip": importlib.util.find_spec("open_clip") is not None and importlib.util.find_spec("torch") is not None,
        "rembg": importlib.util.find_spec("rembg") is not None,
    }


def resize_max_side(image: Image.Image, max_side: int = MAX_SIDE) -> Image.Image:
    image = image.copy()
    image.thumbnail((max_side, max_side), Image.LANCZOS)
    return image


@lru_cache(maxsize=1)
def _rembg_session():
    from rembg import new_session

    return new_session("u2net")


def remove_background(image: Image.Image) -> tuple[Image.Image, bool]:
    if not ml_status()["rembg"]:
        return image.convert("RGBA"), False
    from rembg import remove

    return remove(image.convert("RGBA"), session=_rembg_session()), True


@lru_cache(maxsize=1)
def _clip():
    import open_clip
    import torch

    model, _, preprocess = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
    model.eval()
    return model, preprocess, open_clip.get_tokenizer("ViT-B-32"), torch


def _rank(image: Image.Image, labels: list[str], template: str) -> list[tuple[str, float]]:
    model, preprocess, tokenizer, torch = _clip()
    with torch.no_grad():
        img = model.encode_image(preprocess(image.convert("RGB")).unsqueeze(0))
        txt = model.encode_text(tokenizer([template.format(label) for label in labels]))
        img, txt = img / img.norm(dim=-1, keepdim=True), txt / txt.norm(dim=-1, keepdim=True)
        probs = (100.0 * img @ txt.T).softmax(dim=-1)[0].tolist()
    return sorted(zip(labels, probs), key=lambda pair: -pair[1])


def _flatten(image: Image.Image) -> Image.Image:
    base = Image.new("RGB", image.size, (245, 245, 245))
    rgba = image.convert("RGBA")
    base.paste(rgba, mask=rgba.split()[3])
    return base


def tag_image(image: Image.Image, kind_hint: str | None) -> dict:
    """Return {category, pattern, occasions, tagged}. Falls back to defaults when CLIP is unavailable."""
    kind = kind_hint if kind_hint in CATEGORIES else None
    if not ml_status()["clip"]:
        category = DEFAULT_CATEGORY.get(kind or "clothing", "top")
        return {"kind": kind or "clothing", "category": category, "pattern": "solid", "occasions": [], "tagged": False}
    flat = _flatten(image)
    kinds = [kind] if kind else list(CATEGORIES)
    labels = [(k, c) for k in kinds for c in CATEGORIES[k]]
    ranked = _rank(flat, [c for _, c in labels], "a photo of a {}")
    category = ranked[0][0]
    kind_out = next(k for k, c in labels if c == category)
    pattern = _rank(flat, PATTERNS, "a photo of a {} pattern fabric")[0][0] if kind_out == "clothing" else "solid"
    occasions = [o for o, _ in _rank(flat, list(OCCASIONS), "an outfit suitable for a {}")[:2]]
    return {"kind": kind_out, "category": category, "pattern": pattern, "occasions": occasions, "tagged": True}


def to_png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()
