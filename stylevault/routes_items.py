"""Wardrobe routes: upload with the tagging pipeline, list, edit, delete and fetch images."""
import io

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel

from . import vision
from .colors import dominant_colors
from .taxonomy import CATEGORIES, OCCASIONS, PATTERNS, SEASONS, category_kind, formality_of


class ItemPatch(BaseModel):
    kind: str | None = None
    category: str | None = None
    name: str | None = None
    colours: list[dict] | None = None
    pattern: str | None = None
    occasions: list[str] | None = None
    formality: int | None = None
    season: str | None = None
    shade: str | None = None
    notes: str | None = None


def auto_name(colours: list[dict], category: str) -> str:
    return f"{colours[0]['name'].title()} {category}" if colours else category.title()


def image_response(data: bytes) -> Response:
    return Response(data, media_type="image/png", headers={"Cache-Control": "no-store"})


def build_item_fields(image: Image.Image, kind_hint: str | None) -> tuple[dict, Image.Image, dict]:
    """Run the upload pipeline on a decoded image; returns (db fields, image to store, report)."""
    image = vision.resize_max_side(ImageOps.exif_transpose(image))
    makeup = kind_hint == "makeup"
    cutout, removed = (image.convert("RGBA"), False) if makeup else vision.remove_background(image)
    tags = vision.tag_image(cutout, kind_hint)
    kind, category = tags["kind"], tags["category"]
    if kind == "makeup":
        w, h = cutout.size
        centre = cutout.crop((w // 3, h // 3, 2 * w // 3, 2 * h // 3))
        colours = dominant_colors(centre, k=2, mask_alpha=False)
    else:
        colours = dominant_colors(cutout, k=3)
    fields = {
        "kind": kind, "category": category,
        "name": auto_name(colours, category),
        "colours": colours, "pattern": tags["pattern"], "occasions": tags["occasions"],
        "formality": formality_of(category), "season": "all-season",
        "shade": colours[0]["hex"] if kind == "makeup" and colours else None, "notes": "",
    }
    return fields, cutout, {"background_removed": removed, "auto_tagged": tags["tagged"]}


def register(app: FastAPI) -> None:
    db, vault = app.state.db, app.state.vault

    @app.post("/api/items")
    async def upload_items(files: list[UploadFile] = File(...), kind: str | None = Form(None)) -> dict:
        if kind and kind not in CATEGORIES:
            raise HTTPException(400, f"Unknown kind: {kind}")
        created, errors = [], []
        for upload in files:
            try:
                image = Image.open(io.BytesIO(await upload.read()))
                image.load()
            except (UnidentifiedImageError, OSError):
                errors.append(f"{upload.filename}: not a readable image")
                continue
            fields, stored, report = build_item_fields(image, kind)
            item = db.add_item(fields)
            vault.write(f"item-{item['id']}", vision.to_png(stored))
            created.append({**item, **report})
        return {"items": created, "errors": errors, "ml": vision.ml_status()}

    @app.get("/api/items")
    def list_items(kind: str | None = None) -> list[dict]:
        return db.list_items(kind)

    @app.get("/api/items/{item_id}")
    def get_item(item_id: str) -> dict:
        item = db.get_item(item_id)
        if not item:
            raise HTTPException(404, "Item not found")
        return item

    @app.patch("/api/items/{item_id}")
    def patch_item(item_id: str, patch: ItemPatch) -> dict:
        current = db.get_item(item_id)
        if not current:
            raise HTTPException(404, "Item not found")
        changes = patch.model_dump(exclude_none=True)
        kind, category = changes.get("kind", current["kind"]), changes.get("category", current["category"])
        if category_kind(category) != kind:
            raise HTTPException(400, f"{category} is not a {kind} category")
        if changes.get("pattern", "solid") not in PATTERNS or changes.get("season", "all-season") not in SEASONS:
            raise HTTPException(400, "Invalid pattern or season")
        if any(o not in OCCASIONS for o in changes.get("occasions", [])):
            raise HTTPException(400, "Unknown occasion")
        if not 1 <= changes.get("formality", 1) <= 5:
            raise HTTPException(400, "Formality must be 1 to 5")
        renamed_by_hand = "name" in changes or current["name"] != auto_name(current["colours"], current["category"])
        if not renamed_by_hand and category != current["category"]:
            changes["name"] = auto_name(changes.get("colours", current["colours"]), category)
        return db.update_item(item_id, changes)  # type: ignore[return-value]

    @app.delete("/api/items/{item_id}")
    def delete_item(item_id: str) -> dict:
        if not db.delete_item(item_id):
            raise HTTPException(404, "Item not found")
        vault.delete(f"item-{item_id}")
        return {"deleted": item_id}

    @app.get("/api/items/{item_id}/image")
    def item_image(item_id: str) -> Response:
        if not db.get_item(item_id):
            raise HTTPException(404, "Item not found")
        return image_response(vault.read(f"item-{item_id}"))
