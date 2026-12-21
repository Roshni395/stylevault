import pytest
from PIL import Image

from stylevault.colors import dominant_colors
from stylevault.config import REPO_ROOT, DataDirError, ensure_outside_repo
from stylevault.vault import Vault, WrongPassphrase


def test_vault_round_trip(tmp_path):
    vault = Vault(tmp_path, "secret")
    vault.write("abc", b"image-bytes")
    assert vault.read("abc") == b"image-bytes"
    assert b"image-bytes" not in (tmp_path / "files" / "abc.enc").read_bytes()
    assert Vault(tmp_path, "secret").read("abc") == b"image-bytes"


def test_wrong_passphrase_rejected(tmp_path):
    Vault(tmp_path, "right")
    with pytest.raises(WrongPassphrase):
        Vault(tmp_path, "wrong")


def test_data_dir_inside_repo_refused():
    with pytest.raises(DataDirError):
        ensure_outside_repo(REPO_ROOT / "mydata")
    with pytest.raises(DataDirError):
        ensure_outside_repo(REPO_ROOT)


def test_data_dir_outside_repo_allowed(tmp_path):
    assert ensure_outside_repo(tmp_path) == tmp_path.resolve()


def test_solid_red_is_named_red():
    colors = dominant_colors(Image.new("RGB", (40, 40), (210, 40, 40)))
    assert colors[0]["name"] == "red"
    assert colors[0]["share"] == pytest.approx(1.0)


def test_status_and_taxonomy(client):
    status = client.get("/api/status").json()
    assert status["stylist_mode"] == "rules" and status["clip"] is False
    taxonomy = client.get("/api/taxonomy").json()
    assert "saree" in taxonomy["categories"]["clothing"]
    assert taxonomy["occasions"]["wedding"] == 5


def test_database_survives_parallel_requests(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from stylevault.db import Database

    db = Database(tmp_path / "t.db")
    item = db.add_item({"kind": "clothing", "category": "top", "name": "x", "colours": [], "pattern": "solid",
                        "occasions": [], "formality": 2, "season": "all-season", "shade": None, "notes": ""})
    with ThreadPoolExecutor(16) as pool:
        results = list(pool.map(lambda _: db.get_item(item["id"]) and len(db.list_items()), range(400)))
    assert set(results) == {1}
