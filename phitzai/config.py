import logging, os, re
from pathlib import Path

os.umask(0) 

def _env(name: str, default: str) -> str:
    v = os.environ.get(name)
    if v is None:
        return default
    v = v.split(" #", 1)[0].strip()
    return v or default


def _flag(name: str, default: bool) -> bool:
    v = _env(name, "")
    return default if not v else v.lower() in ("1", "true", "yes", "on")


def _int(name: str, default: int) -> int:
    try:
        return int(float(_env(name, str(default))))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(_env(name, str(default)))
    except ValueError:
        return default


def _repo_id(v: str) -> str:
    v = v.strip()
    for p in ("https://huggingface.co/", "http://huggingface.co/", "huggingface.co/", "https://hf.co/", "hf.co/"):
        if v.lower().startswith(p):
            v = v[len(p):]
    return v.strip("/")


ROOT = Path(_env("PHITZAI_HOME", str(Path(__file__).resolve().parents[1])))
STORAGE = Path(_env("PHITZAI_STORAGE", str(ROOT / "storage")))
DOCS_DIR = Path(_env("PHITZAI_DOCS", str(STORAGE / "documents")))
INDEX_DIR = Path(_env("PHITZAI_INDEX", str(STORAGE / "index")))
IMAGE_DIR = Path(_env("PHITZAI_IMAGES", str(STORAGE / "images")))
DB_PATH = INDEX_DIR / "phitzai.db"
CONFIG_DIR = Path(_env("PHITZAI_CONFIG", str(ROOT / "config")))     
OLLAMA_URL = _env("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
CHAT_MODEL = _env("CHAT_MODEL", "huihui_ai/qwen2.5-coder-abliterate:7b")
EMBED_MODEL = _env("EMBED_MODEL", "nomic-embed-text")
KEEP_ALIVE = _env("OLLAMA_KEEP_ALIVE", "24h")
NUM_CTX = int(_env("NUM_CTX", "8192"))
CHAT_TEMPERATURE = _float("CHAT_TEMPERATURE", 0.2)        
HISTORY_MESSAGES = _int("CHAT_HISTORY_MESSAGES", 6)       
CONTEXT_CHAR_FACTOR = _float("CONTEXT_CHAR_FACTOR", 1.6)  

IMAGE_MODEL = _repo_id(_env("IMAGE_MODEL", "SG161222/RealVisXL_V5.0"))
EDIT_MODEL = _repo_id(_env("EDIT_MODEL", "timbrooks/instruct-pix2pix"))
EDIT_MODEL_FALLBACK = _repo_id(_env("EDIT_MODEL_FALLBACK", "diffusers/stable-diffusion-xl-1.0-inpainting-0.1"))

PROMPT_ENHANCE = _flag("PROMPT_ENHANCE", True)
LONG_PROMPTS = _flag("LONG_PROMPTS", True)          
ENHANCER_TEMPERATURE = _float("ENHANCER_TEMPERATURE", 0.3)
ENHANCER_NUM_CTX = _int("ENHANCER_NUM_CTX", 2048)

IMAGE_STEPS = _int("IMAGE_STEPS", 0)              
IMAGE_COUNT = _int("IMAGE_COUNT", 0)               
IMAGE_GUIDANCE = _float("IMAGE_GUIDANCE", 0.0)     
EDIT_STEPS = _int("EDIT_STEPS", 0)               
EDIT_GUIDANCE = _float("EDIT_GUIDANCE", 7.5)      

UPSCALE = _flag("UPSCALE", True)                                    
UPSCALE_MODEL = _repo_id(_env("UPSCALE_MODEL", "caidas/swin2SR-classical-sr-x2-64"))
UPSCALE_MAX_SIDE = int(_env("UPSCALE_MAX_SIDE", "2432"))             

DOWNLOAD_MODELS = _flag("DOWNLOAD_MODELS", True)                    
DOWNLOAD_EDIT_MODEL = _flag("DOWNLOAD_EDIT_MODEL", True)             

TOP_K = int(_env("TOP_K", "10"))                 
CHUNK_CHARS = int(_env("CHUNK_CHARS", "1000"))
CHUNK_OVERLAP = int(_env("CHUNK_OVERLAP", "150"))
SCAN_SECONDS = float(_env("SCAN_SECONDS", "4"))
STABLE_SECONDS = float(_env("STABLE_SECONDS", "2"))
EMBED_BATCH = int(_env("EMBED_BATCH", "32"))
OCR_LANG = _env("OCR_LANG", "eng")

SHOW_QUOTE = _flag("SHOW_QUOTE", True)            


_SECTION = re.compile(r"^\[([A-Z][A-Z0-9_]*)\]$")
_cache: dict = {}
_log = logging.getLogger("phitzai.config")


def _parse_conf(text: str, join: bool) -> dict:
    out, cur, buf = {}, None, []

    def flush():
        if cur is None:
            return
        if join:
            out[cur] = " ".join(l.strip() for l in buf if l.strip())
        else:
            out[cur] = "\n".join(buf).strip("\n")

    for raw in text.splitlines():
        line = raw.rstrip()
        m = _SECTION.match(line.strip())
        if m:
            flush(); cur, buf = m.group(1), []
            continue
        if cur is None or line.lstrip().startswith("#"):
            continue
        buf.append(line)
    flush()
    return out


def _load_conf(path: Path, keys: tuple, defaults: dict, join: bool) -> dict:
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        stamp = None
    hit = _cache.get(path)
    if hit and hit[0] == stamp:
        return hit[1]
    found = {}
    if stamp is None:
        _log.warning("%s not found, using built-in defaults", path)
    else:
        try:
            found = _parse_conf(path.read_text(encoding="utf-8-sig"), join)
        except Exception as e:
            _log.warning("could not read %s (%s), using built-in defaults", path, e)
        for k in found:
            if k not in keys:
                _log.warning("%s: unknown section [%s] ignored (valid: %s)", path.name, k, ", ".join(keys))
    out = {}
    for k in keys:
        if k in found:
            out[k] = found[k]
        else:
            out[k] = defaults[k]
            if stamp is not None:
                _log.warning("%s: section [%s] missing, using built-in default", path.name, k)
    _cache[path] = (stamp, out)
    return out


_CHAT_DEFAULTS = {
    "SYSTEM_GENERAL": "You are PhitzAI, a private AI assistant running locally on the user's machine. "
                      "Answer directly and accurately.",
    "SYSTEM_DOCS": "{SYSTEM_GENERAL}\n\nThe user attached documents. Their passages are given as SOURCES numbered "
                   "[1], [2], ... Use them as the primary reference and cite them like [1]. If the SOURCES do not "
                   "contain the answer, say so briefly before using general knowledge.",
}

_IMAGE_DEFAULTS = {
    "NEGATIVE": (
        "worst quality, low quality, low resolution, blurry, out of focus, "
        "pixelated, jpeg artifacts, compression artifacts, noisy image, "
        "overexposed, underexposed, oversaturated, unnatural colors, "
        "bad anatomy, bad proportions, deformed body, disfigured, "
        "malformed limbs, extra limbs, missing limbs, extra fingers, "
        "missing fingers, fused fingers, malformed hands, malformed feet, "
        "distorted face, asymmetrical eyes, crossed eyes, unnatural skin, "
        "plastic skin, waxy skin, artificial appearance, duplicate subjects, "
        "floating objects, unnatural poses, poorly rendered details, "
        "text, watermark, logo, signature, border, frame"
    ),
    "SUFFIX": (
        ", photorealistic, ultra-realistic, high fidelity, "
        "highly detailed, natural skin texture, realistic skin pores, "
        "accurate anatomy, natural proportions, realistic lighting, "
        "cinematic lighting, physically accurate shadows, "
        "natural color grading, detailed textures, "
        "sharp focus, crisp details"
    ),
    "EDIT_NEGATIVE": (
        "low quality, blurry, pixelated, distorted, deformed, "
        "altered facial identity, changed facial features, "
        "unnatural skin texture, plastic skin, excessive smoothing, "
        "inconsistent lighting, inconsistent shadows, "
        "color mismatch, unwanted objects, duplicate objects, "
        "missing details, artifacts, text, watermark, logo"
    ),
}

def chat_behavior() -> dict:
    b = _load_conf(CONFIG_DIR / "chat_behavior.conf", ("SYSTEM_GENERAL", "SYSTEM_DOCS"), _CHAT_DEFAULTS, join=False)
    return {"SYSTEM_GENERAL": b["SYSTEM_GENERAL"],
            "SYSTEM_DOCS": b["SYSTEM_DOCS"].replace("{SYSTEM_GENERAL}", b["SYSTEM_GENERAL"])}


def image_behavior() -> dict:
    return _load_conf(CONFIG_DIR / "image_behavior.conf", ("NEGATIVE", "SUFFIX", "EDIT_NEGATIVE"), _IMAGE_DEFAULTS, join=True)


_DEFAULT_QUOTES = ["Local first. Private by default.", "Think twice, run once, log always.",
                   "Own your data, own your tools, own your pace."]


def quotes() -> list:
    path = CONFIG_DIR / "quotes.txt"
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        stamp = None
    hit = _cache.get(path)
    if hit and hit[0] == stamp:
        return hit[1]
    lines = []
    if stamp is not None:
        try:
            lines = [l.strip() for l in path.read_text(encoding="utf-8-sig").splitlines()
                     if l.strip() and not l.lstrip().startswith("#")]
        except Exception as e:
            _log.warning("could not read %s (%s), using built-in quotes", path, e)
    lines = lines or list(_DEFAULT_QUOTES)
    _cache[path] = (stamp, lines)
    return lines
