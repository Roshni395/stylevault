"""Profile routes: preferences plus the encrypted body and face photos."""
import io

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel

from . import vision
from .routes_items import image_response
from .taxonomy import UNDERTONES

PHOTO_KINDS = {"body", "face"}


class ProfileUpdate(BaseModel):
    undertone: str | None = None
    styles: list[str] | None = None
    avoid: list[str] | None = None
    note: str | None = None


def register(app: FastAPI) -> None:
    db, vault = app.state.db, app.state.vault

    def with_photos(profile: dict) -> dict:
        return {**profile, "has_body": vault.exists("profile-body"), "has_face": vault.exists("profile-face")}

    @app.get("/api/profile")
    def get_profile() -> dict:
        return with_photos(db.get_profile())

    @app.put("/api/profile")
    def put_profile(update: ProfileUpdate) -> dict:
        values = update.model_dump(exclude_none=True)
        if values.get("undertone", "neutral") not in UNDERTONES:
            raise HTTPException(400, "Unknown undertone")
        if "avoid" in values:
            values["avoid"] = [a.strip().lower() for a in values["avoid"] if a.strip()]
        return with_photos(db.set_profile(values))

    @app.post("/api/profile/photo/{which}")
    async def upload_photo(which: str, file: UploadFile = File(...)) -> dict:
        if which not in PHOTO_KINDS:
            raise HTTPException(404, "Unknown photo slot")
        try:
            image = Image.open(io.BytesIO(await file.read()))
            image.load()
        except (UnidentifiedImageError, OSError):
            raise HTTPException(400, "Not a readable image")
        image = vision.resize_max_side(ImageOps.exif_transpose(image).convert("RGB"), 1280)
        vault.write(f"profile-{which}", vision.to_png(image))
        return {"saved": which}

    @app.get("/api/profile/photo/{which}")
    def get_photo(which: str) -> Response:
        if which not in PHOTO_KINDS or not vault.exists(f"profile-{which}"):
            raise HTTPException(404, "No photo")
        return image_response(vault.read(f"profile-{which}"))
