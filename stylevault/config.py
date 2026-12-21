"""Settings from environment variables, plus the guard that keeps data out of the repo."""
import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class DataDirError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    llm_model: str
    ollama_url: str
    host: str
    port: int
    llm_timeout: float


def default_data_dir() -> Path:
    override = os.environ.get("STYLEVAULT_DATA_DIR")
    return Path(override) if override else Path.home() / ".stylevault-data"


def ensure_outside_repo(path: Path, repo_root: Path = REPO_ROOT) -> Path:
    resolved = path.expanduser().resolve()
    root = repo_root.resolve()
    if resolved == root or root in resolved.parents:
        raise DataDirError(f"Data folder {resolved} is inside the repository {root}. Choose a folder outside it.")
    return resolved


def load_settings(data_dir: Path | None = None) -> Settings:
    return Settings(
        data_dir=ensure_outside_repo(data_dir or default_data_dir()),
        llm_model=os.environ.get("STYLEVAULT_LLM", "qwen2.5:7b"),
        ollama_url=os.environ.get("STYLEVAULT_OLLAMA_URL", "http://127.0.0.1:11434"),
        host=os.environ.get("STYLEVAULT_HOST", "127.0.0.1"),
        port=int(os.environ.get("STYLEVAULT_PORT", "8765")),
        llm_timeout=float(os.environ.get("STYLEVAULT_LLM_TIMEOUT", "120")),
    )
