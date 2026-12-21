import getpass

import pytest

from stylevault import __main__ as entry
from stylevault.vault import Vault


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("STYLEVAULT_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv("STYLEVAULT_PASSPHRASE", raising=False)
    monkeypatch.setattr(entry.uvicorn, "run", lambda *a, **k: None)
    monkeypatch.setenv("STYLEVAULT_NO_BROWSER", "1")
    return tmp_path / "data"


def answers(monkeypatch, *values):
    queue = list(values)
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": queue.pop(0))


def test_first_run_asks_twice_and_creates_vault(data_dir, monkeypatch, capsys):
    answers(monkeypatch, "pw-one", "pw-one")
    assert entry.main() == 0
    assert (data_dir / "salt.bin").exists() and "running at http://127.0.0.1" in capsys.readouterr().out


def test_mismatched_confirmation_is_refused(data_dir, monkeypatch, capsys):
    answers(monkeypatch, "pw-one", "pw-two")
    assert entry.main() == 1
    assert "do not match" in capsys.readouterr().out
    assert not (data_dir / "salt.bin").exists()


def test_wrong_passphrase_gives_clean_message_not_traceback(data_dir, monkeypatch, capsys):
    Vault(data_dir, "right-one")
    answers(monkeypatch, "wrong-one")
    assert entry.main() == 1
    out = capsys.readouterr().out
    assert "Wrong passphrase" in out and "Traceback" not in out


def test_correct_passphrase_on_existing_vault(data_dir, monkeypatch):
    Vault(data_dir, "right-one")
    answers(monkeypatch, "right-one")
    assert entry.main() == 0


def test_empty_passphrase_rejected(data_dir, monkeypatch, capsys):
    answers(monkeypatch, "")
    assert entry.main() == 1 and "empty" in capsys.readouterr().out


def test_env_passphrase_warns(data_dir, monkeypatch, capsys):
    monkeypatch.setenv("STYLEVAULT_PASSPHRASE", "automation-pass")
    assert entry.main() == 0
    assert "WARNING" in capsys.readouterr().out
    monkeypatch.setenv("STYLEVAULT_PASSPHRASE", "other-pass")
    assert entry.main() == 1
