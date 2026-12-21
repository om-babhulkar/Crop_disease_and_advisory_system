"""Tiny dependency-free RAG: TF-IDF retrieval over verified documents in knowledge_base/.
File format (.md/.txt): header lines  Source: ... / URL: ... / Crop: cotton|soybean|all , blank line, body.
Files starting with '_' are ignored."""
import math
import re
from collections import Counter
from pathlib import Path

TOKEN = re.compile(r"[a-z0-9\u0900-\u097f]+")
STOP = set("the a an of and or to in is are for on with by as at from this that it be can".split())


def tokenize(text):
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP and len(t) > 1]


class KnowledgeBase:
    def __init__(self, folder):
        self.folder = Path(folder)
        self._sig, self.chunks, self.idf = None, [], {}

    def _signature(self):
        return tuple(sorted((str(p), p.stat().st_mtime) for p in self._files()))

    def _files(self):
        if not self.folder.is_dir():
            return []
        return [p for p in self.folder.rglob("*") if p.suffix.lower() in (".md", ".txt")
                and not p.name.startswith("_") and p.name.lower() != "readme.md"]

    def _load(self):
        sig = self._signature()
        if sig == self._sig:
            return
        self._sig, self.chunks = sig, []
        for p in self._files():
            text = p.read_text(encoding="utf-8", errors="ignore")
            head, _, body = text.partition("\n\n")
            meta = {k.lower(): v.strip() for k, v in re.findall(r"^(Source|URL|Crop):\s*(.+)$", head, re.M)}
            if not meta:
                body = text
            buf, count = [], 0
            for para in re.split(r"\n\s*\n", body):
                buf.append(para.strip()); count += len(para.split())
                if count >= 120:
                    self._add(meta, p, "\n".join(buf)); buf, count = [], 0
            if buf:
                self._add(meta, p, "\n".join(buf))
        df = Counter(t for c in self.chunks for t in set(c["tf"]))
        n = max(len(self.chunks), 1)
        self.idf = {t: math.log(1 + n / d) for t, d in df.items()}

    def _add(self, meta, path, text):
        if text.strip():
            self.chunks.append({"text": text, "tf": Counter(tokenize(text)),
                                "source": meta.get("source", path.name), "url": meta.get("url", ""),
                                "crop": meta.get("crop", "all").lower()})

    def search(self, query, crop=None, k=4):
        self._load()
        q = tokenize(query)
        scored = []
        for c in self.chunks:
            if crop and c["crop"] not in ("all", crop):
                continue
            length = sum(c["tf"].values()) or 1
            s = sum((c["tf"][t] / length) * self.idf.get(t, 0) for t in q if t in c["tf"])
            if s > 0:
                scored.append((s, c))
        scored.sort(key=lambda x: -x[0])
        return [dict(c, score=s) for s, c in scored[:k]]


_kb = {}


def get_kb(folder):
    return _kb.setdefault(str(folder), KnowledgeBase(folder))
