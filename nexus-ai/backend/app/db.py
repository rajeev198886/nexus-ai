"""MongoDB access layer. Falls back to an in-memory mongomock instance (clearly reported as demo mode)."""
import threading, uuid, time
from typing import Optional
from .config import settings


def now() -> float:
    return time.time()


def new_id() -> str:
    return uuid.uuid4().hex[:12]


class Store:
    def __init__(self, uri: Optional[str] = None, db_name: Optional[str] = None, force_memory: bool = False):
        self.lock = threading.RLock()
        self.mode = "mongodb"
        client = None
        if not force_memory:
            try:
                import pymongo
                client = pymongo.MongoClient(uri or settings.mongo_uri, serverSelectionTimeoutMS=2000)
                client.admin.command("ping")
            except Exception:
                client = None
        if client is None:
            try:
                import mongomock
                client = mongomock.MongoClient()
                self.mode = "memory (demo - not persistent)"
            except ImportError:
                # Keep the complete API usable in a minimal install; this fallback is process-local.
                from .memory_db import MemoryClient
                client = MemoryClient()
                self.mode = "memory (demo - not persistent)"
        self.db = client[db_name or settings.mongo_db]
        try:
            self.db.events.create_index("run_id")
            self.db.users.create_index("email", unique=True)
        except Exception:
            pass

    def insert(self, coll: str, doc: dict) -> dict:
        doc = dict(doc)
        doc.setdefault("id", new_id())
        doc.setdefault("created_at", now())
        with self.lock:
            self.db[coll].insert_one(dict(doc))
        return doc

    def get(self, coll: str, id: str) -> Optional[dict]:
        with self.lock:
            return self.db[coll].find_one({"id": id}, {"_id": 0})

    def find(self, coll: str, flt: Optional[dict] = None, sort: Optional[list] = None, limit: int = 0) -> list:
        with self.lock:
            cur = self.db[coll].find(flt or {}, {"_id": 0})
            if sort:
                cur = cur.sort(sort)
            if limit:
                cur = cur.limit(limit)
            return list(cur)

    def find_one(self, coll: str, flt: dict) -> Optional[dict]:
        with self.lock:
            return self.db[coll].find_one(flt, {"_id": 0})

    def update(self, coll: str, id: str, patch: dict) -> Optional[dict]:
        patch = dict(patch)
        patch["updated_at"] = now()
        with self.lock:
            self.db[coll].update_one({"id": id}, {"$set": patch})
        return self.get(coll, id)

    def delete(self, coll: str, id: str) -> bool:
        with self.lock:
            return self.db[coll].delete_one({"id": id}).deleted_count > 0

    def count(self, coll: str, flt: Optional[dict] = None) -> int:
        with self.lock:
            return self.db[coll].count_documents(flt or {})
