"""Agent base class and per-run context."""
from dataclasses import dataclass, field
from typing import Optional
from ..db import Store
from ..events import EventBus
from ..llm_ref import llm
from . import tools as T


@dataclass
class Ctx:
    store: Store
    bus: EventBus
    run_id: str
    params: dict = field(default_factory=dict)
    job: Optional[dict] = None
    weights: dict = field(default_factory=dict)
    llm = llm

    def log(self, agent: str, summary: str, **data):
        self.bus.emit(self.run_id, "log", agent, summary, data=data)

    def msg(self, frm: str, to: str, summary: str, **data):
        self.bus.emit(self.run_id, "message", frm, summary, to=to, data=data)

    def reflect(self, agent: str, summary: str, **data):
        self.bus.emit(self.run_id, "reflection", agent, summary, data=data)

    def load_profiles(self, ids: list) -> list:
        out = []
        for cid in ids:
            c = self.store.get("candidates", cid)
            if c:
                out.append({**c, "candidate_id": c["id"]})
        return out


class BaseAgent:
    key = ""
    name = ""
    role = ""
    description = ""
    tools: list = []

    def call(self, ctx: Ctx, tool_name: str, **kw):
        return T.call(ctx, self.key, tool_name, self.tools, **kw)

    def execute(self, ctx: Ctx, step: dict, state: dict) -> dict:  # pragma: no cover
        raise NotImplementedError
