"""Event bus: persists every agent/tool/plan event (observability + audit trail) and fans out to WebSocket clients."""
import asyncio, threading
from typing import Optional
from .db import Store, now, new_id


class EventBus:
    def __init__(self, store: Store):
        self.store = store
        self.subs: set = set()
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self._lock = threading.Lock()

    def emit(self, run_id: Optional[str], type: str, agent: Optional[str] = None, summary: str = "",
             to: Optional[str] = None, data: Optional[dict] = None, level: str = "info") -> dict:
        ev = {"id": new_id(), "run_id": run_id, "type": type, "agent": agent, "to": to, "summary": summary,
              "data": data or {}, "level": level, "ts": now(), "created_at": now()}
        self.store.insert("events", ev)
        self._broadcast(ev)
        return ev

    def _broadcast(self, ev: dict):
        if not self.loop:
            return
        with self._lock:
            subs = list(self.subs)
        for q in subs:
            try:
                self.loop.call_soon_threadsafe(q.put_nowait, ev)
            except RuntimeError:
                pass

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        with self._lock:
            self.subs.add(q)
        return q

    def unsubscribe(self, q):
        with self._lock:
            self.subs.discard(q)

    def audit(self, user: dict, action: str, detail: Optional[dict] = None):
        self.store.insert("audit_logs", {"user_id": user.get("sub"), "email": user.get("email"), "role": user.get("role"),
                                         "action": action, "detail": detail or {}, "ts": now()})
