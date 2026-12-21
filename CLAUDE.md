# StyleVault: project rules

A private, local AI fashion stylist. Python 3.11 + FastAPI backend, plain HTML/CSS/JS (ES modules) frontend.

## Non-negotiable
- **Privacy:** everything runs locally. No cloud AI APIs, no telemetry. The only allowed network calls are localhost Ollama and one-time downloads of open-source weights/libraries (pip, Hugging Face, the pinned MediaPipe CDN).
- **Encryption:** every image is stored Fernet-encrypted (scrypt key from a passphrase). Serve decrypted images from memory only, with `Cache-Control: no-store`.
- **Data outside the repo:** default `%USERPROFILE%\.stylevault-data`, override with `STYLEVAULT_DATA_DIR`. The app must refuse to start if the data folder is inside the repo.
- **Git safety:** never commit images (except stock/sample images under `docs/assets/`), `.env`, `*.db`, model weights or files over 5 MB. The `.githooks/pre-commit` hook enforces this. README images are never the owner's photos.
- **No AI attribution:** no `Co-Authored-By`, "Generated with" or similar in commits, PR descriptions or code. Commits are authored only by the owner.
- Server binds to `127.0.0.1` by default.

## Environment
- Windows 11, PowerShell, CPU only (no CUDA). Give PowerShell commands, not bash.
- **No TypeScript, no npm, no build step** on the frontend.
- ML extras (`requirements-ml.txt`) and Ollama are optional; always keep the graceful fallbacks working.

## Code style
Clean and readable, type hints, small modules, comments only where logic is not obvious. No dead code or leftover TODOs. Run `pytest` before committing.
