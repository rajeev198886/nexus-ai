"""Orchestrator Agent: a LangGraph supervisor graph.

    START -> orchestrator --(route)--> <specialist agent> --> orchestrator --> ... --> END

The orchestrator plans, delegates one runnable step at a time, evaluates the result, triggers a rework loop when QA
finds a problem, retries failed steps, and finally composes the decision package.
"""
import re, time, traceback
from typing import TypedDict, Any
from langgraph.graph import StateGraph, START, END
from ..config import settings
from ..db import Store, now
from ..events import EventBus
from ..services import taxonomy, jd as jdsvc, matching
from ..services.llm import llm, LLMError
from .base import Ctx
from .registry import AGENTS

INTENTS = ["full_analysis", "readiness_report", "skill_gap", "training", "match_role", "analyze_resumes", "knowledge_qa"]


class RunState(TypedDict, total=False):
    run_id: str
    intent: str
    plan: list
    results: dict
    status: str
    next: str
    last: dict
    rework_count: int
    final: dict
    error: str


# ------------------------------------------------------------------ intent + plan
def classify_intent(message: str, explicit: str = "") -> dict:
    if explicit in INTENTS:
        return {"intent": explicit, "source": "explicit"}
    m = message.lower()
    if llm.available:
        try:
            out = llm.complete_json("Classify the request into exactly one intent from: " + ", ".join(INTENTS) +
                                    '. Return {"intent": "..."}.', message, 100)
            if out.get("intent") in INTENTS:
                return {"intent": out["intent"], "source": "llm"}
        except LLMError:
            pass
    rules = [("readiness_report", r"readiness|placement (intelligence )?report"), ("training", r"train|learning path|upskill|course"),
             ("skill_gap", r"skill gap|gaps?\b|missing skills"),
             ("match_role", r"suitable for|candidates for|identify candidates|find candidates|who (can|could|is) .*(developer|engineer|analyst)"),
             ("full_analysis", r"shortlist|rank|compare|match|job description|\bjd\b|full analysis|recommend candidates"),
             ("analyze_resumes", r"(analy[sz]e|process|parse|extract).*(resume|cv|document)|resumes?")]
    for intent, rx in rules:
        if re.search(rx, m):
            return {"intent": intent, "source": "rule-based (demo mode)" if not llm.available else "rule-based fallback"}
    return {"intent": "knowledge_qa", "source": "rule-based (demo mode)" if not llm.available else "rule-based fallback"}


def _s(agent, action, title, deps=(), **params):
    return {"agent": agent, "action": action, "title": title, "deps": list(deps), "params": params}


PLANS = {
    "analyze_resumes": [_s("data", "profile", "Parse and validate resumes", ()), _s("qa", "validate", "Validate outputs", (0,))],
    "knowledge_qa": [_s("research", "answer", "Retrieve and answer from approved sources", ()), _s("qa", "validate", "Validate provenance", (0,))],
    "skill_gap": [_s("data", "profile", "Parse and validate resumes"), _s("skills", "gaps", "Build skill matrix and cohort gaps", (0,)),
                  _s("research", "context", "Retrieve role and policy context", (0,)), _s("qa", "validate", "Validate outputs", (1, 2))],
    "training": [_s("data", "profile", "Parse and validate resumes"), _s("skills", "gaps", "Build skill matrix and training paths", (0,)),
                 _s("research", "context", "Retrieve role and policy context", (0,)), _s("qa", "validate", "Validate outputs", (1, 2))],
    "match_role": [_s("data", "profile", "Parse and validate resumes"), _s("matching", "score", "Score candidates for the role", (0,)),
                   _s("reasoning", "recommend", "Compare strategies and recommend", (1,)), _s("qa", "validate", "Validate analysis", (2,))],
    "full_analysis": [_s("data", "profile", "Parse and validate resumes"), _s("skills", "gaps", "Extract skills, detect gaps", (0,)),
                      _s("research", "context", "Retrieve role requirements and policy", (0,)), _s("matching", "score", "Score candidates vs job description", (0,)),
                      _s("reasoning", "recommend", "Compare strategies and recommend", (1, 2, 3)), _s("qa", "validate", "Validate analysis (gate)", (4,)),
                      _s("automation", "prepare", "Draft shortlist, report and approvals", (5,)), _s("qa", "final_check", "Final validation of actions", (6,))],
}
PLANS["readiness_report"] = [dict(s, params=dict(s["params"], **({"request_approvals": False} if s["agent"] == "automation" else {})))
                             for s in PLANS["full_analysis"]]
NEEDS_JOB = {"full_analysis", "readiness_report", "match_role"}


def build_plan(intent: str) -> list:
    plan = []
    for i, s in enumerate(PLANS[intent]):
        plan.append({"id": f"s{i+1}", "agent": s["agent"], "action": s["action"], "title": s["title"],
                     "depends": [f"s{d+1}" for d in s["deps"]], "params": s["params"], "status": "pending",
                     "attempts": 0, "started": None, "ended": None, "error": None})
    return plan


# ------------------------------------------------------------------ ad-hoc job for "candidates suitable for X"
ROLE_SKILLS = {"backend": ["rest api", "sql", "git"], "frontend": ["javascript", "react", "html", "css"],
               "full stack": ["javascript", "react", "sql", "rest api"], "data": ["python", "sql", "pandas", "machine learning"],
               "ml": ["python", "machine learning"], "devops": ["docker", "linux", "git", "ci/cd"]}


def adhoc_job(store: Store, message: str) -> dict:
    skills = set(taxonomy.find_skills(message))
    for k, v in ROLE_SKILLS.items():
        if k in message.lower():
            skills.update(v)
    if not skills:
        return None
    m = re.search(r"(?:for|as)\s+(?:an?\s+)?([A-Za-z+# .]{3,40}?)(?:\s+(?:positions?|roles?|jobs?)|[.?!]|$)", message, re.I)
    title = (m.group(1).strip().title() if m else "Ad-hoc role")
    text = f"Title: {title}\nRequired skills:\n" + ", ".join(sorted(skills)) + "\nFresher / entry level."
    parsed = jdsvc.parse_jd(text, title)
    return store.insert("jobs", {"title": title, "text": text, "parsed": parsed, "ad_hoc": True, "created_by": "copilot"})


# ------------------------------------------------------------------ the graph
class Orchestrator:
    def __init__(self, store: Store, bus: EventBus):
        self.store, self.bus = store, bus

    # --- public API
    def create_run(self, message: str, user: dict, intent: str = "", job_id: str = "", weights: dict = None,
                   top_n: int = 10, inject_failure: str = "", conversation_id: str = "", request_approvals: bool = True) -> dict:
        ci = classify_intent(message, intent)
        mt = re.search(r"top\s+(\d+)", message.lower())
        params = {"message": message, "top_n": int(mt.group(1)) if mt else top_n, "job_id": job_id, "weights": weights or {},
                  "inject_failure": inject_failure, "request_approvals": request_approvals, "conversation_id": conversation_id}
        run = self.store.insert("runs", {"message": message, "intent": ci["intent"], "intent_source": ci["source"], "status": "queued",
                                         "params": params, "plan": [], "results": {}, "final": None, "user": user.get("email"), "mode": llm.mode})
        return run

    def execute(self, run_id: str, resume: bool = False):
        run = self.store.get("runs", run_id)
        try:
            self._execute(run, resume)
        except Exception as e:  # last-resort guard so a run never stays 'running' forever
            self.bus.emit(run_id, "error", "orchestrator", f"Unhandled orchestrator error: {e}", level="error",
                          data={"trace": traceback.format_exc()[-800:]})
            self.store.update("runs", run_id, {"status": "failed", "error": str(e)})

    # --- internals
    def _execute(self, run: dict, resume: bool):
        run_id, params = run["id"], run["params"]
        ctx = Ctx(store=self.store, bus=self.bus, run_id=run_id, params=params)
        self.store.update("runs", run_id, {"status": "running", "started_at": now()})
        self.bus.emit(run_id, "run_status", "orchestrator", f"Run started ({run['intent']}, {llm.mode} mode)", data={"status": "running"})

        def save(state):
            self.store.update("runs", run_id, {"plan": state["plan"], "results": state["results"], "status": state.get("status", "running")})

        def pick_job():
            if run["intent"] == "match_role" and not params.get("job_id"):
                j = adhoc_job(self.store, params["message"])
                if j:
                    return j
            if params.get("job_id"):
                return self.store.get("jobs", params["job_id"])
            conv = self.store.get("conversations", params["conversation_id"]) if params.get("conversation_id") else None
            if conv and conv.get("context", {}).get("job_id"):
                j = self.store.get("jobs", conv["context"]["job_id"])
                if j:
                    return j
            jobs = [j for j in self.store.find("jobs", {"ad_hoc": {"$ne": True}}, sort=[("created_at", -1)])]
            return jobs[0] if jobs else None

        ctx.job = pick_job()
        ctx.weights = params.get("weights") or {}

        def orch_node(state: RunState) -> dict:
            self._maybe_delay()
            plan, results = state["plan"], state["results"]
            last = state.get("last")
            if not plan:
                if run["intent"] in NEEDS_JOB and not ctx.job:
                    self.bus.emit(run_id, "error", "orchestrator", "This request needs a job description. Add one in Opportunity Matching first.", level="error")
                    return {"status": "needs_input", "next": "end", "error": "No job description available"}
                plan = build_plan(run["intent"])
                self.bus.emit(run_id, "plan", "orchestrator",
                              f"Plan created: {len(plan)} steps across {len({s['agent'] for s in plan})} agents",
                              data={"plan": [{k: s[k] for k in ('id', 'agent', 'title', 'depends')} for s in plan], "intent_source": run["intent_source"],
                                    "job": ctx.job["title"] if ctx.job else None})
                state = {**state, "plan": plan}
            # evaluate last step
            rework = state.get("rework_count", 0)
            if last:
                step = next(s for s in plan if s["id"] == last["step_id"])
                if step["status"] == "failed":
                    crit = step["agent"] in ("data", "matching", "reasoning", "qa")
                    self.bus.emit(run_id, "error", "orchestrator", f"Step '{step['title']}' failed after retries: {step['error']}", level="error")
                    if crit:
                        save({**state, "status": "failed"})
                        return {"status": "failed", "next": "end", "plan": plan, "error": step["error"]}
                if step["agent"] == "qa" and step["action"] == "validate" and results.get("qa", {}).get("rework") and rework < 1:
                    rw = results["qa"]["rework"]
                    self.bus.emit(run_id, "message", "qa", f"Requested rework: {rw[0]['reason']}", to="orchestrator")
                    self.bus.emit(run_id, "message", "orchestrator", "Re-delegating to Reasoning Agent in strict mode (reflection loop)", to="reasoning")
                    nid = len(plan)
                    plan = plan + [
                        {"id": f"s{nid+1}", "agent": "reasoning", "action": "revise", "title": "Revise recommendation (strict evidence)", "depends": [step["id"]],
                         "params": {"strict": True}, "status": "pending", "attempts": 0, "started": None, "ended": None, "error": None},
                        {"id": f"s{nid+2}", "agent": "qa", "action": "revalidate", "title": "Re-validate revised analysis", "depends": [f"s{nid+1}"],
                         "params": {}, "status": "pending", "attempts": 0, "started": None, "ended": None, "error": None}]
                    # the automation step must wait for the revalidation
                    for s in plan:
                        if s["agent"] == "automation":
                            s["depends"] = [f"s{nid+2}"]
                    rework += 1
            save({**state, "plan": plan})
            done = {s["id"] for s in plan if s["status"] in ("done", "skipped")}
            runnable = [s for s in plan if s["status"] == "pending" and all(d in done for d in s["depends"])]
            if not runnable:
                final = self._finalize(ctx, run, {**state, "plan": plan, "rework_count": rework})
                status = "completed" if all(s["status"] == "done" for s in plan) else "partial"
                self.store.update("runs", run_id, {"plan": plan, "results": results, "final": final, "status": status, "ended_at": now()})
                self.bus.emit(run_id, "run_status", "orchestrator", f"Run {status}", data={"status": status})
                self._update_conversation(params, run, final, ctx.job)
                return {"plan": plan, "final": final, "status": status, "next": "end", "rework_count": rework}
            nxt = runnable[0]
            nxt["status"] = "running"
            self.bus.emit(run_id, "message", "orchestrator", f"Delegating: {nxt['title']}", to=nxt["agent"], data={"step": nxt["id"]})
            return {"plan": plan, "next": nxt["agent"], "last": {"step_id": nxt["id"]}, "rework_count": rework}

        def make_node(key):
            agent = AGENTS[key]

            def node(state: RunState) -> dict:
                sid = state["last"]["step_id"]
                plan = [dict(s) for s in state["plan"]]
                step = next(s for s in plan if s["id"] == sid)
                results = dict(state["results"])
                self._run_step(ctx, agent, step, {**state, "results": results}, results)
                save({**state, "plan": plan, "results": results})
                return {"plan": plan, "results": results}
            return node

        g = StateGraph(RunState)
        g.add_node("orchestrator", orch_node)
        for k in AGENTS:
            g.add_node(k, make_node(k))
        g.add_edge(START, "orchestrator")
        g.add_conditional_edges("orchestrator", lambda s: s["next"], {**{k: k for k in AGENTS}, "end": END})
        for k in AGENTS:
            g.add_edge(k, "orchestrator")
        app = g.compile()

        init: RunState = {"run_id": run_id, "plan": run["plan"] if resume else [], "results": run["results"] if resume else {},
                          "status": "running", "rework_count": 0}
        if resume:  # recovery: skip steps already done, re-queue failed/running ones
            for s in init["plan"]:
                if s["status"] in ("failed", "running"):
                    s["status"], s["error"], s["attempts"] = "pending", None, 0
            self.bus.emit(run_id, "run_status", "orchestrator", "Resuming run; completed steps are skipped (no duplicate work or actions)")
        out = app.invoke(init, {"recursion_limit": 80})
        if out.get("status") in ("needs_input", "failed"):
            self.store.update("runs", run_id, {"status": out["status"], "error": out.get("error"), "plan": out.get("plan", []), "ended_at": now()})
            self.bus.emit(run_id, "run_status", "orchestrator", f"Run {out['status']}: {out.get('error')}", level="error", data={"status": out["status"]})
            self._update_conversation(params, run, {"headline": out.get("error"), "summary": out.get("error"), "status": out["status"]}, ctx.job)

    def _maybe_delay(self):
        if settings.step_delay:
            time.sleep(settings.step_delay)

    def _run_step(self, ctx: Ctx, agent, step: dict, state: dict, results: dict):
        """Execute one step with status events, retries and fault isolation."""
        run_id = ctx.run_id
        max_attempts = settings.max_retries + 1
        step["started"] = step["started"] or now()
        while step["attempts"] < max_attempts:
            step["attempts"] += 1
            state_label = "active" if step["attempts"] == 1 else "retrying"
            self.bus.emit(run_id, "agent_status", agent.key, f"{agent.name}: {step['title']}" + (f" (attempt {step['attempts']})" if step["attempts"] > 1 else ""),
                          data={"state": state_label, "step": step["id"]})
            self._maybe_delay()
            try:
                if (ctx.params.get("inject_failure") == agent.key and settings.allow_fault_injection and step["attempts"] == 1):
                    raise RuntimeError("Injected transient fault (demo of recovery)")
                res = agent.execute(ctx, step, state)
                results[agent.key] = res
                step["status"], step["ended"], step["error"] = "done", now(), None
                self.bus.emit(run_id, "agent_status", agent.key, f"{agent.name} completed: {step['title']}", data={"state": "completed", "step": step["id"]})
                return
            except Exception as e:
                step["error"] = str(e)
                self.bus.emit(run_id, "error", agent.key, f"{agent.name} error: {e}", level="error", data={"step": step["id"], "attempt": step["attempts"]})
                if step["attempts"] < max_attempts:
                    time.sleep(0.05 * step["attempts"])
        step["status"], step["ended"] = "failed", now()
        self.bus.emit(run_id, "agent_status", agent.key, f"{agent.name} failed: {step['title']}", level="error", data={"state": "failed", "step": step["id"]})

    # ------------------------------------------------------------------ final composition
    def _finalize(self, ctx: Ctx, run: dict, state: dict) -> dict:
        r, intent = state["results"], run["intent"]
        f: dict = {"intent": intent, "mode": llm.mode, "job": ctx.job["title"] if ctx.job else None}
        d = r.get("data")
        if d:
            f["data_quality"] = {k: d[k] for k in ("documents", "profiles", "avg_completeness")}
            f["data_quality"].update(incomplete=len(d["incomplete"]), flagged=len(d["inconsistent"]), duplicates=len(d["duplicates"]))
        if "reasoning" in r:
            rs = r["reasoning"]
            f.update(shortlist=rs["shortlist"], scenarios=rs["scenarios"], chosen=rs["chosen_label"], rationale=rs["rationale"],
                     needs_more_info=rs["needs_more_info"], confidence=rs["mean_confidence"], policy=rs["policy"])
        if "matching" in r:
            f.update(bands=r["matching"]["bands"], weights=r["matching"]["weights"], distribution=r["matching"]["distribution"],
                     top_ranking=[{k: x[k] for k in ("rank", "name", "total", "band", "explanation")} for x in r["matching"]["ranking"][:10]])
        if "skills" in r:
            f["skill_gaps"] = r["skills"]["cohort_gaps"]
            f["training"] = {"cohort_programmes": r["skills"]["training"]["cohort"]}
            if intent in ("training", "skill_gap"):
                f["training"]["sample_individual"] = {cid: v for cid, v in list(r["skills"]["training"]["individual"].items())[:5]}
        if "research" in r:
            f["evidence"] = [{k: x[k] for k in ("source", "date", "verification", "text")} for x in r["research"]["references"][:5]]
            f["assumptions"] = r["research"]["assumptions"] + r.get("skills", {}).get("assumptions", [])
            if r["research"].get("answer"):
                f["answer"] = r["research"]["answer"]
                f["answer_source"] = r["research"]["answer_source"]
        if "automation" in r:
            f.update(report_id=r["automation"]["report_id"], approval_ids=r["automation"]["approval_ids"],
                     next_actions=r["automation"]["next_actions"], shortlist_id=r["automation"]["shortlist_id"])
        if "qa" in r:
            f["qa"] = {"verdict": r["qa"]["verdict"], "checks": r["qa"]["checks"]}
        f["reflection"] = r.get("reasoning", {}).get("reflection")
        f["headline"], f["summary"], f["summary_source"] = self._narrate(f, r, d)
        return f

    def _narrate(self, f: dict, r: dict, d: dict):
        if f.get("answer"):
            return "Answer from approved sources", f["answer"], f.get("answer_source", "")
        if d and d["profiles"] == 0:
            return "No resumes to analyse", "No candidate profiles are available yet. Upload resumes (PDF or DOCX) in Document Intelligence, or load the demo cohort.", "template"
        parts = []
        if d:
            parts.append(f"Analysed {d['profiles']} unique candidate profiles from {d['documents']} documents (average completeness {int(d['avg_completeness']*100)}%; "
                         f"{len(d['incomplete'])} incomplete, {len(d['inconsistent'])} flagged, {len(d['duplicates'])} duplicate excluded).")
        if f.get("skill_gaps"):
            g = f["skill_gaps"][0]
            parts.append(f"The largest skill gap is {g['skill']}, missing for {g['pct_missing']}% of candidates.")
        if f.get("shortlist"):
            top = f["shortlist"][:3]
            parts.append(f"Recommended {len(f['shortlist'])} candidates for human review using the '{f['chosen']}' strategy "
                         f"(top: {', '.join(c['name'] + ' ' + str(c['score']) for c in top)}; mean confidence {f['confidence']}).")
        if f.get("qa"):
            parts.append(f"Quality assurance verdict: {f['qa']['verdict']}.")
        if f.get("approval_ids"):
            parts.append(f"{len(f['approval_ids'])} action(s) await your approval; nothing has been sent.")
        template = " ".join(parts) or "Request processed."
        headline = f"{f['job']}: shortlist ready for review" if f.get("shortlist") else "Analysis complete"
        if llm.available:
            try:
                txt = llm.complete("Summarise this analysis for a placement coordinator in <=110 words using ONLY the facts given. "
                                   "Mention that humans make the final decisions.", template + "\n" + str({k: f.get(k) for k in ('bands', 'confidence', 'assumptions')}), 350)
                return headline, txt, "llm"
            except LLMError:
                pass
        return headline, template, "template (demo mode)"

    def _update_conversation(self, params, run, final, job):
        cid = params.get("conversation_id")
        conv = self.store.get("conversations", cid) if cid else None
        if not conv:
            return
        ctxd = dict(conv.get("context", {}))
        ctxd.update(last_run_id=run["id"], last_intent=run["intent"])
        if job:
            ctxd["job_id"] = job["id"]
        msgs = conv["messages"] + [{"role": "assistant", "run_id": run["id"], "headline": final.get("headline"), "text": final.get("summary"), "ts": now()}]
        self.store.update("conversations", cid, {"context": ctxd, "messages": msgs})
