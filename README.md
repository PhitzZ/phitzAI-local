# phitzAI

A **fully local, self-hosted AI workstation** in one `docker compose up -d`: chat with your own documents, generate photoreal images, and edit photos. No API keys, no accounts, no cloud. Everything runs on your machine and your files never leave it.

## CHAT
<img width="1918" height="912" alt="image" src="https://github.com/user-attachments/assets/6de5746a-a64c-4844-8304-de2b29669e5c" />

## IMAGE GENERATION
<img width="1919" height="912" alt="image" src="https://github.com/user-attachments/assets/4415adaf-49e1-4c7c-b9d7-167f418ef537" />

## DOCUMENT PANEL
<img width="1919" height="920" alt="image" src="https://github.com/user-attachments/assets/504be697-8e30-43cd-b375-06d9d46d8876" />


---

| | |
|---|---|
| **Chat** | Local LLM through [Ollama](https://ollama.com). Streams answers word by word. |
| **Document Q&A (RAG)** | Upload PDF, Word, Excel, PowerPoint, text, code and more. Mention a file with `@file` (or `@all`) and the AI answers from it, with numbered citations `[1] [2]`. |
| **Image generation** | Photoreal text-to-image (SDXL), with a local prompt enhancer and AI upscaler. |
| **Photo editing** | Upload a photo and change it with a sentence ("make it sunset"), or redraw it in a new style. |
| **Fully configurable** | Models, ports and tuning in `config/.env`. The AI's behavior in two plain-text files you can edit live. |

> Built with Python, Streamlit, Ollama, Hugging Face Diffusers, SQLite and Docker Compose.

---

## Table of contents
1. [Quick start](#quick-start)
2. [Requirements](#requirements)
3. [Models used](#models-used)
4. [How it works](#how-it-works)
5. [Configuration](#configuration)
6. [Using phitzAI](#using-phitzai)
7. [Project structure](#project-structure)
8. [Design decisions](#design-decisions)
9. [Extending the project](#extending-the-project)
10. [Troubleshooting](#troubleshooting)
11. [Security and responsible use](#security-and-responsible-use)

---

## Quick start

```bash
git clone git@github.com:PhitzZ/phitzAI-local.git phitzai
cd phitzai
docker compose up -d --build
```

Open **http://localhost:8600**.

**The first start downloads the models** (roughly 5 GB for chat, up to ~14 GB more for images). It happens once and is cached. Watch progress with:

```bash
docker compose logs -f
```

You can open the site and upload documents while models download. Chat answers once the chat model is ready; the Images page works once the image models finish.

Stop / start / update:

```bash
docker compose down         
docker compose up -d      
docker compose up -d --build 
```

### CPU-only machine (no NVIDIA GPU)
`docker-compose.yml` reserves an NVIDIA GPU for the `ollama` and `phitzai` services. Without the NVIDIA runtime Docker will refuse to start them. Delete the two `deploy: *gpu` lines, and use a small chat model in `config/.env`, for example `CHAT_MODEL=qwen2.5:3b`. Image generation works on CPU but is very slow.

### Windows / `.env` link note
`.env` in the project root is a **symlink** to `config/.env` (Docker Compose only reads `.env` from the project root). If your checkout lost the link (common on Windows or zip downloads), either recreate it:

```bash
ln -sf config/.env .env
```

or start with an explicit file:

```bash
docker compose --env-file config/.env up -d --build
```

---

## Requirements

| | Minimum | Recommended |
|---|---|---|
| Docker | Docker Engine + Compose v2 | same |
| GPU | none (CPU works, slowly) | NVIDIA GPU, 8 GB+ VRAM, [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) |
| RAM | 16 GB | 32 GB |
| Disk | ~25 GB free for models | 40 GB+ |
| Internet | first start only (models), then it can run offline | |

Image speed and quality are chosen **automatically from your GPU memory** (see [`imagegen.profile()`](phitzai/imagegen.py)):

| VRAM | Mode | Steps | Images per request | Chat model freed while drawing |
|---|---|---|---|---|
| 20 GB+ | all on GPU | 40 | 2 | no |
| 14 to 20 GB | offload | 40 | 2 | no |
| 10 to 14 GB | offload | 35 | 1 | yes |
| 8 to 10 GB | offload + tiling | 30 | 1 | yes |
| 6 to 8 GB | sequential offload | 35 | 1 | yes |
| under 6 GB | sequential, reduced size | 25 | 1 | yes |
| no GPU | CPU, half size | 20 | 1 | no |

You can force steps, count and guidance in `config/.env` (see below).

---


## Models Used

All default models are configurable through `config/.env`. Models are downloaded automatically when required. Model sizes are approximate and may vary depending on quantization, precision, and downloaded files. Always review each model's license and usage restrictions before commercial deployment.

| Role | Default Model | Runs In | Approx. Download Size | Description |
|---|---|---|---|---|
| **Chat / Coding** | [`huihui_ai/qwen2.5-coder-abliterate:7b`](https://ollama.com/huihui_ai/qwen2.5-coder-abliterate) | Ollama | ~4.7 GB | Qwen2.5-Coder 7B community-modified version using abliteration to reduce refusal behavior. Alternatives: [`qwen2.5-coder:7b`](https://ollama.com/library/qwen2.5-coder), [`qwen2.5:7b`](https://ollama.com/library/qwen2.5), or [`qwen2.5:3b`](https://ollama.com/library/qwen2.5) for lighter workloads. |
| **Embeddings** | [`qwen3-embedding:0.6b`](https://ollama.com/library/qwen3-embedding) | Ollama | ~639 MB | Converts document chunks into vector embeddings for semantic search and retrieval. Supports 1,024-dimensional embeddings and multilingual retrieval. Changing the embedding model requires rebuilding the existing document index. |
| **Image Generation** | [`SG161222/RealVisXL_V5.0`](https://huggingface.co/SG161222/RealVisXL_V5.0) | Diffusers | ~6.94 GB (FP16 weights) | SDXL-based photorealistic image generation model. Alternatives: [`RealVisXL_V4.0`](https://huggingface.co/SG161222/RealVisXL_V4.0). |
| **Photo Editing** | [`timbrooks/instruct-pix2pix`](https://huggingface.co/timbrooks/instruct-pix2pix) | Diffusers | Varies | Instruction-based image editing. Allows natural-language modifications such as "add sunglasses" or "change the background" while using an existing image as input. |
| **Edit Fallback / Inpainting** | [`diffusers/stable-diffusion-xl-1.0-inpainting-0.1`](https://huggingface.co/diffusers/stable-diffusion-xl-1.0-inpainting-0.1) | Diffusers | Multi-GB | Automatically used when `EDIT_MODEL` cannot be loaded. Supports mask-based image editing, allowing selected image regions to be regenerated using text prompts. |
| **Upscaler** | [`caidas/swin2SR-realworld-sr-x4-64-bsrgan-psnr`](https://huggingface.co/caidas/swin2SR-realworld-sr-x4-64-bsrgan-psnr) | Transformers | ~48.5 MB | Swin2SR-based real-world image super-resolution model. Upscales images by 4x while improving image details and quality. |
| **Prompt Enhancer** | Uses the configured chat model | Ollama | Included in Chat Model | Converts short user requests into detailed image-generation prompts before rendering. Controlled through `PROMPT_ENHANCE`. |


---

## How it works

```mermaid
flowchart LR
    U[Browser :8600] --> A[phitzai<br/>Streamlit app]
    A -->|chat + embeddings| O[ollama<br/>chat + embed models]
    A -->|diffusers| G[(GPU<br/>image models)]
    A <--> DB[(SQLite index<br/>storage/index)]
    D[storage/documents] -->|watched, auto-indexed| A
    C[config/*.conf + .env] --> A
    M[model-init<br/>one-shot downloader] -->|HF cache| H[(storage/models)]
    H --> A
```

### Services (`docker-compose.yml`)

| Service | Purpose |
|---|---|
| `ollama` | Runs the chat and embedding models. On start it pulls `CHAT_MODEL` and `EMBED_MODEL`; its healthcheck turns healthy only after both are downloaded. |
| `model-init` | One-shot job that downloads the Hugging Face image models into `storage/models`, then exits. Safe to re-run; finished files are skipped. |
| `phitzai` | The Streamlit web app. Starts after Ollama is healthy and `model-init` has finished. |

Only port `PHITZAI_PORT` (default 8600) is published. Ollama is reachable only inside the Compose network.

### Document Q&A pipeline

1. **Extract**: [`extract.py`](phitzai/extract.py) reads PDF (with OCR for scanned pages), Word, Excel, PowerPoint, text/Markdown/HTML/RTF/EPUB, OpenDocument, images (OCR), CSV, JSON, logs and source code.
2. **Chunk**: [`chunking.py`](phitzai/chunking.py) splits text into sentence-aware, overlapping passages (`CHUNK_CHARS`, `CHUNK_OVERLAP`).
3. **Index**: [`store.py`](phitzai/store.py) saves passages, embeddings and a SQLite FTS5 keyword index in `storage/index`.
4. **Watch**: the `storage/documents` folder is the source of truth. Add or delete files there and the running app notices within seconds, with no restart.
5. **Retrieve**: *hybrid search*, which merges embedding similarity and keyword match with reciprocal rank fusion, then keeps the top `TOP_K` passages.
6. **Answer**: [`rag.py`](phitzai/rag.py) builds the prompt (system prompt + recent history + numbered SOURCES + question). The model cites sources as `[1]`, `[2]`.

**Documents are only read when you mention them** (`@report.pdf`, `@report`, `@my_notes`, or `@all`). Without a mention the AI answers from its own knowledge and touches no document.

### Image pipeline

- **Create**: prompt, then enhancer (chat model), then SDXL, then 2x upscaler, then saved PNG with metadata (prompt, seed, steps) in `storage/images`.
- **Edit photo**: *Edit* applies a change to the uploaded photo (InstructPix2Pix or inpainting). *Restyle* redraws the whole photo in a new look (SDXL image-to-image, strength slider).
- Only one image model is in GPU memory at a time. On small GPUs the chat model is unloaded while drawing and reloads on the next message.
- The first image after startup is slower while the model loads from disk.

---

## Configuration

Everything adjustable lives in the **`config/`** folder.

| File | What it controls | Takes effect |
|---|---|---|
| `config/.env` | Models, port, context size, temperature, indexing, image steps and guidance, upload limit | `docker compose up -d --build` |
| `config/chat_behavior.conf` | The AI's system prompts: `[SYSTEM_GENERAL]` (normal chat), `[SYSTEM_DOCS]` (when you use `@file` / `@all`) | next chat message, **no restart** |
| `config/image_behavior.conf` | `[NEGATIVE]`, `[SUFFIX]`, `[EDIT_NEGATIVE]` image prompts | next image, **no restart** |

### `.conf` file format
```
# lines starting with # are comments
[SYSTEM_GENERAL]
You are PhitzAI ...
(text continues, line breaks kept)

[SYSTEM_DOCS]
{SYSTEM_GENERAL}
Extra rules for answering from documents ...
```
- `[NAME]` on its own line starts a section.
- `{SYSTEM_GENERAL}` inside `[SYSTEM_DOCS]` is replaced by the general prompt. Remove it to make the docs prompt standalone.
- In `image_behavior.conf`, lines of a section are joined into **one line**, so end each line with a comma. `[SUFFIX]` is glued after your prompt, so start it with a comma.
- A missing file or section falls back to a short built-in default and logs a warning (`docker compose logs phitzai`).

### Main `.env` settings

| Variable | Default | Meaning |
|---|---|---|
| `PHITZAI_PORT` | `8600` | Port you open in the browser |
| `MAX_UPLOAD_MB` | `204800` | Per-file upload limit (200 GB, effectively unlimited) |
| `CHAT_MODEL` | `huihui_ai/qwen2.5-coder-abliterate:7b` | Ollama chat model |
| `EMBED_MODEL` | `nomic-embed-text` | Ollama embedding model |
| `NUM_CTX` | `8192` | Context window (tokens) |
| `TOP_K` | `10` | Document passages sent to the AI |
| `CHAT_TEMPERATURE` | `0.2` | 0 = precise, 1 = creative |
| `CHAT_HISTORY_MESSAGES` | `6` | Earlier messages sent with each question |
| `CONTEXT_CHAR_FACTOR` | `1.6` | Document characters allowed per context token |
| `OLLAMA_KEEP_ALIVE` | `24h` | How long models stay in memory |
| `OLLAMA_MAX_LOADED_MODELS` | `2` | Models loaded at once |
| `OLLAMA_NUM_PARALLEL` | `1` | Parallel requests per model |
| `OLLAMA_FLASH_ATTENTION` | `1` | Faster, lighter attention on supported GPUs |
| `CHUNK_CHARS` / `CHUNK_OVERLAP` | `1000` / `150` | Passage size and overlap |
| `SCAN_SECONDS` / `STABLE_SECONDS` | `4` / `2` | Folder scan interval and file-settle time |
| `OCR_LANG` | `eng` | OCR language (only `eng` is installed in the image) |
| `IMAGE_MODEL` | `SG161222/RealVisXL_V5.0` | Text-to-image model |
| `EDIT_MODEL` / `EDIT_MODEL_FALLBACK` | `timbrooks/instruct-pix2pix` / SDXL inpainting | Photo-edit model and fallback |
| `UPSCALE`, `UPSCALE_MODEL`, `UPSCALE_MAX_SIDE` | `true`, Swin2SR x2, `2432` | Upscaler on/off, model, longest-side cap |
| `PROMPT_ENHANCE` | `true` | Chat model rewrites image prompts |
| `ENHANCER_TEMPERATURE` / `ENHANCER_NUM_CTX` | `0.3` / `2048` | Prompt enhancer tuning |
| `IMAGE_STEPS`, `IMAGE_COUNT`, `IMAGE_GUIDANCE` | `0` (auto) | Force steps / images per request / prompt strength |
| `EDIT_STEPS`, `EDIT_GUIDANCE` | `0` (auto) / `7.5` | Photo-edit steps and text guidance |
| `DOWNLOAD_MODELS`, `DOWNLOAD_EDIT_MODEL` | `true` | Set `false` to skip image model downloads |
| `HF_TOKEN` | empty | Optional Hugging Face token (faster downloads) |
| `HF_HUB_OFFLINE`, `TRANSFORMERS_OFFLINE` | `0` | Set both to `1` after downloads for strict offline |

Every setting is documented inline in [`config/.env`](config/.env). Write comments on their own line, never after a value.

---

## Using phitzAI

- **Chat**: type a question. Add `@filename` (or `@all`) to answer from your documents; sources are shown under the answer.
- **Documents**: drag files in, or copy them into `storage/documents/` (subfolders work). Delete a file in either place and it leaves the AI automatically.
- **Images > Create**: describe the photo, pick Portrait / Square / Landscape.
- **Images > Edit photo**: upload a picture. *Edit* = "make it sunset", "add sunglasses". *Restyle* = "turn it into a watercolor painting", with a strength slider.

Supported documents: PDF (OCR for scans), Word (`.docx` `.doc`), Excel (`.xlsx` `.xls` `.csv` `.tsv`), PowerPoint (`.pptx` `.ppt`), text, Markdown, HTML, RTF, EPUB, OpenDocument (`.odt` `.ods` `.odp`), images (PNG/JPG/TIFF via OCR), JSON, logs and source code.

### Where your data lives
```
storage/documents/   your uploaded files
storage/index/       SQLite index (rebuildable from the documents)
storage/images/      generated and edited pictures
storage/models/      downloaded Hugging Face image models
```
Plus a Docker volume `ollama_data` for the chat and embedding models. Restarts, rebuilds and `docker compose down` keep all of it.

---

## Project structure

```
phitzai/
├── app.py                    Streamlit UI: Chat, Images, Documents, sidebar
├── phitzai/
│   ├── config.py             Reads config/.env and the .conf behavior files (hot reload)
│   ├── rag.py                @mention parsing, retrieval, prompt building
│   ├── store.py              Document index: SQLite + embeddings + FTS5, folder watcher
│   ├── extract.py            Text extraction for many file types (+ OCR)
│   ├── chunking.py           Sentence-aware passage splitting
│   ├── ollama.py             Local Ollama client: embeddings, streaming chat, warm-up
│   ├── imagegen.py           Image create / edit / restyle / upscale (Diffusers)
│   ├── download_models.py    One-shot Hugging Face model downloader (model-init)
│   └── theme.py              UI theme and icon
├── config/
│   ├── .env                  Models, ports, parameters
│   ├── chat_behavior.conf    SYSTEM_GENERAL, SYSTEM_DOCS
│   └── image_behavior.conf   NEGATIVE, SUFFIX, EDIT_NEGATIVE
├── .env -> config/.env       Link so Compose can read the port setting
├── .streamlit/config.toml    Theme and server settings
├── Dockerfile                Python 3.11, Tesseract OCR, Poppler, catdoc, PyTorch
├── docker-compose.yml        ollama + model-init + phitzai
└── requirements.txt
```

---

## Design decisions

- **Local-only.** No API keys or accounts, and documents never leave the machine. Ollama and Diffusers provide the models.
- **Documents only on `@mention`.** Retrieval never happens by accident, so your files are not silently mixed into unrelated answers, and answers stay predictable.
- **Hybrid search.** Embeddings catch meaning; keyword search catches exact names, error codes and identifiers. Reciprocal rank fusion merges them without tuning weights.
- **The folder is the source of truth.** The index is a cache. Delete a file on disk and it disappears from the AI with no restart; delete `storage/index` and it rebuilds.
- **Behavior in plain-text files.** System prompts are long and multi-line, which is awkward in `.env`. Separate `.conf` files are easy to read, diff in Git, and reload without a restart.
- **GPU auto-profile.** Image settings are picked from available VRAM so the same code runs on a 6 GB laptop GPU and a 24 GB workstation card.
- **One image model in memory at a time.** Keeps VRAM use low; switching modes reloads from the disk cache.
- **Streamlit.** One Python codebase for UI and logic keeps the project small and easy to modify.
- **Compose-only startup.** Healthchecks and `depends_on` order the services so `docker compose up -d` is the only command a user needs.

---

## Extending the project

- **New setting**: add a line to `config/.env`, one line in `phitzai/config.py` (for example `MY_THING = _int("MY_THING", 5)`), then use `config.MY_THING`.
- **New prompt**: add a `[SECTION]` to a `.conf` file, then add its name and a default in `config.py` (`_CHAT_DEFAULTS` / `_IMAGE_DEFAULTS` and the `keys` tuple).
- **New file type**: add a reader to `extract.py` that yields `(location, text)` pieces.
- **Different chat or image model**: change `CHAT_MODEL`, `IMAGE_MODEL` or `EDIT_MODEL`. Image models must be in diffusers format (a `model_index.json` with `.safetensors` weights); OpenVINO and GGUF repos do not work.
- **Tests**: `pip install -r requirements-dev.txt && python -m pytest -q`.

---

## Troubleshooting

| Problem | What to check |
|---|---|
| Chat says the model is still downloading | First start only. `docker compose logs -f ollama` |
| Images page not ready | `docker compose logs model-init` shows image model downloads |
| `could not select device driver "nvidia"` | No NVIDIA runtime. Install the NVIDIA Container Toolkit or remove the `deploy: *gpu` lines |
| Port already in use | Change `PHITZAI_PORT` in `config/.env`, then `docker compose up -d` |
| `.env` changes ignored | Run `docker compose up -d --build`; confirm the `.env` link exists (`ls -l .env`) |
| Prompt edits ignored | Check the section name and look for warnings in `docker compose logs phitzai` |
| GPU out of memory while drawing | Close other GPU programs, lower `IMAGE_STEPS`, or use a smaller model |
| Hugging Face rate-limit warning or slow download | Set `HF_TOKEN` in `config/.env` |
| Documents not indexed | Check the Documents page for the file's status and error; files must stop changing for `STABLE_SECONDS` |
| See exactly what Compose resolved | `docker compose config` |

---

## I Welcome Your Feedback and Suggestions for Improvement
