import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from stylevault.app import create_app
from stylevault.config import Settings


@pytest.fixture(autouse=True)
def no_ml(request, monkeypatch):
    if request.node.get_closest_marker("ml"):
        monkeypatch.delenv("STYLEVAULT_DISABLE_ML", raising=False)
    else:
        monkeypatch.setenv("STYLEVAULT_DISABLE_ML", "1")


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(data_dir=tmp_path / "data", llm_model="test-model", ollama_url="http://127.0.0.1:1",
                    host="127.0.0.1", port=0, llm_timeout=1.0)


@pytest.fixture
def client(settings) -> TestClient:
    return TestClient(create_app(settings, "test-pass"))


def png_bytes(color: tuple[int, int, int] = (200, 30, 30), size: tuple[int, int] = (120, 160)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="PNG")
    return buf.getvalue()
