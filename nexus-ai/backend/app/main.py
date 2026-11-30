"""NEXUS AI - FastAPI application (REST + WebSocket)."""
import asyncio, logging, threading, re
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from . import runtime
from .config import settings
from .db import now
from .security import (require, current_user, verify_password, make_token, decode_token, check_throttle, record_failure,
                       clear_failures, mask_email, mask_phone, has_perm)
from .services import ingest, documents, jd as jdsvc, matching, rag, bias
from .services.llm import llm
from .agents import tools as T
from .agents.base import Ctx
from .agents.orchestrator import Orchestrator, INTENTS
from .agents.registry import AGENTS, ORCHESTRATOR
from .demo import generate as demo

log = logging.getLogger("nexus")


@asynccontextmanager
async def lifespan(app: FastAPI):
    runtime.init()
    runtime.bus().loop = asyncio.get_running_loop()
    log.warning("NEXUS AI started | database=%s | llm=%s", runtime.store().mode, llm.mode)
    yield


app = FastAPI(title="NEXUS AI - Agentic Intelligence Platform", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


def S(): return runtime.store()
def B(): return runtime.bus()


# ------------------------------------------------------------------ models
class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=200)


class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=8, max_length=200)


class ResetPasswordIn(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=8, max_length=200)


class JobIn(BaseModel):
    title: str = Field(default="", max_length=120)
    text: str = Field(min_length=20, max_length=20000)


class RankIn(BaseModel):
    job_id: str
    weights: Optional[dict] = None


class RunIn(BaseModel):
    message: str = Field(default="", max_length=2000)
    intent: str = ""
    job_id: str = ""
    weights: Optional[dict] = None
    top_n: int = Field(default=10, ge=1, le=50)
    inject_failure: str = ""
    request_approvals: bool = True


class ChatIn(BaseModel):
    message: str = Field(min_length=2, max_length=2000)
    conversation_id: str = ""
    job_id: str = ""
    weights: Optional[dict] = None


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    note: str = Field(default="", max_length=500)


def clean(msg: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", msg).strip()


# ------------------------------------------------------------------ auth
@app.post("/api/auth/login")
def login(body: LoginIn):
    key = body.email.lower()
    check_throttle(key)
    u = S().find_one("users", {"email": key})
    if not u or not verify_password(body.password, u["password_hash"]):
        record_failure(key)
        raise HTTPException(401, "Invalid email or password")
    clear_failures(key)
    B().audit({"sub": u["id"], "email": u["email"], "role": u["role"]}, "login")
    return {"token": make_token(u), "user": {"id": u["id"], "email": u["email"], "role": u["role"], "name": u["name"]}}


@app.post("/api/auth/register")
def register(body: RegisterIn):
    email = body.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(400, "Enter a valid email address")
    if S().find_one("users", {"email": email}):
        raise HTTPException(409, "An account with this email already exists")
    from .security import hash_password
    user = S().insert("users", {"email": email, "role": "student", "name": body.name.strip(), "password_hash": hash_password(body.password)})
    B().audit({"sub": user["id"], "email": email, "role": "student"}, "register")
    return {"token": make_token(user), "user": {"id": user["id"], "email": email, "role": "student", "name": user["name"]}}


@app.post("/api/auth/reset-password")
def reset_password(body: ResetPasswordIn):
    # Local prototype reset: updates the password directly. Production reset should use a verified, expiring email token.
    email = body.email.strip().lower()
    user = S().find_one("users", {"email": email})
    if not user:
        raise HTTPException(404, "No account found for that email")
    from .security import hash_password
    S().update("users", user["id"], {"password_hash": hash_password(body.password)})
    B().audit({"sub": user["id"], "email": email, "role": user["role"]}, "password_reset")
    return {"status": "updated"}


@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return {"id": user["sub"], "email": user["email"], "role": user["role"]}


@app.get("/api/health")
def health():
    return {"status": "ok", "database": S().mode, "llm_mode": llm.mode}


# ------------------------------------------------------------------ documents & candidates
@app.post("/api/documents/upload")
async def upload(files: list[UploadFile] = File(...), user=Depends(require("upload"))):
    if len(files) > 60:
        raise HTTPException(400, "Max 60 files per upload")
    results = []
    for f in files:
        data = await f.read()
        try:
            r = ingest.ingest(S(), f.filename or "", data, uploaded_by=user["email"])
            results.append({"filename": f.filename, "ok": True, **r})
        except documents.UploadError as e:
            results.append({"filename": f.filename, "ok": False, "error": str(e)})
        except Exception as e:
            results.append({"filename": f.filename, "ok": False, "error": f"Could not process file: {type(e).__name__}"})
    B().audit(user, "upload_documents", {"count": len(files), "ok": sum(1 for r in results if r["ok"])})
    B().emit(None, "log", "data", f"{sum(1 for r in results if r['ok'])}/{len(files)} documents ingested")
    return {"results": results}


@app.get("/api/documents")
def list_documents(user=Depends(require("view_candidates"))):
    docs = S().find("documents", sort=[("created_at", -1)])
    cands = {c["doc_id"]: c for c in S().find("candidates")}
    return [{**{k: d[k] for k in ("id", "filename", "ext", "size", "is_demo", "status", "created_at")},
             "candidate_id": cands.get(d["id"], {}).get("id"), "completeness": cands.get(d["id"], {}).get("completeness"),
             "missing_fields": cands.get(d["id"], {}).get("missing_fields", []), "flags": cands.get(d["id"], {}).get("flags", []),
             "duplicate_of": cands.get(d["id"], {}).get("duplicate_of")} for d in docs]


@app.delete("/api/documents/{doc_id}")
def delete_document(doc_id: str, user=Depends(require("upload"))):
    c = S().find_one("candidates", {"doc_id": doc_id})
    if not S().delete("documents", doc_id):
        raise HTTPException(404, "Document not found")
    if c:
        S().delete("candidates", c["id"])
    rag.remove_document(S(), doc_id)
    B().audit(user, "delete_document", {"doc_id": doc_id})
    return {"deleted": True}


def _cand_view(c: dict, reveal: bool) -> dict:
    out = {k: v for k, v in c.items() if k not in ("doc_id",)}
    if not reveal:
        out["email"], out["phone"] = mask_email(c.get("email")), mask_phone(c.get("phone"))
    return out


@app.get("/api/candidates")
def list_candidates(reveal: bool = False, user=Depends(require("view_candidates"))):
    if reveal:
        B().audit(user, "reveal_contact_details", {"scope": "list"})
    return [_cand_view(c, reveal) for c in S().find("candidates", {"duplicate_of": None}, sort=[("name", 1)])]


@app.get("/api/candidates/{cid}")
def get_candidate(cid: str, reveal: bool = False, user=Depends(require("view_candidates"))):
    c = S().get("candidates", cid)
    if not c:
        raise HTTPException(404, "Candidate not found")
    if reveal:
        B().audit(user, "reveal_contact_details", {"candidate_id": cid})
    return _cand_view(c, reveal)


# ------------------------------------------------------------------ jobs & matching
@app.get("/api/jobs")
def list_jobs(user=Depends(require("view_candidates", "manage_jobs"))):
    return S().find("jobs", {"ad_hoc": {"$ne": True}}, sort=[("created_at", -1)])


@app.post("/api/jobs")
def create_job(body: JobIn, user=Depends(require("manage_jobs"))):
    parsed = jdsvc.parse_jd(body.text, body.title)
    if not parsed["required_skills"] and not parsed["preferred_skills"]:
        raise HTTPException(422, "No recognised skills found in the job description. Add a 'Required skills:' section.")
    job = S().insert("jobs", {"title": parsed["title"], "text": body.text, "parsed": parsed, "created_by": user["email"]})
    B().audit(user, "create_job", {"job_id": job["id"]})
    return job


@app.delete("/api/jobs/{jid}")
def delete_job(jid: str, user=Depends(require("manage_jobs"))):
    if not S().delete("jobs", jid):
        raise HTTPException(404, "Job not found")
    return {"deleted": True}


@app.post("/api/matching/rank")
def rank_now(body: RankIn, user=Depends(require("view_candidates"))):
    job = S().get("jobs", body.job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    cands = [{**c, "candidate_id": c["id"]} for c in S().find("candidates", {"duplicate_of": None})]
    ranking = matching.rank(cands, job["parsed"], body.weights, jd_text=job["text"])
    w = matching.normalize_weights(body.weights)
    return {"job": job, "weights": w, "embedder": matching.embedder_name(), "ranking": ranking,
            "fairness": bias.fairness_check(ranking, {c["candidate_id"]: c for c in cands}, {r["candidate_id"] for r in ranking[:10]})}


# ------------------------------------------------------------------ runs, copilot
def _start(run_id: str):
    threading.Thread(target=Orchestrator(S(), B()).execute, args=(run_id,), daemon=True).start()


STUDENT_INTENTS = {"knowledge_qa"}


def _enforce_intent(user, intent):
    if user["role"] == "student" and intent not in STUDENT_INTENTS:
        raise HTTPException(403, "Students can ask knowledge questions only. Candidate analysis is restricted to placement staff.")
    if user["role"] != "student" and not has_perm(user["role"], "run_workflow"):
        raise HTTPException(403, "Not allowed")


def _view_run(run: dict, user: dict) -> dict:
    if user["role"] == "student":
        f = run.get("final") or {}
        return {"id": run["id"], "status": run["status"], "intent": run["intent"], "plan": [], "events": [],
                "final": {k: f.get(k) for k in ("headline", "summary", "answer", "evidence", "assumptions", "summary_source")}}
    return run


@app.post("/api/runs")
def create_run(body: RunIn, user=Depends(require("run_workflow"))):
    if body.inject_failure and not settings.allow_fault_injection:
        raise HTTPException(403, "Fault injection is disabled (set ALLOW_FAULT_INJECTION=true for demos)")
    if body.inject_failure and body.inject_failure not in AGENTS:
        raise HTTPException(422, "Unknown agent for fault injection")
    if body.intent and body.intent not in INTENTS:
        raise HTTPException(422, f"intent must be one of {INTENTS}")
    msg = clean(body.message) or "Run placement analysis"
    run = Orchestrator(S(), B()).create_run(msg, user, body.intent, body.job_id, body.weights, body.top_n, body.inject_failure,
                                            request_approvals=body.request_approvals)
    B().audit(user, "start_run", {"run_id": run["id"], "intent": run["intent"]})
    _start(run["id"])
    return {"run_id": run["id"], "intent": run["intent"]}


@app.get("/api/runs")
def list_runs(user=Depends(require("run_workflow", "view_analytics"))):
    return [{k: r.get(k) for k in ("id", "message", "intent", "status", "created_at", "ended_at", "mode", "user")}
            for r in S().find("runs", sort=[("created_at", -1)], limit=50)]


@app.get("/api/runs/{rid}")
def get_run(rid: str, user=Depends(current_user)):
    run = S().get("runs", rid)
    if not run:
        raise HTTPException(404, "Run not found")
    if user["role"] != "student" and not has_perm(user["role"], "run_workflow"):
        raise HTTPException(403, "Not allowed")
    run["events"] = S().find("events", {"run_id": rid}, sort=[("ts", 1)])
    return _view_run(run, user)


@app.post("/api/runs/{rid}/retry")
def retry_run(rid: str, user=Depends(require("run_workflow"))):
    run = S().get("runs", rid)
    if not run:
        raise HTTPException(404, "Run not found")
    if run["status"] not in ("failed", "partial"):
        raise HTTPException(409, f"Run is '{run['status']}', only failed/partial runs can be retried")
    S().update("runs", rid, {"status": "queued", "params": {**run["params"], "inject_failure": ""}})
    B().audit(user, "retry_run", {"run_id": rid})
    threading.Thread(target=Orchestrator(S(), B()).execute, args=(rid, True), daemon=True).start()
    return {"run_id": rid, "resumed": True}


@app.post("/api/copilot/chat")
def chat(body: ChatIn, user=Depends(require("copilot", "copilot_basic"))):
    msg = clean(body.message)
    from .agents.orchestrator import classify_intent
    ci = classify_intent(msg)
    _enforce_intent(user, ci["intent"])
    conv = S().get("conversations", body.conversation_id) if body.conversation_id else None
    if conv and conv["user"] != user["email"]:
        raise HTTPException(403, "Not your conversation")
    if not conv:
        conv = S().insert("conversations", {"user": user["email"], "title": msg[:60], "messages": [], "context": {}})
    run = Orchestrator(S(), B()).create_run(msg, user, "", body.job_id, body.weights, conversation_id=conv["id"])
    S().update("conversations", conv["id"], {"messages": conv["messages"] + [{"role": "user", "text": msg, "ts": now(), "run_id": run["id"]}]})
    _start(run["id"])
    return {"conversation_id": conv["id"], "run_id": run["id"], "intent": run["intent"]}


@app.get("/api/copilot/history")
def history(user=Depends(require("copilot", "copilot_basic"))):
    convs = S().find("conversations", {"user": user["email"]}, sort=[("created_at", -1)], limit=20)
    return convs


# ------------------------------------------------------------------ agents, approvals, reports, analytics
@app.get("/api/agents")
def agents(user=Depends(require("view_agents"))):
    evs = S().find("events", {"type": "agent_status"}, sort=[("ts", -1)], limit=400)
    defs = [ORCHESTRATOR] + [{"key": a.key, "name": a.name, "role": a.role, "description": a.description, "tools": a.tools} for a in AGENTS.values()]
    out = []
    running = S().count("runs", {"status": "running"}) > 0
    for d in defs:
        key = d["key"]
        mine = [e for e in evs if e["agent"] == key]
        last = mine[0] if mine else None
        st = {"active": "active", "retrying": "active", "completed": "completed", "failed": "failed"}.get((last or {}).get("data", {}).get("state"), "idle")
        if key == "orchestrator":
            st = "active" if running else ("completed" if S().count("runs", {"status": {"$in": ["completed", "partial"]}}) else "idle")
        out.append({**d, "state": st, "current_task": (last or {}).get("summary"), "tasks_completed": sum(1 for e in mine if e["data"].get("state") == "completed"),
                    "failures": sum(1 for e in mine if e["data"].get("state") == "failed"), "tools": d.get("tools", [])})
    return out


@app.get("/api/events")
def recent_events(limit: int = Query(60, ge=1, le=300), user=Depends(require("view_agents"))):
    return S().find("events", sort=[("ts", -1)], limit=limit)


@app.get("/api/tools")
def list_tools(user=Depends(require("view_agents"))):
    return [{"name": t.name, "description": t.description, "risk": t.risk, "requires_approval": t.risk == "external"} for t in T.REGISTRY.values()]


@app.get("/api/approvals")
def approvals(status: str = "", user=Depends(require("approve", "run_workflow"))):
    flt = {"status": status} if status else {}
    out = S().find("approvals", flt, sort=[("created_at", -1)], limit=100)
    for a in out:  # mask recipient addresses in the list view
        if "messages" in a["payload"]:
            a["payload"] = {**a["payload"], "messages": [{**m, "to": mask_email(m["to"])} for m in a["payload"]["messages"]]}
    return out


@app.post("/api/approvals/{aid}/decision")
def decide(aid: str, body: DecisionIn, user=Depends(require("approve"))):
    ap = S().get("approvals", aid)
    if not ap:
        raise HTTPException(404, "Approval not found")
    if ap["status"] != "pending":
        raise HTTPException(409, f"Already {ap['status']}")
    status = "approved" if body.decision == "approve" else "rejected"
    S().update("approvals", aid, {"status": status, "decided_by": user["email"], "decision_note": body.note, "decided_at": now()})
    result = {}
    if status == "approved":
        ctx = Ctx(store=S(), bus=B(), run_id=ap["run_id"])
        if ap["type"] == "notify_candidates":
            result = T.call(ctx, "automation", "send_notifications", ["send_notifications"], approval_id=aid)
        elif ap["type"] == "share_shortlist":
            S().update("shortlists", ap["payload"]["shortlist_id"], {"status": "approved - shared with recruiting team", "approved_by": user["email"]})
            result = {"shared": True}
    S().update("approvals", aid, {"result": result})
    B().emit(ap["run_id"], "approval", "human", f"{user['email']} {status} '{ap['title']}'", data={"approval_id": aid, "status": status})
    B().audit(user, f"approval_{status}", {"approval_id": aid, "type": ap["type"]})
    return S().get("approvals", aid)


@app.get("/api/outbox")
def outbox(user=Depends(require("approve"))):
    return [{**o, "to": mask_email(o["to"])} for o in S().find("outbox", sort=[("sent_at", -1)], limit=100)]


@app.get("/api/reports")
def reports(user=Depends(require("view_reports"))):
    return [{k: r[k] for k in ("id", "run_id", "title", "created_at")} | {"formats": list(r["files"].keys())} for r in S().find("reports", sort=[("created_at", -1)])]


@app.get("/api/reports/{rid}/download")
def download(rid: str, format: str = "pdf", user=Depends(require("view_reports"))):
    r = S().get("reports", rid)
    if not r or format not in r["files"]:
        raise HTTPException(404, "Report or format not found")
    B().audit(user, "download_report", {"report_id": rid, "format": format})
    return FileResponse(r["files"][format], filename=f"placement-report-{rid}.{format}",
                        media_type="application/pdf" if format == "pdf" else "text/html")


@app.get("/api/analytics/overview")
def analytics(user=Depends(require("view_analytics"))):
    s = S()
    cands = s.find("candidates", {"duplicate_of": None})
    runs = s.find("runs", {"status": {"$in": ["completed", "partial"]}}, sort=[("created_at", -1)])
    last = next((r for r in runs if "matching" in r.get("results", {})), None)
    last_sk = next((r for r in runs if "skills" in r.get("results", {})), None)
    from collections import Counter
    dist = Counter(sk for c in cands for sk in c["skills"])
    ag = agents(user)
    return {
        "documents": s.count("documents"), "candidates": len(cands), "active_agents": sum(1 for a in ag if a["state"] == "active"),
        "total_agents": len(ag), "completed_workflows": len(runs), "pending_approvals": s.count("approvals", {"status": "pending"}),
        "matches": len(last["results"]["matching"]["ranking"]) if last else 0,
        "score_distribution": last["results"]["matching"]["distribution"] if last else [],
        "bands": last["results"]["matching"]["bands"] if last else {},
        "skill_gaps": last_sk["results"]["skills"]["cohort_gaps"] if last_sk else [],
        "skill_distribution": [{"skill": k, "count": v} for k, v in dist.most_common(12)],
        "avg_completeness": round(sum(c["completeness"] for c in cands) / len(cands), 2) if cands else 0,
        "last_job": last["results"]["matching"]["job_title"] if last else None,
        "last_run_id": runs[0]["id"] if runs else None,
        "recent_events": s.find("events", {"type": {"$in": ["message", "agent_status", "approval", "plan"]}}, sort=[("ts", -1)], limit=12),
        "llm_mode": llm.mode, "database": s.mode,
    }


@app.get("/api/settings")
def get_settings(user=Depends(require("view_agents"))):
    return {"llm_mode": llm.mode, "model": settings.claude_model if llm.available else None, "database": S().mode,
            "embedder": matching.embedder_name(), "max_upload_mb": settings.max_upload_mb, "agent_step_delay": settings.step_delay,
            "max_retries": settings.max_retries, "fault_injection": settings.allow_fault_injection,
            "default_weights": matching.DEFAULT_WEIGHTS, "protected_attributes_excluded": matching.PROTECTED_ATTRIBUTES,
            "roles": {"admin": "full access", "coordinator": "upload, run workflows, approve, view candidates", "student": "knowledge Q&A only"}}


@app.post("/api/settings/reindex")
def reindex(user=Depends(require("*"))):
    return {"chunks": rag.load_knowledge_base(S())}


@app.get("/api/audit")
def audit_log(user=Depends(require("*"))):
    return S().find("audit_logs", sort=[("ts", -1)], limit=200)


# ------------------------------------------------------------------ demo data
@app.post("/api/demo/load")
def load_demo(user=Depends(require("upload"))):
    if S().count("documents", {"is_demo": True}):
        raise HTTPException(409, "Demo cohort already loaded")
    ok = 0
    for fname, data in demo.generate(35):
        ingest.ingest(S(), fname, data, uploaded_by=user["email"], is_demo=True)
        ok += 1
    job = None
    if not S().find("jobs", {"ad_hoc": {"$ne": True}}):
        parsed = jdsvc.parse_jd(demo.JD_SAMPLE)
        job = S().insert("jobs", {"title": parsed["title"], "text": demo.JD_SAMPLE, "parsed": parsed, "is_demo": True, "created_by": "demo"})
    B().audit(user, "load_demo", {"resumes": ok})
    return {"loaded": ok, "job_id": job["id"] if job else None, "note": "Synthetic, fictional candidates for demonstration only."}


@app.delete("/api/demo")
def clear_demo(user=Depends(require("upload"))):
    n = 0
    for d in S().find("documents", {"is_demo": True}):
        c = S().find_one("candidates", {"doc_id": d["id"]})
        if c:
            S().delete("candidates", c["id"])
        rag.remove_document(S(), d["id"])
        S().delete("documents", d["id"])
        n += 1
    return {"removed": n}


# ------------------------------------------------------------------ websocket
@app.websocket("/ws/events")
async def ws_events(ws: WebSocket, token: str = Query("")):
    try:
        user = decode_token(token)
        if not has_perm(user["role"], "view_agents"):
            raise HTTPException(403)
    except HTTPException:
        await ws.close(code=4401)
        return
    await ws.accept()
    q = B().subscribe()
    try:
        while True:
            ev = await q.get()
            if user["role"] == "student":
                ev = {k: ev[k] for k in ("type", "agent", "ts") if k in ev}
            await ws.send_json(ev)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        B().unsubscribe(q)


# ------------------------------------------------------------------ optional: serve the built frontend (single-process deployment)
from pathlib import Path as _P
from fastapi.staticfiles import StaticFiles as _SF
_dist = _P(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _dist.exists():
    app.mount("/", _SF(directory=str(_dist), html=True), name="frontend")
