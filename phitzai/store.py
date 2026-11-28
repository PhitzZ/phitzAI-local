from __future__ import annotations
import logging, os, re, sqlite3, threading, time
from contextlib import contextmanager
from pathlib import Path
import numpy as np
from . import config
from .chunking import chunk_pieces
from .extract import extract, Unsupported

log = logging.getLogger("phitzai")

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, size INTEGER, mtime_ns INTEGER, status TEXT,
  error TEXT DEFAULT '', n_chunks INTEGER DEFAULT 0, done INTEGER DEFAULT 0, indexed_at REAL);
CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT, idx INTEGER,
  location TEXT, text TEXT, emb BLOB);
CREATE INDEX IF NOT EXISTS ix_chunks_path ON chunks(path);
"""
_IGNORED_SUFFIX = (".part", ".tmp", ".crdownload", ".swp", ".lock")
_STOP = set("the a an and or of to in on for is are was were be by with at from as it this that what which who how "
            "when where why do does did can could should would about into your you me my i we our their there than".split())


class Index:
    def __init__(self, embed_docs, embed_query, embed_model=None, docs_dir=None, db_path=None):
        self.docs = Path(docs_dir or config.DOCS_DIR); self.db_path = Path(db_path or config.DB_PATH)
        self.docs.mkdir(parents=True, exist_ok=True); self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.embed_docs, self.embed_query = embed_docs, embed_query
        self.embed_model = embed_model or config.EMBED_MODEL
        self._lock = threading.RLock(); self._sync_lock = threading.Lock(); self._kick = threading.Event()
        self._ver, self._cache_ver, self._mat, self._ids, self._paths = 0, -1, None, None, None
        self.fts = True
        self._init_db()

    @contextmanager
    def _tx(self):
        c = sqlite3.connect(self.db_path, timeout=60); c.row_factory = sqlite3.Row
        try:
            c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA synchronous=NORMAL")
            yield c
            c.commit()
        finally:
            c.close()

    def _init_db(self):
        with self._tx() as c:
            c.executescript(SCHEMA)
            try:
                c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(text, tokenize='unicode61 remove_diacritics 2')")
            except sqlite3.OperationalError:
                self.fts = False
            row = c.execute("SELECT v FROM meta WHERE k='embed_model'").fetchone()
            if row and row["v"] != self.embed_model:      # different embedding model -> rebuild from the files
                c.execute("DELETE FROM chunks"); c.execute("DELETE FROM files")
                if self.fts:
                    c.execute("DELETE FROM fts")
            c.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('embed_model',?)", (self.embed_model,))

    def _scan(self):
        disk, unstable, now = {}, set(), time.time()
        for root, dirs, files in os.walk(self.docs, followlinks=True):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files:
                if f.startswith((".", "~$")) or f.lower().endswith(_IGNORED_SUFFIX):
                    continue
                p = Path(root) / f
                try:
                    st = p.stat()
                except OSError:
                    continue
                rel = p.relative_to(self.docs).as_posix()
                disk[rel] = (st.st_size, st.st_mtime_ns)
                if now - st.st_mtime < config.STABLE_SECONDS:
                    unstable.add(rel)
        return disk, unstable

    def sync(self) -> bool:
        if not self._sync_lock.acquire(blocking=False):
            return False
        try:
            disk, unstable = self._scan()
            with self._tx() as c:
                rows = {r["path"]: r for r in c.execute("SELECT path,size,mtime_ns,status FROM files")}
            for p in set(rows) - set(disk):
                self._remove(p)
            todo = []
            for p, sig in disk.items():
                r = rows.get(p)
                if r is None or (r["size"], r["mtime_ns"]) != sig:
                    with self._tx() as c:
                        c.execute("INSERT INTO files(path,size,mtime_ns,status,error,done,n_chunks) VALUES(?,?,?,'pending','',0,0) "
                                  "ON CONFLICT(path) DO UPDATE SET size=excluded.size, mtime_ns=excluded.mtime_ns, "
                                  "status='pending', error='', done=0, n_chunks=0", (p, *sig))
                    todo.append(p)
                elif r["status"] in ("pending", "waiting", "indexing"):
                    todo.append(p)
            for p in todo:
                if p in unstable:
                    continue
                if not self._index_file(p, disk[p]):
                    break                                   # AI engine not ready: retry on the next pass
            return True
        finally:
            self._sync_lock.release()

    def _set(self, path, **kw):
        with self._tx() as c:
            c.execute(f"UPDATE files SET {','.join(k + '=?' for k in kw)} WHERE path=?", (*kw.values(), path))

    def _index_file(self, rel, sig) -> bool:
        from .ollama import OllamaError
        self._set(rel, status="indexing", error="", done=0)
        try:
            chunks = list(chunk_pieces(extract(self.docs / rel)))
            if not chunks:
                raise Unsupported("No readable text found in this file")
            self._set(rel, n_chunks=len(chunks))
            name = Path(rel).name; vecs = []
            for i in range(0, len(chunks), config.EMBED_BATCH):
                batch = chunks[i:i + config.EMBED_BATCH]
                v = np.asarray(self.embed_docs([f"{name}\n{t}" for _, t in batch]), dtype=np.float32)
                v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)
                vecs.append(v); self._set(rel, done=min(i + len(batch), len(chunks)))
            mat = np.vstack(vecs)
            with self._lock, self._tx() as c:
                self._delete_rows(c, rel)
                for n, ((loc, text), vec) in enumerate(zip(chunks, mat)):
                    cur = c.execute("INSERT INTO chunks(path,idx,location,text,emb) VALUES(?,?,?,?,?)",
                                    (rel, n, loc, text, vec.tobytes()))
                    if self.fts:
                        c.execute("INSERT INTO fts(rowid,text) VALUES(?,?)", (cur.lastrowid, f"{name} {text}"))
                c.execute("UPDATE files SET status='ready', error='', done=?, n_chunks=?, size=?, mtime_ns=?, indexed_at=? WHERE path=?",
                          (len(chunks), len(chunks), sig[0], sig[1], time.time(), rel))
                self._ver += 1
            return True
        except OllamaError as e:
            self._set(rel, status="waiting", error=str(e)[:200]); return False
        except FileNotFoundError:
            self._remove(rel); return True
        except Unsupported as e:
            self._set(rel, status="failed", error=str(e)[:300]); return True
        except Exception as e:
            log.exception("indexing failed: %s", rel)
            self._set(rel, status="failed", error=f"{type(e).__name__}: {e}"[:300]); return True

    def _delete_rows(self, c, rel):
        if self.fts:
            c.execute("DELETE FROM fts WHERE rowid IN (SELECT id FROM chunks WHERE path=?)", (rel,))
        c.execute("DELETE FROM chunks WHERE path=?", (rel,))

    def _remove(self, rel):
        with self._lock, self._tx() as c:
            self._delete_rows(c, rel); c.execute("DELETE FROM files WHERE path=?", (rel,)); self._ver += 1

    def start(self):
        threading.Thread(target=self._loop, daemon=True, name="phitzai-indexer").start()

    def _loop(self):
        while True:
            try:
                self.sync()
            except Exception:
                log.exception("sync error")
            self._kick.wait(config.SCAN_SECONDS); self._kick.clear()

    def kick(self):
        self._kick.set()

    def list_files(self) -> list:
        with self._tx() as c:
            return [dict(r) for r in c.execute("SELECT * FROM files ORDER BY path COLLATE NOCASE")]

    def busy(self) -> bool:
        with self._tx() as c:
            return c.execute("SELECT 1 FROM files WHERE status IN ('pending','indexing','waiting') LIMIT 1").fetchone() is not None

    def stats(self) -> dict:
        with self._tx() as c:
            f = c.execute("SELECT COUNT(*) n FROM files WHERE status='ready'").fetchone()["n"]
            ch = c.execute("SELECT COUNT(*) n FROM chunks").fetchone()["n"]
        return {"documents": f, "passages": ch}

    def _safe(self, rel) -> Path:
        p = (self.docs / rel).resolve()
        if self.docs.resolve() not in p.parents:
            raise ValueError("path outside the documents folder")
        return p

    def delete_file(self, rel):
        p = self._safe(rel)
        if p.exists():
            p.unlink()
        self._remove(rel)

    def retry_failed(self):
        with self._tx() as c:
            c.execute("UPDATE files SET status='pending', error='' WHERE status='failed'")
        self.kick()

    def _matrix(self):
        with self._lock:
            if self._cache_ver != self._ver or self._mat is None:
                ids, paths, vecs = [], [], []
                with self._tx() as c:
                    for r in c.execute("SELECT id,path,emb FROM chunks"):
                        ids.append(r["id"]); paths.append(r["path"]); vecs.append(np.frombuffer(r["emb"], dtype=np.float32))
                self._ids = np.array(ids, dtype=np.int64); self._paths = np.array(paths, dtype=object)
                self._mat = np.vstack(vecs) if vecs else np.zeros((0, 1), np.float32)
                self._cache_ver = self._ver
            return self._mat, self._ids, self._paths

    def search(self, query: str, k: int = 6, only=None) -> list:
        only = set(only) if only else None
        mat, ids, paths = self._matrix(); ranks = {}
        if len(ids):
            try:
                q = np.asarray(self.embed_query(query), dtype=np.float32); q /= max(np.linalg.norm(q), 1e-9)
                if q.shape[0] == mat.shape[1]:
                    scores = mat @ q
                    if only:
                        scores = np.where(np.isin(paths, list(only)), scores, -9.0)
                    for r, i in enumerate(np.argsort(-scores)[:40]):
                        if scores[i] > -9.0:
                            ranks[int(ids[i])] = ranks.get(int(ids[i]), 0) + 1 / (60 + r)
            except Exception:
                pass                                         # keyword search still works while the AI engine starts
        if self.fts:
            toks = [t for t in re.findall(r"\w{2,}", query.lower()) if t not in _STOP][:30]
            if toks:
                try:
                    with self._tx() as c:
                        rows = c.execute("SELECT f.rowid rid, c.path FROM fts f JOIN chunks c ON c.id=f.rowid "
                                         "WHERE fts MATCH ? ORDER BY rank LIMIT 200", (" OR ".join(f'"{t}"' for t in toks),)).fetchall()
                    r = 0
                    for row in rows:
                        if only and row["path"] not in only:
                            continue
                        ranks[row["rid"]] = ranks.get(row["rid"], 0) + 1 / (60 + r); r += 1
                        if r >= 40:
                            break
                except sqlite3.OperationalError:
                    pass
        top = sorted(ranks, key=ranks.get, reverse=True)[:k]
        return self._fetch(top, ranks)

    def _fetch(self, ids, ranks=None) -> list:
        if not ids:
            return []
        with self._tx() as c:
            rows = {r["id"]: r for r in c.execute(f"SELECT id,path,location,text FROM chunks WHERE id IN ({','.join('?' * len(ids))})", ids)}
        return [{"id": i, "file": rows[i]["path"], "location": rows[i]["location"], "text": rows[i]["text"],
                 "score": (ranks or {}).get(i, 0.0)} for i in ids if i in rows]

    def sample(self, rel: str, n: int = 10) -> list:
        with self._tx() as c:
            ids = [r["id"] for r in c.execute("SELECT id FROM chunks WHERE path=? ORDER BY idx", (rel,))]
        if len(ids) > n:
            ids = [ids[int(j * (len(ids) - 1) / (n - 1))] for j in range(n)] if n > 1 else ids[:1]
        return self._fetch(ids)
