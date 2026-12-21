"""Stylist agent: Ollama on localhost with a rule-based fallback."""
import httpx

from .config import Settings


def ollama_available(settings: Settings) -> bool:
    try:
        resp = httpx.get(f"{settings.ollama_url}/api/tags", timeout=1.5)
        if resp.status_code != 200:
            return False
        names = {m.get("name", "") for m in resp.json().get("models", [])}
        wanted = settings.llm_model
        return wanted in names or f"{wanted}:latest" in names
    except (httpx.HTTPError, ValueError):
        return False
