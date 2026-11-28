from __future__ import annotations
import difflib, re
from typing import NamedTuple
from . import config

def _system(grounded: bool) -> list:
    b = config.chat_behavior()
    text = b["SYSTEM_DOCS"] if grounded else b["SYSTEM_GENERAL"]
    return [{"role": "system", "content": text}] if text.strip() else []


_SUMMARY = re.compile(r"\b(summar\w*|overview|tl;?dr|gist|main points|key points|what is (this|the) (file|document|pdf|report)|"
    
                      r"what('s| is) .{0,30} about)\b", re.I)
_ALL = re.compile(r"(?<![\w@])@all(?!\w)", re.I)
_AT_TOKEN = re.compile(r"(?<![\w@])@([^\s@]+)")


class Mentions(NamedTuple):
    question: str     
    files: list      
    all_docs: bool    


class Retrieval(NamedTuple):
    hits: list
    files: list       
    question: str     
    grounded: bool    


def _aliases(path: str) -> list:
    base = path.rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0] if "." in base else base
    out = {path, base, stem}
    out |= {a.replace(" ", "_") for a in list(out)} | {a.replace(" ", "-") for a in list(out)}
    return [a for a in out if len(a) >= 2]


def parse_mentions(question: str, files: list) -> Mentions:
    amap: dict = {}
    for f in files:
        for a in _aliases(f):
            amap.setdefault(a.lower(), []).append(f)
    text, found = question, []
    for alias in sorted(amap, key=len, reverse=True):         
        pat = re.compile(r"(?<![\w@])@" + re.escape(alias) + r"(?!\w)", re.I)
        if pat.search(text):
            for f in amap[alias]:
                if f not in found:
                    found.append(f)
            text = pat.sub(lambda m: m.group(0)[1:], text)
    use_all = bool(_ALL.search(text))
    if use_all:
        text = _ALL.sub("all my documents", text)
    return Mentions(text, found, use_all)


def suggest(question: str, files: list) -> list:
    names = {f.rsplit("/", 1)[-1].lower(): f.rsplit("/", 1)[-1] for f in files}
    out = []
    for tok in _AT_TOKEN.findall(parse_mentions(question, files).question):
        t = tok.rstrip(".,;:!?)\"'").lower()
        if len(t) < 2:
            continue
        near = [n for low, n in names.items() if low.startswith(t)] or \
               [names[m] for m in difflib.get_close_matches(t, list(names), 1, 0.6)]
        if near and f"@{near[0]}" not in out:
            out.append(f"@{near[0]}")
    return out


def retrieve(index, question: str, history: list, k: int) -> Retrieval:
    ready = [f["path"] for f in index.list_files() if f["status"] == "ready"]
    m = parse_mentions(question, ready) if ready else Mentions(question, [], False)
    if not m.files and not m.all_docs:
        return Retrieval([], [], question, False)              
    files = [] if m.all_docs else m.files                    
    if _SUMMARY.search(m.question):
        targets = files or (ready if len(ready) <= 8 else [])
        if targets:
            per = max(2, 12 // len(targets)); hits = []
            for f in targets:
                hits += index.sample(f, per)
            return Retrieval(hits, files, m.question, True)
    query = m.question
    if len(query.split()) < 7 and history:
        prev = [re.sub(r"(?<![\w@])@(?=\S)", "", h["content"]) for h in history if h["role"] == "user"]
        if prev:
            query = prev[-1] + " " + query
    return Retrieval(index.search(query, k, files or None), files, m.question, True)


def label(h: dict) -> str:
    return f"{h['file']} ({h['location']})" if h.get("location") else h["file"]


def build_messages(question: str, history: list, hits: list, grounded: bool | None = None, max_chars: int | None = None) -> list:
    grounded = bool(hits) if grounded is None else grounded
    past = [{"role": m["role"], "content": m["content"]} for m in history[-config.HISTORY_MESSAGES:]] if config.HISTORY_MESSAGES > 0 else []
    if not grounded:
        return _system(False) + past + [{"role": "user", "content": question}]
    max_chars = max_chars or int(config.NUM_CTX * config.CONTEXT_CHAR_FACTOR)
    blocks, used = [], 0
    for i, h in enumerate(hits, 1):
        b = f"[{i}] {label(h)}\n{h['text']}"
        if used + len(b) > max_chars and blocks:
            break
        blocks.append(b); used += len(b)
    src = "\n\n".join(blocks) if blocks else "(no matching passages found in the mentioned documents)"
    return _system(True) + past + [{"role": "user", "content": f"SOURCES:\n{src}\n\nQUESTION: {question}"}]
