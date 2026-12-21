"""Stylist and look routes."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from . import stylist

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
    db, settings = app.state.db, app.state.settings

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

    @app.post("/api/looks/{look_id}/worn")
    def mark_worn(look_id: str) -> dict:
        ids = look_item_ids(require_look(look_id))
        db.increment_worn(ids)
        return {"updated": len(ids)}
