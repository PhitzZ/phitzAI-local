import io, logging, os, random, threading
from contextlib import nullcontext
import pandas as pd
import streamlit as st
from PIL import Image
from phitzai import config, imagegen, ollama, rag, theme
from phitzai.store import Index

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
st.set_page_config(page_title="phitzAI", page_icon=theme.favicon(), layout="centered")
theme.apply()
S = st.session_state


@st.cache_resource
def boot() -> Index:
    idx = Index(ollama.embed_docs, ollama.embed_query)
    idx.start()
    threading.Thread(target=ollama.warm_forever, daemon=True).start()
    return idx


IDX = boot()


def ready_files() -> list:
    return [f["path"] for f in IDX.list_files() if f["status"] == "ready"]


def save_uploads(files) -> int:
    config.DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for f in files:
        name = os.path.basename(f.name).strip() or "upload"
        tmp = config.DOCS_DIR / f".{name}.part"
        with open(tmp, "wb") as out:
            out.write(f.getbuffer())
        os.replace(tmp, config.DOCS_DIR / name)
    IDX.kick()
    return len(files)


# --- chat
def chat_page():
    S.setdefault("msgs", [])
    hero = st.empty()
    if not S["msgs"]:
        with hero.container():
            S.setdefault("quote", random.choice(config.quotes()))      # one random quote per session
            theme.hero("how can I help you today?" if ready_files() else "",
                       quote=S["quote"] if config.SHOW_QUOTE else "")
    for m in S["msgs"]:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("sources"):
                show_sources(m["sources"])
    q = st.chat_input("enter command...")
    if not q:
        return
    hero.empty()
    history = list(S["msgs"])
    S["msgs"].append({"role": "user", "content": q})
    with st.chat_message("user"):
        st.markdown(q)
    with st.chat_message("assistant"):
        mentions = "@" in q
        with (st.spinner("Reading your documents...") if mentions else nullcontext()):
            if mentions:
                IDX.sync()
            r = rag.retrieve(IDX, q, history, config.TOP_K)
        if r.grounded:
            st.caption("Using " + ("all documents" if not r.files else ", ".join(f"`{f}`" for f in r.files)))
        elif mentions:
            tips = rag.suggest(q, ready_files())
            if tips:
                st.caption("No document matched. Did you mean " + " or ".join(f"`{t}`" for t in tips) + "?")
        msgs = rag.build_messages(r.question, history, r.hits, r.grounded)
        note = st.empty()
        note.markdown(theme.thinking(("reading your documents", "connecting the dots", "writing the answer") if r.grounded
                                     else ("thinking", "working it out", "writing the answer")), unsafe_allow_html=True)

        def stream():
            first = True
            for tok in ollama.chat_stream(msgs):
                if first:
                    note.empty(); first = False
                yield tok
        try:
            text = st.write_stream(stream())
        except ollama.OllamaError as e:
            note.empty(); text = f"The AI engine needs a moment: {e}"; st.warning(text)
        if r.hits:
            show_sources(r.hits)
    S["msgs"].append({"role": "assistant", "content": text, "sources": r.hits})


def show_sources(hits):
    with st.expander(f"Sources ({len(hits)})", icon=":material/menu_book:"):
        for i, h in enumerate(hits, 1):
            st.markdown(f"**[{i}] {rag.label(h)}**")
            st.caption(h["text"][:700] + ("..." if len(h["text"]) > 700 else ""))


# ---- images
def run_image_job(p, job, ratio: str = "1/1") -> list:
    """Runs an image job with an animated loader, giving the GPU to the image model while it works."""
    bar = st.empty()

    def show(f, t):
        bar.markdown(theme.image_loader(f, t, ratio), unsafe_allow_html=True)
    show(0.0, "Starting...")
    if p["free_chat"]:
        ollama.unload_chat()                             # give the GPU to the image model; chat reloads by itself later
    fresh = []
    try:
        fresh = job(show)
    except Exception as e:
        st.error(f"Could not create the image: {e}", icon=":material/error:")
    bar.empty()
    if p["free_chat"]:
        threading.Thread(target=ollama.warm_chat, daemon=True).start()
    return fresh


def create_section(p) -> list:
    with st.form("imgform", border=False):
        prompt = st.text_area("Prompt", placeholder="Describe the photo you want...", height=110, label_visibility="collapsed")
        c = st.columns([3, 1], vertical_alignment="center")
        shape = c[0].segmented_control("Shape", imagegen.SHAPES, default="Portrait", label_visibility="collapsed") or "Portrait"
        go = c[1].form_submit_button("Create", type="primary", width="stretch")
    if go and prompt.strip():
        w, h = imagegen.size_for(shape, p["scale"])
        return run_image_job(p, lambda say: imagegen.generate(prompt.strip(), shape, progress=say), ratio=f"{w}/{h}")
    return []


def edit_section(p) -> list:
    up = st.file_uploader("Photo to edit", type=["png", "jpg", "jpeg", "webp"], key="edit_up", label_visibility="collapsed")
    if not up:
        st.caption("Upload a photo, then describe the change: \u201cmake it sunset\u201d, \u201cadd sunglasses\u201d, "
                   "\u201cturn it into a watercolor painting\u201d.")
        return []
    try:
        src = Image.open(io.BytesIO(up.getvalue())); src.load()
    except Exception:
        st.error("That file could not be read as an image.", icon=":material/error:")
        return []
    how = st.segmented_control("How", imagegen.EDIT_HOW, default="Edit", label_visibility="collapsed", key="edit_how") or "Edit"
    st.caption("Edit changes only what you describe." if how == "Edit" else "Restyle redraws the whole photo in the look you describe.")
    with st.form("editform", border=False):
        placeholder = "What should change? e.g. make it sunset" if how == "Edit" else "Describe the new look, e.g. oil painting, golden hour"
        instr = st.text_area("Instruction", placeholder=placeholder, height=90, label_visibility="collapsed")
        c = st.columns([3, 1], vertical_alignment="center")
        if how == "Edit":
            amount = c[0].slider("Stay close to the original", 1.0, 2.5, 1.5, 0.1, help="Higher keeps more of the original photo; lower lets the edit be bolder.")
        else:
            amount = c[0].slider("How much to change", 0.2, 0.9, 0.55, 0.05, help="Higher redraws more of the photo; lower keeps it closer to the original.")
        go = c[1].form_submit_button("Apply", type="primary", width="stretch")
    if not (go and instr.strip()):
        st.image(src, caption="Original", width="stretch")
        return []
    fresh = run_image_job(p, lambda say: imagegen.edit(src, instr.strip(), how, amount, progress=say), ratio=f"{src.width}/{src.height}")
    cols = st.columns(1 + max(len(fresh), 1))
    cols[0].image(src, caption="Original", width="stretch")
    for col, path in zip(cols[1:], fresh):
        col.image(str(path), caption="Result", width="stretch")
    return fresh


def images_page():
    tab = S.get("img_tab") or "Create"
    theme.hero("describe the image to generate" if tab == "Create" else "upload a photo and tell me what to change", compact=True)
    if not imagegen.available():
        st.error("Image libraries are missing. Run `docker compose up -d --build`.", icon=":material/error:")
        return
    p = imagegen.profile()
    st.write("")
    tab = st.segmented_control("Mode", ["Create", "Edit photo"], default="Create", key="img_tab", label_visibility="collapsed",
                               format_func=lambda x: {"Create": ":material/auto_awesome: Create", "Edit photo": ":material/brush: Edit photo"}[x]) or "Create"
    fresh = create_section(p) if tab == "Create" else edit_section(p)
    if tab == "Create" and fresh:
        cols = st.columns(len(fresh))
        for col, path in zip(cols, fresh):
            col.image(str(path), width="stretch")

    old = [x for x in imagegen.list_images() if x not in fresh]
    if old:
        st.write(""); st.subheader("Image Generated")
        cols = st.columns(3)
        for i, path in enumerate(old):
            with cols[i % 3]:
                st.image(str(path), width="stretch")
                b = st.columns(2)
                b[0].download_button("", path.read_bytes(), file_name=path.name, mime="image/png", key=f"dl{path.name}", icon=":material/download:", width="stretch")
                if b[1].button("", key=f"rm{path.name}", icon=":material/delete:", width="stretch"):
                    imagegen.delete_image(path.name); st.rerun()


# ---- documents
def docs_page():
    st.title("Documents")
    st.caption("Stored on your machine. In the chat, mention a file with @filename, or use @all.")
    S.setdefault("up_n", 0)
    up = st.file_uploader("Add documents", accept_multiple_files=True, key=f"up{S['up_n']}", label_visibility="collapsed")
    if up:
        n = save_uploads(up); S["up_n"] += 1; st.toast(f"{n} file(s) added.", icon=":material/check:"); st.rerun()

    busy_now = IDX.busy()

    @st.fragment(run_every=2 if busy_now else None)
    def table():
        rows = IDX.list_files()
        if not rows:
            return

        def state(r):
            if r["status"] == "ready": return "Ready"
            if r["status"] == "indexing": return f"Indexing {100 * r['done'] // max(r['n_chunks'], 1)}%"
            if r["status"] == "pending": return "Queued"
            if r["status"] == "waiting": return "Waiting for AI engine"
            return "Needs attention"
        df = pd.DataFrame([{"File": r["path"], "Mention as": "@" + r["path"].rsplit("/", 1)[-1], "Status": state(r),
                            "Note": r["error"] or ""} for r in rows])
        ev = st.dataframe(df, hide_index=True, on_select="rerun", selection_mode="multi-row", key="doclist", width="stretch")
        c = st.columns([1, 1, 3])
        sel = ev.selection.rows
        if c[0].button("Delete", icon=":material/delete:", disabled=not sel):
            for i in sel:
                IDX.delete_file(rows[i]["path"])
            st.rerun()
        if any(r["status"] == "failed" for r in rows) and c[1].button("Retry", icon=":material/refresh:"):
            IDX.retry_failed(); st.rerun()
        if S.get("_was_busy") and not IDX.busy():
            S["_was_busy"] = False; st.rerun()
        S["_was_busy"] = IDX.busy()
    table()


PAGES = [st.Page(chat_page, title="Chat", url_path="chat", default=True),
         st.Page(images_page, title="Images", url_path="images"),
         st.Page(docs_page, title="Documents", url_path="documents")]
pg = st.navigation(PAGES, position="hidden")

# ---- sidebar (runs after the pages exist)
def sidebar():
    with st.sidebar:
        st.markdown(theme.brand(), unsafe_allow_html=True)
        st.page_link(PAGES[0], icon=":material/chat_bubble:")
        st.page_link(PAGES[1], icon=":material/image:")
        st.page_link(PAGES[2], icon=":material/folder:")
        if st.button("New session", icon=":material/add:", width="stretch"):
            S["msgs"] = []; S.pop("quote", None); st.rerun()
        s = ollama.status()
        chat_ok = s["server"] and s["chat"]
        edit_repo = imagegen.edit_repo()

        def img_state(repo, downloads=True):
            return "ready" if imagegen.model_ready(repo) else ("load" if downloads and config.DOWNLOAD_MODELS else "off")
        st.markdown(theme.models_panel([
            ("chat", "CHAT MODEL", config.CHAT_MODEL, "ready" if chat_ok else "load"),
            ("edit", "EDIT MODEL", edit_repo, img_state(edit_repo, config.DOWNLOAD_EDIT_MODEL)),
            ("image", "IMAGE MODEL", config.IMAGE_MODEL, img_state(config.IMAGE_MODEL)),
        ]), unsafe_allow_html=True)
        ready = ready_files()
        if ready:
            with st.expander("Mention a file", icon=":material/alternate_email:"):
                st.code("@all", language=None)
                for f in ready[:30]:
                    st.code("@" + f.rsplit("/", 1)[-1], language=None)
                if len(ready) > 30:
                    st.caption(f"+ {len(ready) - 30} more in Documents")
        st.markdown(theme.side_foot(), unsafe_allow_html=True)


sidebar()
pg.run()