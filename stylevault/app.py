"""FastAPI app factory and routes."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import routes_items, routes_looks, routes_profile, stylist, vision
from .config import Settings
from .db import Database
from .taxonomy import taxonomy_payload
from .tryon import NullBackend
from .vault import Vault

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def create_app(settings: Settings, passphrase: str) -> FastAPI:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    vault = Vault(settings.data_dir, passphrase)
    db = Database(settings.data_dir / "stylevault.db")
    app = FastAPI(title="StyleVault", docs_url=None, redoc_url=None)
    app.state.settings, app.state.vault, app.state.db = settings, vault, db
    app.state.tryon = NullBackend()

    @app.get("/api/status")
    def status() -> dict:
        ml = vision.ml_status()
        llm = stylist.ollama_available(settings)
        return {
            "clip": ml["clip"], "rembg": ml["rembg"], "llm": llm, "llm_model": settings.llm_model,
            "tryon": app.state.tryon.available(),
            "stylist_mode": "llm" if llm else "rules",
        }

    @app.get("/api/taxonomy")
    def taxonomy() -> dict:
        return taxonomy_payload()

    routes_items.register(app)
    routes_profile.register(app)
    routes_looks.register(app)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html", headers={"Cache-Control": "no-store"})

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
