"""Small Mongo-like in-memory adapter used when MongoDB and mongomock are unavailable."""
from copy import deepcopy
from functools import cmp_to_key


def _value(doc, key):
    cur = doc
    for part in key.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def _matches(doc, flt):
    for key, expected in (flt or {}).items():
        actual = _value(doc, key)
        if isinstance(expected, dict):
            for op, value in expected.items():
                if op == "$ne" and actual == value: return False
                if op == "$in" and actual not in value: return False
                if op == "$nin" and actual in value: return False
                if op == "$gt" and not (actual is not None and actual > value): return False
                if op == "$gte" and not (actual is not None and actual >= value): return False
                if op == "$lt" and not (actual is not None and actual < value): return False
                if op == "$lte" and not (actual is not None and actual <= value): return False
                if op == "$exists" and ((actual is not None) != bool(value)): return False
        elif actual != expected:
            return False
    return True


class Result:
    def __init__(self, count=0): self.deleted_count = count; self.modified_count = count


class Cursor:
    def __init__(self, docs): self.docs = docs
    def sort(self, spec):
        for key, direction in reversed(spec):
            self.docs.sort(key=lambda d: (_value(d, key) is None, _value(d, key)), reverse=direction < 0)
        return self
    def limit(self, n): self.docs = self.docs[:n]; return self
    def __iter__(self): return iter(self.docs)


class Collection:
    def __init__(self): self.docs = []; self.unique = set()
    def create_index(self, key, unique=False, **_):
        if unique: self.unique.add(key)
    def find(self, flt=None, projection=None):
        out = [deepcopy(d) for d in self.docs if _matches(d, flt)]
        if projection:
            for d in out:
                if projection.get("_id") == 0: d.pop("_id", None)
        return Cursor(out)
    def find_one(self, flt=None, projection=None):
        return next(iter(self.find(flt, projection)), None)
    def insert_one(self, doc):
        for key in self.unique:
            if any(_value(old, key) == _value(doc, key) for old in self.docs):
                raise ValueError(f"duplicate key: {key}")
        self.docs.append(deepcopy(doc)); return Result(1)
    def update_one(self, flt, update, upsert=False):
        doc = next((d for d in self.docs if _matches(d, flt)), None)
        if doc is None:
            if not upsert: return Result()
            doc = dict(flt); self.docs.append(doc)
        for key, value in update.get("$set", {}).items(): doc[key] = deepcopy(value)
        for key, value in update.get("$unset", {}).items(): doc.pop(key, None)
        return Result(1)
    def delete_one(self, flt):
        for i, doc in enumerate(self.docs):
            if _matches(doc, flt): del self.docs[i]; return Result(1)
        return Result()
    def count_documents(self, flt=None): return sum(_matches(d, flt) for d in self.docs)


class Database:
    def __init__(self): self.collections = {}
    def __getattr__(self, name): return self[name]
    def __getitem__(self, name):
        if name not in self.collections: self.collections[name] = Collection()
        return self.collections[name]


class MemoryClient:
    def __init__(self): self.databases = {}
    def __getitem__(self, name):
        if name not in self.databases: self.databases[name] = Database()
        return self.databases[name]
