from __future__ import annotations
import csv, html, itertools, re, subprocess, zipfile
from html.parser import HTMLParser
from pathlib import Path
from . import config


class Unsupported(Exception):
    pass


IMAGE_EXT = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".gif"}


def _encoding(path: Path) -> str:
    with open(path, "rb") as f:
        raw = f.read(65536)
    if b"\0" in raw[:4096] and not raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise Unsupported("Binary file format that phitzAI cannot read as text")
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return "utf-16"
    try:
        raw.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError as e:
        truncated_read = len(raw) >= 65536 and e.start > len(raw) - 4  
        return "utf-8" if truncated_read else "cp1252"


def _plain(path: Path):
    buf, size = [], 0
    with open(path, encoding=_encoding(path), errors="replace", newline=None) as f:
        for line in f:
            buf.append(line); size += len(line)
            if size >= 200_000:
                yield "", "".join(buf); buf, size = [], 0
    if buf:
        yield "", "".join(buf)


def _table_blocks(rows, label="", block=40):
    header, buf, n, yielded = None, [], 0, False
    for r in rows:
        r = [("" if v is None else str(v).strip())[:500] for v in r]
        if not any(r):
            continue
        n += 1
        if header is None:
            header = r; continue
        buf.append(" | ".join(f"{h or f'col{j + 1}'}: {v}" for j, (h, v) in
                              enumerate(itertools.zip_longest(header, r, fillvalue="")) if v))
        if len(buf) >= block:
            yield f"{label}rows {n - len(buf) + 1}-{n}", "\n".join(buf); buf, yielded = [], True
    if buf:
        yield f"{label}rows {n - len(buf) + 1}-{n}", "\n".join(buf)
    elif header and not yielded:
        yield label.strip(), " | ".join(header)


class _Html(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True); self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "head"):
            self.skip += 1
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript", "head"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def _html_text(s: str) -> str:
    p = _Html(); p.feed(s)
    return re.sub(r"\n\s*\n+", "\n\n", "".join(p.out)).strip()


def _pdf(path: Path):
    from pypdf import PdfReader
    r = PdfReader(str(path))
    if r.is_encrypted:
        try:
            r.decrypt("")
        except Exception:
            raise Unsupported("Password-protected PDF")
    got = 0
    for i, page in enumerate(r.pages, 1):
        try:
            t = (page.extract_text() or "").strip()
        except Exception:
            t = ""
        if len(t) < 20:
            t = _ocr_pdf_page(path, i) or t
        if t:
            got += 1; yield f"p. {i}", t
    if not got:
        raise Unsupported("No readable text found in this PDF")


def _ocr_pdf_page(path: Path, page: int) -> str:
    try:
        import pytesseract
        from pdf2image import convert_from_path
        imgs = convert_from_path(str(path), dpi=200, first_page=page, last_page=page)
        return "\n".join(pytesseract.image_to_string(im, lang=config.OCR_LANG) for im in imgs).strip()
    except Exception:
        return ""


def _docx(path: Path):
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(str(path)); out, size = [], 0
    for el in d.element.body.iterchildren():
        tag = el.tag.rsplit("}", 1)[-1]; piece = ""
        if tag == "p":
            p = Paragraph(el, d); piece = p.text.strip()
            try:
                if piece and (p.style.name or "").lower().startswith("heading"):
                    piece = "# " + piece
            except Exception:
                pass
        elif tag == "tbl":
            rows = []
            for row in Table(el, d).rows:
                cells = []
                for c in row.cells:
                    t = c.text.strip().replace("\n", " ")
                    if not cells or cells[-1] != t:
                        cells.append(t)
                rows.append(" | ".join(cells))
            piece = "\n".join(rows)
        if piece:
            out.append(piece); size += len(piece)
        if size > 50_000:
            yield "", "\n\n".join(out); out, size = [], 0
    if out:
        yield "", "\n\n".join(out)


def _pptx(path: Path):
    from pptx import Presentation
    for i, slide in enumerate(Presentation(str(path)).slides, 1):
        parts = []
        for sh in slide.shapes:
            if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
                t = sh.text_frame.text.strip()
                if t:
                    parts.append(t)
            if getattr(sh, "has_table", False) and sh.has_table:
                parts += [" | ".join(c.text.strip() for c in row.cells) for row in sh.table.rows]
        if slide.has_notes_slide:
            n = slide.notes_slide.notes_text_frame.text.strip()
            if n:
                parts.append("Notes: " + n)
        if parts:
            yield f"slide {i}", "\n".join(parts)


def _xlsx(path: Path):
    from openpyxl import load_workbook
    wb = load_workbook(str(path), read_only=True, data_only=True)
    try:
        for ws in wb.worksheets:
            yield from _table_blocks(ws.iter_rows(values_only=True), f"{ws.title} ")
    finally:
        wb.close()


def _csv(path: Path):
    csv.field_size_limit(10 ** 9)
    with open(path, encoding=_encoding(path), errors="replace", newline="") as f:
        head = f.read(8192); f.seek(0)
        try:
            dialect = csv.Sniffer().sniff(head, delimiters=",;\t|")
        except Exception:
            dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
        yield from _table_blocks(csv.reader(f, dialect))


def _html_file(path: Path):
    yield "", _html_text(Path(path).read_text(encoding=_encoding(path), errors="replace"))


def _rtf(path: Path):
    from striprtf.striprtf import rtf_to_text
    yield "", rtf_to_text(Path(path).read_text(encoding="latin-1", errors="replace"))


def _epub(path: Path):
    with zipfile.ZipFile(path) as z:
        for n in sorted(x for x in z.namelist() if x.lower().endswith((".xhtml", ".html", ".htm"))):
            t = _html_text(z.read(n).decode("utf-8", "replace"))
            if t:
                yield Path(n).stem, t


def _odf(path: Path):
    with zipfile.ZipFile(path) as z:
        x = z.read("content.xml").decode("utf-8", "replace")
    x = re.sub(r"</text:(p|h)>|<text:line-break/>|</table:table-row>", "\n", x)
    yield "", html.unescape(re.sub(r"<[^>]+>", " ", x))


def _legacy(path: Path):
    tool = {".doc": ["catdoc", "-w"], ".xls": ["xls2csv"], ".ppt": ["catppt"]}[path.suffix.lower()]
    try:
        out = subprocess.run(tool + [str(path)], capture_output=True, timeout=300).stdout.decode("utf-8", "replace")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        raise Unsupported("Legacy Office format; save it as .docx / .xlsx / .pptx")
    if not out.strip():
        raise Unsupported("No readable text found in this file")
    yield "", out


def _image(path: Path):
    try:
        import pytesseract
        from PIL import Image, ImageSequence
    except ImportError:
        raise Unsupported("Image text recognition (OCR) is not installed")
    got = False
    with Image.open(path) as im:
        for i, frame in enumerate(ImageSequence.Iterator(im), 1):
            t = pytesseract.image_to_string(frame.convert("RGB"), lang=config.OCR_LANG).strip()
            if t:
                got = True; yield (f"page {i}" if getattr(im, "n_frames", 1) > 1 else ""), t
    if not got:
        raise Unsupported("No text found in this image")


_BY_EXT = {".pdf": _pdf, ".docx": _docx, ".pptx": _pptx, ".xlsx": _xlsx, ".xlsm": _xlsx, ".csv": _csv, ".tsv": _csv,
           ".html": _html_file, ".htm": _html_file, ".xhtml": _html_file, ".rtf": _rtf, ".epub": _epub,
           ".odt": _odf, ".ods": _odf, ".odp": _odf, ".doc": _legacy, ".xls": _legacy, ".ppt": _legacy}


def extract(path):
    path = Path(path); ext = path.suffix.lower()
    fn = _image if ext in IMAGE_EXT else _BY_EXT.get(ext, _plain)
    try:
        yield from fn(path)
    except Unsupported:
        raise
    except zipfile.BadZipFile:
        raise Unsupported("File looks damaged or is not a valid %s file" % ext.lstrip("."))
    except ImportError as e:
        raise Unsupported(f"Missing reader library: {e.name}")
