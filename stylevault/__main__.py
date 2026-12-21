"""Entry point: ask for the passphrase, then serve on localhost."""
import getpass
import os
import sys
import threading
import webbrowser

import uvicorn

from .app import create_app
from .config import DataDirError, load_settings
from .vault import WrongPassphrase


def read_passphrase(first_run: bool) -> str | None:
    """Prompt for the passphrase. STYLEVAULT_PASSPHRASE exists for tests and automation only."""
    from_env = os.environ.get("STYLEVAULT_PASSPHRASE")
    if from_env:
        print("WARNING: using STYLEVAULT_PASSPHRASE from the environment. Use this for tests and automation only.")
        return from_env
    passphrase = getpass.getpass("Choose a passphrase for your vault: " if first_run else "Vault passphrase: ")
    if not passphrase:
        print("The passphrase cannot be empty.")
        return None
    if first_run and getpass.getpass("Repeat passphrase: ") != passphrase:
        print("Passphrases do not match.")
        return None
    return passphrase


def main() -> int:
    try:
        settings = load_settings()
    except DataDirError as exc:
        print(f"Refusing to start: {exc}")
        return 1
    passphrase = read_passphrase(first_run=not (settings.data_dir / "salt.bin").exists())
    if passphrase is None:
        return 1
    try:
        app = create_app(settings, passphrase)
    except WrongPassphrase as exc:
        print(exc)
        return 1
    url = f"http://{settings.host}:{settings.port}"
    if not os.environ.get("STYLEVAULT_NO_BROWSER"):
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"StyleVault running at {url} (data: {settings.data_dir})", flush=True)
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
