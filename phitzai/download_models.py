from __future__ import annotations
import os
import time
from . import config


def _on(name: str, default: bool = True) -> bool:
    v = os.environ.get(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def _token() -> str | None:
    t = (os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or "").strip()
    return t or None


def _diffusers_files(repo: str, token: str | None):
    from huggingface_hub import HfApi
    info = HfApi(token=token).model_info(repo, files_metadata=True)
    sizes = {s.rfilename: (s.size or 0) for s in (info.siblings or [])}
    files = list(sizes)
    if "model_index.json" not in files:
        return None, 0
    keep, weights = ["model_index.json"], {}
    for f in files:
        d = os.path.dirname(f)
        if not d:
            continue
        if f.endswith(".safetensors"):
            weights.setdefault(d, []).append(f)
        elif f.endswith((".json", ".txt", ".model")):
            keep.append(f)
    if not weights:                               
        return None, 0
    for fs in weights.values():
        keep += [f for f in fs if "fp16" in os.path.basename(f)] or fs
    return keep, sum(sizes.get(f, 0) for f in keep)


def fetch(label: str, repo: str, diffusers: bool) -> bool:
    from huggingface_hub import snapshot_download
    token = _token()
    print(f"[models] {label}: {repo}", flush=True)
    if token is None:
        print("[models] tip: set HF_TOKEN in .env for faster downloads (free token from huggingface.co)", flush=True)

    last_error = None
    for attempt in range(1, 4):
        try:
            allow, total = (None, 0)
            if diffusers:
                allow, total = _diffusers_files(repo, token)
                if allow is None:
                    print(f"[models] {label}: {repo} is not a usable diffusers repo (no model_index.json or no "
                          f".safetensors weights; OpenVINO/GGUF models do not work). Pick a diffusers-format model.", flush=True)
                    return False
                print(f"[models] {label}: {len(allow)} files, ~{total / 1e9:.1f} GB. "
                      f"The counter below only moves when a whole file finishes, so 0% is normal at first.",
                      flush=True)
            snapshot_download(repo, allow_patterns=allow, token=token, max_workers=4)
            print(f"[models] {label}: ready", flush=True)
            return True
        except Exception as e:
            last_error = e
            print(f"[models] {label}: attempt {attempt}/3 failed ({type(e).__name__}: {e})", flush=True)
            if attempt < 3:
                time.sleep(5 * attempt)

    try:
        snapshot_download(repo, local_files_only=True)
        print(f"[models] {label}: offline, using the cached copy", flush=True)
        return True
    except Exception:
        print(f"[models] {label}: NOT downloaded ({type(last_error).__name__}). "
              f"Connect to the internet and run: docker compose up -d", flush=True)
    return False


def main() -> None:
    if not _on("DOWNLOAD_MODELS"):
        print("[models] DOWNLOAD_MODELS=false, skipping", flush=True)
        return
    fetch("image model", config.IMAGE_MODEL, True)
    if _on("UPSCALE"):
        fetch("upscaler", config.UPSCALE_MODEL, False)
    if _on("DOWNLOAD_EDIT_MODEL"):
        if not fetch("photo editor", config.EDIT_MODEL, True) and config.EDIT_MODEL_FALLBACK:
            print(f"[models] photo editor: using fallback {config.EDIT_MODEL_FALLBACK}", flush=True)
            fetch("photo editor (fallback)", config.EDIT_MODEL_FALLBACK, True)
    print("[models] done", flush=True)


if __name__ == "__main__":
    main()