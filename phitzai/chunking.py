from __future__ import annotations
import re
from . import config

_SENT = re.compile(r"(?<=[.!?\u3002])\s+")


def _split_long(s: str, size: int) -> list:
    parts = []
    for sent in _SENT.split(s):
        while len(sent) > size:
            cut = sent.rfind(" ", 0, size)
            cut = cut if cut > size // 2 else size
            parts.append(sent[:cut]); sent = sent[cut:].lstrip()
        if sent:
            parts.append(sent)
    return parts


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list:
    size = size or config.CHUNK_CHARS; overlap = config.CHUNK_OVERLAP if overlap is None else overlap
    text = re.sub(r"[ \t]+", " ", text.replace("\r", "")); text = re.sub(r"\n{3,}", "\n\n", text).strip()
    units = []
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if para:
            units.extend(_split_long(para, size) if len(para) > size else [para])
    out, cur = [], ""
    for u in units:
        if cur and len(cur) + len(u) + 2 > size:
            out.append(cur)
            tail = cur[-overlap:] if overlap else ""
            sp = tail.find(" "); cur = tail[sp + 1:] if sp >= 0 else ""
        cur = (cur + "\n\n" + u) if cur else u
    if cur.strip():
        out.append(cur)
    return [c.strip() for c in out if len(c.strip()) >= 3]


def chunk_pieces(pieces, size=None, overlap=None):
    for loc, text in pieces:
        for c in chunk_text(text, size, overlap):
            yield loc, c
