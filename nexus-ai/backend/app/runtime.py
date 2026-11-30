"""Process-wide singletons (store + event bus). Re-initialisable for tests."""
from typing import Optional
from .db import Store
from .events import EventBus
from .security import hash_password
from .config import settings
from .services import rag

_store: Optional[Store] = None
_bus: Optional[EventBus] = None


def init(force_memory: bool = False) -> None:
    global _store, _bus
    _store = Store(force_memory=force_memory or settings.force_memory_db)
    _bus = EventBus(_store)
    seed_users(_store)
    rag.load_knowledge_base(_store)


def store() -> Store:
    if _store is None:
        init()
    return _store


def bus() -> EventBus:
    if _bus is None:
        init()
    return _bus


def seed_users(s: Store):
    for email, role, name in [("admin@nexus.local", "admin", "Admin"), ("coordinator@nexus.local", "coordinator", "Placement Coordinator"),
                              ("student@nexus.local", "student", "Demo Student")]:
        if not s.find_one("users", {"email": email}):
            s.insert("users", {"email": email, "role": role, "name": name, "password_hash": hash_password(settings.demo_password)})
