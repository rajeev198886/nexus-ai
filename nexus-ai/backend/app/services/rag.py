"""Lightweight Retrieval-Augmented Generation: chunk + TF-IDF retrieval over the knowledge base and uploaded resumes."""
import re
from pathlib import Path
from ..config import settings
from ..db import Store


def chunk_text(text: str, size: int = 700) -> list:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks, cur = [], ""
    for p in paras:
        if len(cur) + len(p) > size and cur:
            chunks.append(cur.strip())
            cur = ""
        cur += p + "\n\n"
    if cur.strip():
        chunks.append(cur.strip())
    return chunks


def _front_matter(raw: str):
    meta, body = {}, raw
    m = re.match(r"^---\n(.*?)\n---\n", raw, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        body = raw[m.end():]
    return meta, body


def load_knowledge_base(store: Store) -> int:
    """(Re)index the curated knowledge base files. Idempotent."""
    with store.lock:
        store.db.kb_chunks.delete_many({"scope": "kb"})
    n = 0
    for f in sorted(Path(settings.knowledge_dir).glob("*.md")):
        meta, body = _front_matter(f.read_text(encoding="utf-8"))
        for i, c in enumerate(chunk_text(body)):
            store.insert("kb_chunks", {"scope": "kb", "source": meta.get("title", f.stem), "date": meta.get("date", "n/a"),
                                       "verification": meta.get("verification", "unverified"), "origin": meta.get("origin", "n/a"),
                                       "chunk_no": i, "text": c})
            n += 1
    return n


def index_document(store: Store, doc_id: str, filename: str, text: str):
    for i, c in enumerate(chunk_text(text, 500)):
        store.insert("kb_chunks", {"scope": "resume", "doc_id": doc_id, "source": filename, "date": "uploaded",
                                   "verification": "user-provided", "origin": "uploaded document", "chunk_no": i, "text": c})


def remove_document(store: Store, doc_id: str):
    with store.lock:
        store.db.kb_chunks.delete_many({"doc_id": doc_id})


def search(store: Store, query: str, k: int = 4, scopes=("kb", "resume")) -> list:
    chunks = store.find("kb_chunks", {"scope": {"$in": list(scopes)}})
    if not chunks or not query.strip():
        return []
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    vec = TfidfVectorizer(stop_words="english", sublinear_tf=True)
    try:
        m = vec.fit_transform([c["text"] for c in chunks] + [query])
    except ValueError:
        return []
    sims = cosine_similarity(m[-1], m[:-1])[0]
    order = sims.argsort()[::-1][:k]
    return [{**{kk: chunks[i][kk] for kk in ("source", "date", "verification", "origin", "scope", "text")},
             "score": round(float(sims[i]), 3)} for i in order if sims[i] > 0.02]
