"""Encrypted file storage: Fernet with a key derived from a passphrase via scrypt."""
import base64
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

SALT_FILE = "salt.bin"
CHECK_FILE = "check.token"
CHECK_PLAINTEXT = b"stylevault-ok"


class WrongPassphrase(Exception):
    pass


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    raw = Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(passphrase.encode())
    return base64.urlsafe_b64encode(raw)


class Vault:
    def __init__(self, root: Path, passphrase: str) -> None:
        self.root = root
        self.files = root / "files"
        self.files.mkdir(parents=True, exist_ok=True)
        salt_path, check_path = root / SALT_FILE, root / CHECK_FILE
        if salt_path.exists():
            salt = salt_path.read_bytes()
        else:
            salt = os.urandom(16)
            salt_path.write_bytes(salt)
        self._fernet = Fernet(_derive_key(passphrase, salt))
        if check_path.exists():
            try:
                ok = self._fernet.decrypt(check_path.read_bytes()) == CHECK_PLAINTEXT
            except InvalidToken:
                ok = False
            if not ok:
                raise WrongPassphrase("Wrong passphrase for this data folder.")
        else:
            check_path.write_bytes(self._fernet.encrypt(CHECK_PLAINTEXT))

    def _path(self, name: str) -> Path:
        if not name or "/" in name or "\\" in name or name.startswith("."):
            raise ValueError(f"Invalid file name: {name!r}")
        return self.files / f"{name}.enc"

    def write(self, name: str, data: bytes) -> None:
        self._path(name).write_bytes(self._fernet.encrypt(data))

    def read(self, name: str) -> bytes:
        path = self._path(name)
        if not path.exists():
            raise FileNotFoundError(name)
        return self._fernet.decrypt(path.read_bytes())

    def exists(self, name: str) -> bool:
        return self._path(name).exists()

    def delete(self, name: str) -> None:
        self._path(name).unlink(missing_ok=True)
