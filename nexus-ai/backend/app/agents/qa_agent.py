import re
from .base import BaseAgent, Ctx
from ..services import bias

BANNED = re.compile(r"\b(rejected|eliminated|disqualified|auto-reject)\b", re.I)


class QualityAssuranceAgent(BaseAgent):
    key = "qa"
    name = "Quality Assurance Agent"
    role = "Validates outputs, detects conflicts, checks factual consistency and flags unsupported conclusions"
    description = "Independent cross-checks against the database: score arithmetic, shortlist integrity, evidence, fairness, approval gating."
    tools: list = []

    def execute(self, ctx: Ctx, step: dict, state: dict) -> dict:
        r = state["results"]
        checks, rework = [], []

        def add(name, ok, detail, severity="fail", fix=None):
            status = "pass" if ok else severity
            checks.append({"name": name, "status": status, "detail": detail})
            if not ok and fix:
                rework.append(fix)

        if "matching" in r:
            ranking = r["matching"]["ranking"]
            w = r["matching"]["weights"]
            bad = [x["name"] for x in ranking
                   if abs(sum(x["contributions"].values()) - x["total"]) > 0.05
                   or abs(sum(w[k] * x["components"][k] * 100 for k in w) - x["total"]) > 0.1]
            add("Score arithmetic", not bad, "Every total equals the weighted sum of its components" if not bad else f"Mismatch for: {', '.join(bad[:5])}",
                fix={"agent": "matching", "reason": "score arithmetic mismatch"} if bad else None)
            add("Weights normalised", abs(sum(w.values()) - 1) < 0.01, f"Weights sum to {sum(w.values()):.3f}")
        if "reasoning" in r and "matching" in r:
            sl = r["reasoning"]["shortlist"]
            ids = [c["candidate_id"] for c in sl]
            rank_ids = {x["candidate_id"]: x for x in r["matching"]["ranking"]}
            missing = [i for i in ids if i not in rank_ids or not ctx.store.get("candidates", i)]
            add("Shortlist integrity", not missing and len(ids) == len(set(ids)), "All shortlisted candidates exist and are unique" if not missing else f"Unknown candidates: {missing}",
                fix={"agent": "reasoning", "reason": "invalid shortlist entries"} if missing else None)
            n = max(1, len(ids))
            far = [c["name"] for c in sl if c["candidate_id"] in rank_ids and rank_ids[c["candidate_id"]]["rank"] > 2 * n + 3]
            add("Recommendation vs ranking conflict", not far,
                "Shortlist is consistent with weighted ranking" if not far else f"Ranked far below cutoff yet recommended: {', '.join(far)}",
                severity="warn", fix={"agent": "reasoning", "reason": "shortlist conflicts with ranking"} if far else None)
            unsupported = []
            for c in sl:
                prof = ctx.store.get("candidates", c["candidate_id"]) or {}
                if any(s not in prof.get("skills", []) for s in c["matched_required"]):
                    unsupported.append(c["name"])
            add("Claims verified against source profiles", not unsupported,
                "Every matched skill exists in the candidate profile" if not unsupported else f"Unsupported skill claims: {', '.join(unsupported)}",
                fix={"agent": "reasoning", "reason": "unsupported skill claims"} if unsupported else None)
            weak = [c["name"] for c in sl if c["confidence"] < 0.5]
            add("Low-confidence recommendations", not weak, "All recommendations have confidence >= 0.5" if not weak else f"Low confidence: {', '.join(weak)}", severity="warn")
            add("Confidence range", all(0 <= c["confidence"] <= 1 for c in sl), "Confidence values within [0,1]")
            fc = bias.fairness_check(r["matching"]["ranking"], {p["candidate_id"]: p for p in ctx.load_profiles(list(rank_ids))}, set(ids))
            add("Fairness screening", not fc["flags"], "No group-level disparity signals" if not fc["flags"] else " | ".join(fc["flags"]), severity="warn")
        if "automation" in r:
            aps = [ctx.store.get("approvals", a) for a in r["automation"]["approval_ids"]]
            gate_ok = all(a and a["status"] in ("pending", "approved", "rejected") for a in aps) and (
                ctx.store.count("outbox", {"run_id": ctx.run_id}) == 0 or
                all(a["status"] == "approved" for a in aps if a and a["type"] == "notify_candidates"))
            add("Human-in-the-loop gate", gate_ok, f"{len(aps)} action(s) awaiting/under human decision; no unapproved external send")
            hits = [m for m in BANNED.findall(str(r["reasoning"]["shortlist"]) + str(r["automation"]))] if "reasoning" in r else []
            add("No automatic rejection", not hits, "No rejection/elimination language or action produced" if not hits else f"Found: {set(hits)}")
        if "research" in r:
            refs = r["research"]["references"]
            add("Source provenance", all(x.get("source") and x.get("date") for x in refs), f"{len(refs)} references carry source and date; assumptions listed separately", severity="warn")
        if "skills" in r and "data" in r:
            ok = all(set(v["missing"]) | set(v["evidenced"]) | set(v["claimed_only"]) == set(r["skills"]["required"]) for v in r["skills"]["per_candidate"].values())
            add("Skill matrix consistency", ok, "Each candidate's matrix covers every required skill exactly once")
        if "data" in r and r["data"]["profiles"] == 0:
            add("Data available", False, "No candidate profiles available - upload resumes first")

        fails = [c for c in checks if c["status"] == "fail"]
        warns = [c for c in checks if c["status"] == "warn"]
        verdict = "fail" if fails else "warn" if warns else "pass"
        ctx.msg(self.key, "orchestrator", f"Validation {verdict.upper()}: {len(checks)-len(fails)-len(warns)} passed, {len(warns)} warning(s), {len(fails)} failure(s)")
        for c in fails + warns:
            ctx.bus.emit(ctx.run_id, "validation", self.key, f"{c['name']}: {c['detail']}", level="warn" if c["status"] == "warn" else "error")
        return {"verdict": verdict, "checks": checks, "rework": rework, "action": step["action"]}
