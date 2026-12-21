"""Stylist and look routes."""
import io

from fastapi import FastAPI, File, Form, HTTPException, Response, UploadFile
from PIL import Image
from pydantic import BaseModel

from . import board, poses, stylist, tryon
from .routes_items import image_response

ID_FIELDS = ("outfit_ids", "footwear_ids", "jewellery_ids", "makeup_ids", "accessory_ids")


class EventIn(BaseModel):
    description: str = ""
    occasion: str = ""
    time_of_day: str = ""
    setting: str = ""
    weather: str = ""
    vibe: str = ""


def look_item_ids(look: dict) -> list[str]:
    return [i for field in ID_FIELDS for i in look[field]]


def register(app: FastAPI) -> None:
    db, vault, settings = app.state.db, app.state.vault, app.state.settings

    def require_look(look_id: str) -> dict:
        look = db.get_look(look_id)
        if not look:
            raise HTTPException(404, "Look not found")
        return look

    @app.post("/api/stylist")
    def stylist_route(event: EventIn) -> dict:
        items = db.list_items()
        if not items:
            raise HTTPException(400, "Add some items to your wardrobe first.")
        result = stylist.suggest(items, db.get_profile(), event.model_dump(), settings)
        looks = db.save_looks(result["looks"], result["event"])
        message = "" if looks else "I couldn't build a complete outfit. You need a one-piece or a top and a bottom."
        return {"source": result["source"], "looks": looks, "message": message}

    @app.get("/api/looks/{look_id}")
    def get_look(look_id: str) -> dict:
        return require_look(look_id)

    @app.get("/api/looks/{look_id}/board.png")
    def board_png(look_id: str) -> Response:
        look = require_look(look_id)
        tiles, swatches = [], []
        for field in ID_FIELDS:
            for item_id in look[field]:
                item = db.get_item(item_id)
                if not item:
                    continue
                if item["kind"] == "makeup":
                    swatches += [s for s in [board.swatch_for(item)] if s]
                else:
                    tiles.append((item["name"], Image.open(io.BytesIO(vault.read(f"item-{item_id}")))))
        event = look["event"]
        subtitle = " · ".join(v for v in (event.get("occasion"), event.get("time_of_day"), event.get("setting")) if v)
        image = board.build_board(look["title"], subtitle or event.get("description", ""), tiles, swatches)
        buf = io.BytesIO()
        image.save(buf, format="PNG")
        return image_response(buf.getvalue())

    @app.post("/api/looks/{look_id}/worn")
    def mark_worn(look_id: str) -> dict:
        ids = look_item_ids(require_look(look_id))
        db.increment_worn(ids)
        return {"updated": len(ids)}

    @app.get("/api/looks/{look_id}/poses")
    def look_poses(look_id: str) -> dict:
        look = require_look(look_id)
        items = [i for i in map(db.get_item, look_item_ids(look)) if i]
        categories = {i["category"] for i in items}
        suggested = poses.suggest_poses(categories, look["event"].get("occasion", ""))
        return {"poses": [p.payload() for p in suggested]}

    @app.post("/api/looks/{look_id}/tryon")
    def try_on(look_id: str) -> Response:
        look = require_look(look_id)
        backend = app.state.tryon
        if not backend.available():
            raise HTTPException(501, tryon.UNAVAILABLE_MESSAGE)
        if not vault.exists("profile-body"):
            raise HTTPException(400, "Upload a full-body photo in the Profile tab first.")
        garment = next((i for i in map(db.get_item, look["outfit_ids"]) if i), None)
        if not garment:
            raise HTTPException(404, "This look has no outfit items left.")
        result = backend.render(vault.read("profile-body"), vault.read(f"item-{garment['id']}"), garment["category"])
        return image_response(result)

    @app.post("/api/captures")
    async def save_capture(file: UploadFile = File(...), look_id: str | None = Form(None),
                           pose_id: str | None = Form(None)) -> dict:
        try:
            image = Image.open(io.BytesIO(await file.read()))
            image.load()
        except (OSError, ValueError):
            raise HTTPException(400, "Not a readable image")
        buf = io.BytesIO()
        image.convert("RGB").save(buf, format="PNG")
        capture = db.add_capture(look_id, pose_id)
        vault.write(f"capture-{capture['id']}", buf.getvalue())
        return capture

    @app.get("/api/captures")
    def list_captures() -> list[dict]:
        return db.list_captures()

    @app.get("/api/captures/{capture_id}")
    def get_capture(capture_id: str) -> Response:
        if not db.has_capture(capture_id):
            raise HTTPException(404, "Capture not found")
        return image_response(vault.read(f"capture-{capture_id}"))
