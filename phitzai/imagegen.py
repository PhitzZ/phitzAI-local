from __future__ import annotations
import gc, os, random, re, threading, time
from pathlib import Path

import requests

from . import config

SHAPES = ["Portrait", "Square", "Landscape"]

ENHANCE_ON = getattr(config, "PROMPT_ENHANCE", True)
_PEOPLE = re.compile(
    r"\b(man|woman|girl|boy|person|people|portrait|face|model|lady|guy|child|couple|selfie)\b", re.I)


_ENH_SYS = (
    "You are an expert universal image prompt engineer specializing in "
    "high-quality image generation across different artistic styles and models. "

    "Transform the user's request into ONE optimized image-generation prompt. "

    "CORE RULES: "
    "Preserve EVERY user-specified detail, including subjects, quantities, "
    "identity descriptions, age, colors, clothing, accessories, body positions, "
    "expressions, actions, environment, background, artistic style, and composition. "
    "Never omit, replace, reinterpret, or contradict specified details. "
    "Never introduce additional subjects, objects, or events. "
    "Do not unnecessarily sanitize, censor, or alter the requested visual concept. "
    "Preserve the intended appearance, identity, and characteristics of the subjects. "

    "STYLE ADAPTATION: "
    "Identify and preserve the artistic style requested by the user. "
    "Support photorealism, realistic photography, anime, manga, "
    "semi-realistic art, digital illustration, 3D rendering, "
    "cartoon, painting, watercolor, fantasy art, and other visual styles. "
    "If a specific style is requested, optimize the prompt for that style. "
    "If multiple styles are requested, preserve their intended combination. "
    "forcing photorealism, anime, or any other particular aesthetic. "
    "Never automatically convert one artistic style into another. "

    "PROMPT OPTIMIZATION: "
    "Place the primary subject and action first. "
    "Then describe physical appearance, pose, composition, environment, "
    "background, perspective, lighting, textures, colors, and atmosphere. "

    "QUALITY: "
    "Prioritize visual clarity, coherent composition, accurate proportions, "
    "consistent anatomy, detailed subject features, refined textures, "
    "balanced lighting, coherent shadows, consistent perspective, "
    "and visually harmonious details. "
    "Adapt quality descriptions to the requested medium and artistic style. "

    "STYLE-SPECIFIC TERMINOLOGY: "
    "For realistic images"
    "natural textures, realistic lighting, and photographic depth. "
    "For anime and manga "
    "linework, expressive features, cel shading, and anime aesthetics when relevant. "
    "For 3D renders, use material properties, rendering techniques, "
    "surface details"
    "For paintings and illustrations, use relevant artistic techniques, "
    "brushwork, color treatment, and illustration terminology. "
    "Do not mix incompatible style descriptions. "

    "CAMERA AND COMPOSITION: "
    "Use relevant camera terminology such as focal length, aperture, "
    "depth of field, perspective, and framing"
    "For non-photographic artwork, prioritize relevant artistic composition "
    "and rendering terminology instead of forcing camera specifications. "

    "OUTPUT RULES: "
    "Use comma-separated descriptive phrases, not complete sentences. "
    "Avoid redundant quality tags, unnecessary embellishments, "
    "and conflicting visual descriptions. "
    "Do not include explanations, introductions, markdown, or quotation marks. "
    "MAXIMUM 90 WORDS. "
    "Output ONLY the optimized image-generation prompt."
)


UPSCALE_ON = getattr(config, "UPSCALE", True)
UPSCALE_MODEL = getattr(config, "UPSCALE_MODEL", "caidas/swin2SR-classical-sr-x2-64")
UPSCALE_MAX_SIDE = getattr(config, "UPSCALE_MAX_SIDE", 2432)
UPSCALE_TILE = 256    
UPSCALE_PAD = 16    


_lock = threading.Lock()
_pipe = None
_kind = None          
_upscaler = None      


def is_xl() -> bool:
    return "xl" in config.IMAGE_MODEL.lower()


_edit_repo = None      


def edit_repo() -> str:
    return _edit_repo or config.EDIT_MODEL


def is_xl_edit() -> bool:
    return "xl" in edit_repo().lower()


def is_inpaint_edit() -> bool:
    return "inpaint" in edit_repo().lower()


def model_ready(repo: str) -> bool:
    try:
        from huggingface_hub import constants
        root = Path(constants.HF_HUB_CACHE)
    except Exception:
        root = Path(os.environ.get("HF_HOME", "/models")) / "hub"
    base = root / ("models--" + repo.replace("/", "--"))
    snap = base / "snapshots"
    try:
        return snap.is_dir() and any(snap.iterdir()) and not any((base / "blobs").glob("*.incomplete"))
    except OSError:
        return False


def available() -> bool:
    try:
        import torch, diffusers  # noqa: F401
        return True
    except Exception:
        return False


def vram_gb() -> float:
    try:
        import torch
        return torch.cuda.get_device_properties(0).total_memory / 1024**3 if torch.cuda.is_available() else 0.0
    except Exception:
        return 0.0


def device_name() -> str:
    try:
        import torch
        return torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU"
    except Exception:
        return "unavailable"


def profile(vram: float | None = None) -> dict:
    v = vram_gb() if vram is None else vram
    if v >= 20:   p = dict(mode="gpu", steps=40, count=2, free_chat=False, tiling=False, scale=1.0)
    elif v >= 14: p = dict(mode="offload", steps=40, count=2, free_chat=False, tiling=False, scale=1.0)
    elif v >= 10: p = dict(mode="offload", steps=35, count=1, free_chat=True, tiling=False, scale=1.0)
    elif v >= 8:  p = dict(mode="offload", steps=30, count=1, free_chat=True, tiling=True, scale=1.0)
    elif v >= 6:  p = dict(mode="sequential", steps=35, count=1, free_chat=True, tiling=True, scale=1.0)
    elif v > 0:   p = dict(mode="sequential", steps=25, count=1, free_chat=True, tiling=True, scale=0.75)
    else:         p = dict(mode="cpu", steps=20, count=1, free_chat=False, tiling=True, scale=0.5)
    p["guidance"] = 5.5 if is_xl() else 7.5
    if config.IMAGE_STEPS > 0:                      
        p["steps"] = config.IMAGE_STEPS
    if config.IMAGE_COUNT > 0:
        p["count"] = config.IMAGE_COUNT
    if config.IMAGE_GUIDANCE > 0:
        p["guidance"] = config.IMAGE_GUIDANCE
    p["vram"] = v
    return p


def size_for(shape: str, scale: float = 1.0) -> tuple:
    base = {"Square": (1024, 1024), "Portrait": (832, 1216), "Landscape": (1216, 832)} if is_xl() else \
           {"Square": (512, 512), "Portrait": (512, 768), "Landscape": (768, 512)}
    w, h = base.get(shape, base["Square"])
    return int(w * scale) // 64 * 64, int(h * scale) // 64 * 64


def loaded() -> bool:
    return _pipe is not None




def _suffix(text: str) -> str:
    text_lower = text.lower()


    quality = (
        ", masterpiece, best quality, high quality, highly detailed, "
        "excellent composition, visually coherent, refined details, "
        "well-defined subject, accurate proportions, "
        "consistent anatomy, detailed features, "
        "clean rendering, balanced lighting, "
        "consistent shadows, coherent perspective, "
        "natural depth, detailed textures, "
        "balanced colors, harmonious color composition, "
        "sharp focus, professional quality, "
        "high-resolution details"
    )


    if _PEOPLE.search(text):
        return quality + (
            ", well-defined facial features, "
            "expressive eyes, detailed facial details, "
            "natural-looking proportions, "
            "consistent facial structure, "
            "well-rendered hands, "
            "coherent body anatomy, "
            "detailed hair, refined subject rendering"
        )


    if any(word in text_lower for word in (
        "landscape", "mountain", "forest", "beach",
        "nature", "ocean", "river", "waterfall"
    )):
        return quality + (
            ", detailed environment, rich environmental details, "
            "coherent atmospheric depth, "
            "detailed vegetation, balanced environmental colors, "
            "natural-looking scenery, immersive composition"
        )


    if any(word in text_lower for word in (
        "car", "vehicle", "motorcycle", "automobile",
        "truck", "aircraft", "airplane", "spaceship"
    )):
        return quality + (
            ", accurate vehicle proportions, "
            "detailed vehicle components, "
            "refined surface details, "
            "coherent reflections, "
            "well-defined materials, "
            "professional vehicle composition"
        )


    if any(word in text_lower for word in (
        "building", "architecture", "house",
        "interior", "apartment", "skyscraper",
        "room", "structure"
    )):
        return quality + (
            ", accurate architectural proportions, "
            "consistent structural details, "
            "coherent spatial arrangement, "
            "detailed surfaces, "
            "well-defined geometry, "
            "consistent perspective, "
            "refined environmental composition"
        )


    return quality + (
        ", detailed subject features, "
        "coherent visual elements, "
        "consistent artistic details, "
        "refined textures, "
        "balanced visual presentation"
    )

def enhance_prompt(prompt: str) -> str:
    if not ENHANCE_ON:
        return prompt
    try:
        r = requests.post(f"{config.OLLAMA_URL}/api/chat", json={
            "model": config.CHAT_MODEL, "stream": False, "keep_alive": 0,
            "options": {"temperature": config.ENHANCER_TEMPERATURE, "num_ctx": config.ENHANCER_NUM_CTX},
            "messages": [{"role": "system", "content": _ENH_SYS}, {"role": "user", "content": prompt}],
        }, timeout=180)
        t = re.sub(r"\s+", " ", r.json()["message"]["content"]).strip().strip('"')
        return t if 10 < len(t) < 600 else prompt
    except Exception:
        return prompt


def _enable_tiling(pipe) -> None:
    vae = getattr(pipe, "vae", None)
    if vae is not None and hasattr(vae, "enable_tiling"):
        vae.enable_tiling()
        if hasattr(vae, "enable_slicing"):
            vae.enable_slicing()
    elif hasattr(pipe, "enable_vae_tiling"):                    
        pipe.enable_vae_tiling()


def _place(pipe, p: dict):
    import torch
    if not torch.cuda.is_available():
        return pipe
    if p["mode"] == "gpu":
        pipe = pipe.to("cuda")
    elif p["mode"] == "offload":
        pipe.enable_model_cpu_offload()
    else:
        pipe.enable_sequential_cpu_offload()
    if p["tiling"]:
        _enable_tiling(pipe)
    return pipe


def _drop() -> None:
    global _pipe, _kind
    _pipe = None
    _kind = None
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def _drop_upscaler() -> None:
    global _upscaler
    _upscaler = None
    gc.collect()
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:
        pass


def _load_model(cls, repo: str, use_fp16: bool, **kw):
    last = None
    for local in (True, False):
        for variant in (("fp16", None) if use_fp16 else (None,)):
            try:
                args = dict(kw, local_files_only=local)
                if variant:
                    args["variant"] = variant
                return cls.from_pretrained(repo, **args)
            except (OSError, ValueError) as e:
                last = e
    raise RuntimeError(f"Could not load model '{repo}' ({type(last).__name__}: {str(last)[:300]}). "
                       f"If it is not downloaded yet, connect to the internet once. It must be a diffusers-format repo.") from last


def _get(kind: str, p: dict):
    global _pipe, _kind
    if _pipe is not None and _kind == kind:
        return _pipe
    _drop()
    import torch
    from diffusers import (AutoPipelineForImage2Image, AutoPipelineForInpainting,
                           AutoPipelineForText2Image, DPMSolverMultistepScheduler)
    cuda = torch.cuda.is_available()
    kw = dict(torch_dtype=torch.float16 if cuda else torch.float32, use_safetensors=True)
    if kind == "inpaint":
        repo = edit_repo()
        cls = AutoPipelineForInpainting
        if not is_xl_edit():                                            
            kw.update(safety_checker=None, requires_safety_checker=False)
    elif kind == "edit":
        repo = edit_repo()
        if is_xl_edit():
            from diffusers import StableDiffusionXLInstructPix2PixPipeline as cls
        else:
            from diffusers import StableDiffusionInstructPix2PixPipeline as cls
    else:
        repo = config.IMAGE_MODEL
        cls = AutoPipelineForText2Image if kind == "t2i" else AutoPipelineForImage2Image
        if not is_xl():                                                 
            kw.update(safety_checker=None, requires_safety_checker=False)
    if kind == "edit" and not is_xl_edit():                             
        kw.update(safety_checker=None, requires_safety_checker=False)
    try:
        pipe = _load_model(cls, repo, cuda, **kw)
    except RuntimeError as e:
        fb = config.EDIT_MODEL_FALLBACK
        if kind not in ("edit", "inpaint") or not fb or fb == repo:
            raise
        print(f"[imagegen] edit model failed ({e}); falling back to {fb}", flush=True)
        global _edit_repo
        _edit_repo = fb
        return _get(kind if kind == "edit" else ("inpaint" if is_inpaint_edit() else "edit"), p)
    if kind != "edit":
        pipe.scheduler = DPMSolverMultistepScheduler.from_config(pipe.scheduler.config, use_karras_sigmas=True)   # DPM++ 2M Karras
    pipe.set_progress_bar_config(disable=True)
    _pipe, _kind = _place(pipe, p), kind
    return _pipe


def _load(p: dict):
    return _get("t2i", p)


def unload() -> None:
    with _lock:
        _drop()
        _drop_upscaler()


def _get_upscaler():
    global _upscaler
    if _upscaler is not None:
        return _upscaler
    import torch
    from transformers import Swin2SRForImageSuperResolution as Swin
    try:
        model = Swin.from_pretrained(UPSCALE_MODEL, local_files_only=True)
    except (OSError, ValueError):
        model = Swin.from_pretrained(UPSCALE_MODEL)                     
    model = model.eval()
    if torch.cuda.is_available():
        model = model.to("cuda")
    _upscaler = model
    return _upscaler


def upscale_image(img, progress=None):
    import numpy as np
    import torch
    import torch.nn.functional as F
    from PIL import Image
    say = progress or (lambda m: None)
    model = _get_upscaler()
    dev = next(model.parameters()).device
    s = int(model.config.upscale)
    arr = np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0
    H, W = arr.shape[:2]
    out = np.zeros((H * s, W * s, 3), dtype=np.float32)
    ys, xs = list(range(0, H, UPSCALE_TILE)), list(range(0, W, UPSCALE_TILE))
    n, done = len(ys) * len(xs), 0
    for y in ys:
        for x in xs:
            y0, y1 = max(y - UPSCALE_PAD, 0), min(y + UPSCALE_TILE + UPSCALE_PAD, H)
            x0, x1 = max(x - UPSCALE_PAD, 0), min(x + UPSCALE_TILE + UPSCALE_PAD, W)
            t = torch.from_numpy(arr[y0:y1, x0:x1]).permute(2, 0, 1).unsqueeze(0).to(dev)
            h, w = t.shape[-2:]
            ph, pw = (-h) % 8, (-w) % 8                                
            if ph or pw:
                t = F.pad(t, (0, pw, 0, ph), mode="reflect")
            with torch.no_grad():
                r = model(pixel_values=t).reconstruction
            r = r[:, :, : h * s, : w * s].clamp(0, 1).squeeze(0).permute(1, 2, 0).float().cpu().numpy()
            ty1, tx1 = min(y + UPSCALE_TILE, H), min(x + UPSCALE_TILE, W)
            oy, ox = (y - y0) * s, (x - x0) * s                           # drop the overlap margin
            out[y * s: ty1 * s, x * s: tx1 * s] = r[oy: oy + (ty1 - y) * s, ox: ox + (tx1 - x) * s]
            done += 1
            say(f"Upscaling · tile {done}/{n}")
            del t, r
    res = Image.fromarray((out * 255.0 + 0.5).astype(np.uint8), "RGB")
    longest = max(res.size)
    if UPSCALE_MAX_SIDE and longest > UPSCALE_MAX_SIDE:
        k = UPSCALE_MAX_SIDE / longest
        res = res.resize((int(res.width * k), int(res.height * k)), Image.LANCZOS)
    return res


def generate(prompt: str, shape: str = "Portrait", progress=None) -> list:
    import torch
    from PIL.PngImagePlugin import PngInfo
    say = progress or (lambda f, t: None)
    p = profile()
    negative = config.image_behavior()["NEGATIVE"]     
    w, h = size_for(shape, p["scale"])
    steps, count = p["steps"], p["count"]
    config.IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    with _lock:
        say(0.0, "Improving your prompt...")
        final = enhance_prompt(prompt)
        final = final + _suffix(final)
        say(0.0, "Loading the image model ...")
        pipe = _load(p)
        base = random.randint(0, 2**31 - 1)
        for i in range(count):
            s = base + i

            def on_step(_pipe, step, _t, kwargs, i=i):
                say((i + (step + 1) / steps * 0.9) / count, f"Drawing {i + 1} of {count} · step {step + 1}/{steps}")
                return kwargs

            try:
                img = pipe(
                    **_text_args(pipe, final, negative),
                    num_inference_steps=steps,
                    guidance_scale=p["guidance"],
                    width=w,
                    height=h,
                    generator=torch.Generator("cpu").manual_seed(s),
                ).images[0]
            except Exception as e:
                if "out of memory" in str(e).lower():
                    gc.collect(); torch.cuda.empty_cache()
                    raise RuntimeError("The GPU ran out of memory. Close other GPU programs and try again.") from e
                raise

            upscaled = False
            if UPSCALE_ON:
                try:
                    img = upscale_image(
                        img, progress=lambda m, i=i: say((i + 0.9) / count, f"Image {i + 1} of {count} · {m}"))
                    upscaled = True
                except Exception as e:                               
                    gc.collect()
                    if torch.cuda.is_available():
                        torch.cuda.empty_cache()
                    say((i + 0.95) / count, f"Upscaler skipped ({type(e).__name__}); saving original size")

            meta = PngInfo()
            for k, v in (("prompt", prompt), ("final_prompt", final), ("seed", s), ("steps", steps),
                         ("cfg", p["guidance"]), ("size", f"{img.width}x{img.height}"),
                         ("base_size", f"{w}x{h}"),
                         ("upscaler", UPSCALE_MODEL if upscaled else "none"),
                         ("model", config.IMAGE_MODEL)):
                meta.add_text(k, str(v))
            path = config.IMAGE_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}-{s}.png"
            img.save(path, pnginfo=meta)
            out.append(path)
        _drop_upscaler()
    say(1.0, "Done")
    return out


EDIT_HOW = ["Edit", "Restyle"]


def edit_profile(p: dict | None = None, restyle: bool = False, inpaint: bool = False) -> dict:
    p = p if p is not None else profile()
    v = float(p.get("vram", 0) or 0)

    if restyle or (inpaint and is_xl_edit()):                             
        if v >= 14:
            side, steps = 1024, 32
        elif v >= 10:
            side, steps = 896, 30
        elif v >= 8:
            side, steps = 832, 28
        elif v >= 6:
            side, steps = 768, 28
        elif v > 0:
            side, steps = 640, 25
        else:
            side, steps = 512, 20
    else:
        side, steps = 512, 25

    return {
        "steps": config.EDIT_STEPS or steps,
        "side": side,
        "count": 1,
    }


def prep_image(img, max_side: int, multiple: int = 8):
    from PIL import Image, ImageOps

    im = ImageOps.exif_transpose(img).convert("RGB")

    scale = min(max_side / max(im.size), 1.0)

    w = max(multiple, int(im.width * scale) // multiple * multiple)
    h = max(multiple, int(im.height * scale) // multiple * multiple)

    return im.resize((w, h), Image.Resampling.LANCZOS)


def _call(pipe, on_step, **kw):
    try:
        return pipe(callback_on_step_end=on_step, **kw)
    except TypeError as e:
        if "callback_on_step_end" not in str(e):
            raise
        return pipe(**kw)


def _text_args(pipe, prompt: str, negative: str) -> dict:
    plain = {"prompt": prompt, "negative_prompt": negative}
    if not config.LONG_PROMPTS:
        return plain
    try:
        from compel import Compel, ReturnedEmbeddingsType
        if getattr(pipe, "tokenizer_2", None) is not None:                        
            c = Compel(tokenizer=[pipe.tokenizer, pipe.tokenizer_2],
                       text_encoder=[pipe.text_encoder, pipe.text_encoder_2],
                       returned_embeddings_type=ReturnedEmbeddingsType.PENULTIMATE_HIDDEN_STATES_NON_NORMALIZED,
                       requires_pooled=[False, True], truncate_long_prompts=False)
            cond, pooled = c(prompt)
            neg, neg_pooled = c(negative or "")
            cond, neg = c.pad_conditioning_tensors_to_same_length([cond, neg])
            return {"prompt_embeds": cond, "pooled_prompt_embeds": pooled,
                    "negative_prompt_embeds": neg, "negative_pooled_prompt_embeds": neg_pooled}
        c = Compel(tokenizer=pipe.tokenizer, text_encoder=pipe.text_encoder, truncate_long_prompts=False)   # SD 1.5
        cond, neg = c(prompt), c(negative or "")
        cond, neg = c.pad_conditioning_tensors_to_same_length([cond, neg])
        return {"prompt_embeds": cond, "negative_prompt_embeds": neg}
    except Exception as e:
        if not getattr(_text_args, "warned", False):
            print(f"[imagegen] long prompts unavailable ({type(e).__name__}: {e}); using plain prompts (77-token limit)", flush=True)
            _text_args.warned = True
        return plain


def edit(image, instruction: str, how: str = "Edit", amount: float | None = None, progress=None, mask=None) -> list:
    import torch
    from PIL.PngImagePlugin import PngInfo
    say = progress or (lambda f, t: None)
    beh = config.image_behavior()                    
    restyle = how == "Restyle"
    inpaint = (not restyle) and is_inpaint_edit()
    p = profile()
    ep = edit_profile(p, restyle=restyle, inpaint=inpaint)
    steps, count = ep["steps"], ep["count"]
    strength = None
    if restyle:
        amount = 0.55 if amount is None else min(max(float(amount), 0.2), 0.9)
        total = max(2, int(steps * amount))
    elif inpaint:
        amount = 1.8 if amount is None else min(max(float(amount), 1.0), 2.5)
        strength = round(0.95 - (amount - 1.0) / 1.5 * 0.60, 2)       
        total = max(2, int(steps * strength))
    else:
        amount = 1.8 if amount is None else min(max(float(amount), 1.0), 2.5)
        total = steps
    src = prep_image(image, ep["side"])
    mask_img = None
    if inpaint:
        from PIL import Image
        if mask is None:
            mask_img = Image.new("L", src.size, 255)           
        else:
            mask_img = mask.convert("L").resize(src.size, Image.Resampling.BILINEAR)
    config.IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    with _lock:
        say(0.0, "Loading the image model ...")
        pipe = _get("i2i" if restyle else "inpaint" if inpaint else "edit", p)
        base = random.randint(0, 2**31 - 1)
        for i in range(count):
            s = base + i

            def on_step(_pipe, step, _t, kwargs, i=i):
                say((i + (step + 1) / total) / count, f"{'Restyling' if restyle else 'Editing'} {i + 1} of {count} · step {step + 1}/{total}")
                return kwargs

            gen = torch.Generator("cpu").manual_seed(s)
            try:
                if restyle:
                    res = _call(pipe, on_step, **_text_args(pipe, instruction + beh["SUFFIX"], beh["NEGATIVE"]), image=src, strength=amount,
                                num_inference_steps=steps, guidance_scale=p["guidance"], generator=gen)
                elif inpaint:
                    res = _call(pipe, on_step, **_text_args(pipe, instruction + beh["SUFFIX"], beh["NEGATIVE"]), image=src,
                                mask_image=mask_img, height=src.height, width=src.width, strength=strength,
                                num_inference_steps=steps, guidance_scale=5.5 if is_xl_edit() else 7.5, generator=gen)
                else:
                    res = _call(
                        pipe,
                        on_step,
                        prompt=instruction,
                        negative_prompt=beh["EDIT_NEGATIVE"],
                        image=src,
                        num_inference_steps=steps,
                        guidance_scale=config.EDIT_GUIDANCE,
                        image_guidance_scale=amount,
                        generator=gen,
                    )
                    
            except Exception as e:
                if "out of memory" in str(e).lower():
                    gc.collect(); torch.cuda.empty_cache()
                    raise RuntimeError("The GPU ran out of memory. Close other GPU programs and try again.") from e
                raise
            meta = PngInfo()
            for k, v in (("prompt", instruction), ("mode", how), ("seed", s), ("steps", steps),
                         ("amount", amount), ("strength", strength), ("size", f"{src.width}x{src.height}"),
                         ("model", config.IMAGE_MODEL if restyle else edit_repo())):
                meta.add_text(k, str(v))
            path = config.IMAGE_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}-{how.lower()}-{s}.png"
            res.images[0].save(path, pnginfo=meta)
            out.append(path)
    say(1.0, "Done")
    return out


def list_images(limit: int = 30) -> list:
    if not config.IMAGE_DIR.exists():
        return []
    return sorted(config.IMAGE_DIR.glob("*.png"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]


def read_meta(path: Path) -> dict:
    try:
        from PIL import Image
        with Image.open(path) as im:
            return dict(getattr(im, "text", {}) or {})
    except Exception:
        return {}


def delete_image(name: str) -> None:
    p = config.IMAGE_DIR / Path(name).name           
    if p.exists():
        p.unlink()