"""Document ingestion pipeline: validate -> extract text -> extract profile -> store -> index for RAG."""
from typing import Optional
from ..db import Store
from . import documents, rag


def ingest(store: Store, filename: str, data: bytes, uploaded_by: str = "system", is_demo: bool = False) -> dict:
    ext = documents.validate_upload(filename, data)
    text = documents.extract_text(data, ext)
    if len(text.strip()) < 30:
        raise documents.UploadError("No readable text found (scanned/image-only documents are not supported in this prototype)")
    doc = store.insert("documents", {"filename": filename, "ext": ext, "size": len(data), "text": text,
                                     "text_hash": documents.text_hash(text), "uploaded_by": uploaded_by,
                                     "is_demo": is_demo, "status": "processed"})
    cand = create_candidate(store, doc)
    rag.index_document(store, doc["id"], filename, text)
    return {"document": {k: v for k, v in doc.items() if k != "text"}, "candidate_id": cand["id"]}


def create_candidate(store: Store, doc: dict) -> dict:
    existing = store.find_one("candidates", {"doc_id": doc["id"]})
    if existing:
        return existing
    profile = documents.extract_profile(doc["text"], doc["filename"])
    return store.insert("candidates", {**profile, "doc_id": doc["id"], "filename": doc["filename"], "is_demo": doc.get("is_demo", False)})
