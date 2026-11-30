"""Tool registry. Agents may only call tools on their allow-list; 'external' tools require an approved human decision."""
import time
from typing import Callable, Optional
from ..db import now
from ..services import rag, training, ingest


class ToolError(Exception):
    pass


class Tool:
    def __init__(self, name: str, description: str, risk: str, fn: Callable):
        self.name, self.description, self.risk, self.fn = name, description, risk, fn  # risk: read | write | external


REGISTRY: dict = {}


def tool(name: str, description: str, risk: str = "read"):
    def deco(fn):
        REGISTRY[name] = Tool(name, description, risk, fn)
        return fn
    return deco


def call(ctx, agent_key: str, name: str, allowed: list, **kwargs):
    t = REGISTRY.get(name)
    if not t:
        raise ToolError(f"Unknown tool '{name}'")
    if name not in allowed:
        ctx.bus.emit(ctx.run_id, "error", agent_key, f"Blocked: '{name}' is not on this agent's tool allow-list", level="error")
        raise ToolError(f"Agent '{agent_key}' is not permitted to use tool '{name}'")
    if t.risk == "external":
        ap = ctx.store.get("approvals", kwargs.get("approval_id", ""))
        if not ap or ap["status"] != "approved":
            ctx.bus.emit(ctx.run_id, "error", agent_key, f"Blocked external tool '{name}': no approved human decision", level="error")
            raise ToolError("External action requires an approved human decision")
    t0 = time.time()
    try:
        out = t.fn(ctx, **kwargs)
    except Exception as e:
        ctx.bus.emit(ctx.run_id, "tool_call", agent_key, f"{name} failed: {e}", data={"tool": name, "risk": t.risk, "ok": False}, level="error")
        raise
    ctx.bus.emit(ctx.run_id, "tool_call", agent_key, f"{name} ({t.risk}) ok in {int((time.time()-t0)*1000)} ms",
                 data={"tool": name, "risk": t.risk, "ok": True})
    return out


# ------------------------------------------------------------------ tool implementations
@tool("extract_profile", "Parse a stored document into a structured candidate profile", "write")
def _extract_profile(ctx, doc_id: str):
    doc = ctx.store.get("documents", doc_id)
    if not doc:
        raise ToolError(f"Document {doc_id} not found")
    return ingest.create_candidate(ctx.store, doc)


@tool("search_knowledge", "Retrieve passages from approved knowledge base and uploaded documents (RAG)", "read")
def _search_knowledge(ctx, query: str, k: int = 4, scopes=("kb", "resume")):
    return rag.search(ctx.store, query, k=k, scopes=scopes)


@tool("get_training_path", "Look up a learning path for a skill in the curated catalog", "read")
def _get_training_path(ctx, skill: str):
    return training.path_for(skill)


@tool("rank_candidates", "Score and rank candidate profiles against a parsed job description", "read")
def _rank_candidates(ctx, profiles: list, job: dict, weights: dict):
    from ..services import matching
    return matching.rank(profiles, job["parsed"], weights, jd_text=job.get("text", ""))


@tool("generate_report", "Render the placement intelligence report (HTML + PDF)", "write")
def _generate_report(ctx, state: dict):
    from ..services import report
    return report.build_report(ctx, state)


@tool("create_approval", "Create a pending human-approval request (idempotent per run and type)", "write")
def _create_approval(ctx, type: str, title: str, payload: dict):
    key = f"{ctx.run_id}:{type}"
    existing = ctx.store.find_one("approvals", {"idempotency_key": key})
    if existing:
        return existing
    ap = ctx.store.insert("approvals", {"run_id": ctx.run_id, "type": type, "title": title, "payload": payload,
                                        "status": "pending", "idempotency_key": key, "requested_by": "automation"})
    ctx.bus.emit(ctx.run_id, "approval", "automation", f"Approval requested: {title}", data={"approval_id": ap["id"], "type": type})
    return ap


@tool("send_notifications", "Deliver approved candidate notifications via the outbox adapter", "external")
def _send_notifications(ctx, approval_id: str):
    ap = ctx.store.get("approvals", approval_id)
    sent = []
    for m in ap["payload"].get("messages", []):
        key = f"{approval_id}:{m['candidate_id']}"
        if ctx.store.find_one("outbox", {"idempotency_key": key}):
            continue  # never duplicate a send
        ctx.store.insert("outbox", {"idempotency_key": key, "approval_id": approval_id, "run_id": ap.get("run_id"),
                                    "candidate_id": m["candidate_id"], "to": m["to"], "subject": m["subject"], "body": m["body"],
                                    "status": "queued (adapter stub - plug SMTP/SES in services/delivery)", "sent_at": now()})
        sent.append(m["candidate_id"])
    return {"queued": len(sent)}
