# StyleVault

A private AI fashion stylist that runs entirely on your own laptop. Photograph everything you own, describe an event, and get three complete looks built **only from your own wardrobe**, with an outfit board, a makeup and jewellery preview on your face, and a live pose coach.

Your photos never leave your machine: no cloud AI, no uploads, no telemetry, and every image is encrypted on disk.

![Sample outfit board](docs/assets/sample-board.png)

*The board above is built from synthetic sample items, not real photos.*

## Features

- **Wardrobe** for clothes (including sarees, lehengas, kurtas, dupattas), footwear, jewellery, makeup and accessories. Background removal, zero-shot tagging and colour extraction are automatic and editable.
- **Stylist** that suggests 3 looks (outfit, footwear, jewellery, makeup, accessories, hair and a reason for each choice) from your own items, using a local LLM through Ollama, or a rule-based engine when Ollama isn't available.
- **Outfit board**: your real item photos arranged into one image, with makeup shades as swatches.
- **Makeup and jewellery preview** on your face photo: lipstick, blush, eyeliner or kajal, earrings, necklace and maang tikka, each toggleable, with download.
- **Pose coach**: 15 influencer-style poses chosen for your outfit. The webcam coach shows a live skeleton, a match score and one hint at a time, then auto-captures a burst and picks your best 3 shots.
- **Try-on plug-in interface** (disabled by default; needs an NVIDIA GPU).

Features degrade gracefully, and the header shows which ones are active (`GET /api/status`):

| Missing | What happens |
| --- | --- |
| ML extras (torch, open_clip, rembg) | Background removal is skipped; tags are set by hand; colours are still extracted |
| Ollama | The rule-based stylist is used |
| NVIDIA GPU | Try-on returns `501` with an explanation |

## Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser (localhost only)"]
        UI["Plain HTML/CSS/JS"]
        MP["MediaPipe Tasks Vision<br/>FaceLandmarker, PoseLandmarker"]
    end
    subgraph Server["FastAPI on 127.0.0.1"]
        API["app.py and routes"]
        VIS["vision.py<br/>rembg, open_clip"]
        STY["stylist.py + rules.py"]
        BRD["board.py"]
        POS["poses.py"]
        TRY["tryon.py (null backend)"]
    end
    subgraph Disk["Data folder outside the repo"]
        VAULT["Fernet-encrypted images"]
        DB[("SQLite: items, profile, looks")]
    end
    OLL["Ollama on localhost"]
    UI --> API
    UI --- MP
    API --> VIS
    API --> STY
    API --> BRD
    API --> POS
    API --> TRY
    STY --> OLL
    API --> VAULT
    API --> DB
```

## Privacy and security

- **Local only.** The server binds to `127.0.0.1`. The only network traffic is calls to Ollama on localhost and one-time downloads of open-source libraries and model weights (pip, Hugging Face, and the MediaPipe wasm and models, which the browser fetches from jsDelivr and Google Cloud Storage). Nothing is uploaded; photos are processed in the browser or on the server.
- **Encrypted at rest.** Every image (items, your body and face photos, saved captures) is stored as a Fernet token. The key is derived from your passphrase with scrypt; a random salt lives in the data folder, and an encrypted check token detects a wrong passphrase. The passphrase is asked for in the terminal at startup and is never stored. Decrypted images are served from memory with `Cache-Control: no-store`.
- **Your passphrase is the only key.** If you lose it, the images cannot be recovered. The SQLite database holds tags and look text, not images, and is not encrypted.
- **Data lives outside the repo.** The default is `%USERPROFILE%\.stylevault-data` (override with `STYLEVAULT_DATA_DIR`). The app refuses to start if that folder is inside the repository.
- **Git safety.** `.gitignore` covers images, `.env`, `*.db`, data folders, model weights, `outputs/` and `.venv/`. A versioned pre-commit hook (`.githooks/pre-commit`) blocks staged images (except under `docs/assets/`), `.env`, `*.db` and files over 5 MB. `scripts/setup.ps1` enables it with `git config core.hooksPath .githooks`.
- README images are always stock or synthetic samples, never real photos.

## Setup (Windows 11, PowerShell)

Requires Python 3.11 (`py -3.11`) and Git.

```powershell
git clone <your-repo-url> stylevault
cd stylevault
.\scripts\setup.ps1          # add -NoML to skip torch, open_clip and rembg
.\scripts\run.ps1
```

On first run you choose a passphrase; your browser opens at `http://127.0.0.1:8765`.

The ML extras download CPU-only PyTorch and the model weights on first use (a few hundred MB). Everything runs on CPU.

### Ollama (optional, for the AI stylist)

```powershell
winget install Ollama.Ollama
ollama pull qwen2.5:7b
```

Use another model with `$env:STYLEVAULT_LLM = "llama3.1:8b"` before running. Other settings: `STYLEVAULT_PORT`, `STYLEVAULT_OLLAMA_URL`, `STYLEVAULT_LLM_TIMEOUT` (seconds, default 120).

### Tests

```powershell
.\.venv\Scripts\python -m pytest
```

## Usage

1. **Wardrobe**: add photos (choose a kind to restrict tagging, or leave it on auto). Click an item to fix its category, occasions, formality or makeup shade.
2. **Profile**: set your undertone, styles you like and things you avoid, and upload a full-body photo and a face photo.
3. **Stylist**: describe the event and press *Suggest 3 looks*. Each look offers *Board*, *Makeup preview*, *Poses* and *Mark worn* (which feeds the "worn too often" penalty).
4. **Pose Coach**: pick a pose, start the camera, and match the stick figure. Hold it for about a second and a burst of 5 frames is captured; the 3 sharpest, best-matching shots are shown. They stay in the browser unless you press *Save to vault*.

Camera access works on `localhost`. Phones on your Wi-Fi need HTTPS, so v1 is meant for the laptop webcam (see the roadmap).

## Adding a try-on backend

Realistic virtual try-on needs a diffusion model and an NVIDIA GPU, so none is bundled. `stylevault/tryon.py` defines the interface:

```python
class TryOnBackend(Protocol):
    def available(self) -> bool: ...
    def render(self, person_png: bytes, garment_png: bytes, category: str) -> bytes: ...
```

Once you have an RTX GPU, write a class that wraps a model such as FASHN VTON v1.5 or CatVTON, installs its own requirements, returns `True` from `available()` when CUDA and the weights are present, and returns a PNG from `render()`. Then assign it in `create_app` (`app.state.tryon = YourBackend()`). `POST /api/looks/{id}/tryon` already passes it your full-body photo and the look's main garment, and the header badge turns on.

## Limitations

- No realistic try-on without an NVIDIA GPU; the face preview is a 2D overlay.
- CLIP tagging is zero-shot and sometimes wrong, so expect to fix categories by hand.
- On CPU, the local LLM takes roughly 20 to 60 seconds per suggestion. Its output is validated, and invalid looks are replaced by rule-based ones.
- MediaPipe's wasm and models are fetched from a CDN the first time you use the preview or the coach, so those features need internet once.
- The pose stick figures are frontal schematics; some poses (seated, walking) only approximate the real posture.

## Roadmap

- Try-on with a GPU backend
- LAN mode with a self-signed certificate, so a phone camera can be used over Wi-Fi
- Offline MediaPipe assets (bundle the wasm and models locally)
- Screenshot and PDF search module

## Layout

```
stylevault/   config, vault, db, taxonomy, colors, vision, stylist, rules, board, poses, tryon, routes, app
static/       index.html, style.css and the ES modules (app, wardrobe, profile, stylist, makeup, posecoach, ...)
tests/        pytest suite
scripts/      setup.ps1, run.ps1, make_sample_assets.py
.githooks/    pre-commit
```

MIT licensed.
