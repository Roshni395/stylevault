"""Entry point: ask for the passphrase, then serve on localhost."""
import getpass
import sys
import threading
import webbrowser

import uvicorn

from .app import create_app
from .config import DataDirError, load_settings
from .vault import WrongPassphrase


def main() -> int:
    try:
        settings = load_settings()
    except DataDirError as exc:
        print(f"Refusing to start: {exc}")
        return 1
    first_run = not (settings.data_dir / "salt.bin").exists()
    passphrase = getpass.getpass("Choose a passphrase for your vault: " if first_run else "Vault passphrase: ")
    if first_run and getpass.getpass("Repeat passphrase: ") != passphrase:
        print("Passphrases do not match.")
        return 1
    try:
        app = create_app(settings, passphrase)
    except WrongPassphrase as exc:
        print(exc)
        return 1
    url = f"http://{settings.host}:{settings.port}"
    threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"StyleVault running at {url} (data: {settings.data_dir})")
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
