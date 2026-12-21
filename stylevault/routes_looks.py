"""Stylist and look routes."""
import io

from fastapi import FastAPI, HTTPException, Response
from PIL import Image
from pydantic import BaseModel

from . import board, stylist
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
