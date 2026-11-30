from .base import BaseAgent, Ctx
from ..services.llm import LLMError


def _ev_ratio(r):
    return len(r["evidenced_required"]) / max(1, len(r["matched_required"])) if r["matched_required"] else 0.0


class ReasoningAgent(BaseAgent):
    key = "reasoning"
    name = "Reasoning Agent"
    role = "Compares alternative decisions, weighs evidence and explains recommendations with confidence and uncertainty"
    description = "Builds competing shortlist strategies, scores them on evidence, self-reviews (reflection) and explains the choice."
    tools: list = []

    def execute(self, ctx: Ctx, step: dict, state: dict) -> dict:
        strict = bool(step.get("params", {}).get("strict"))
        mres = state["results"]["matching"]
        ranking = mres["ranking"]
        n = int(ctx.params.get("top_n") or 10)
        n = max(1, min(n, len(ranking))) if ranking else 0
        profiles = {p["candidate_id"]: p for p in ctx.load_profiles([r["candidate_id"] for r in ranking])}
        req = ctx.job["parsed"]["required_skills"]

        def cov(r): return len(r["matched_required"]) / len(req) if req else 1.0
        strategies = {
            "A": ("Skills-first", sorted(ranking, key=lambda r: (-cov(r), -_ev_ratio(r), -r["total"]))),
            "B": ("Balanced weighted score", ranking),
            "C": ("Potential-first (trainable gaps)", sorted([r for r in ranking if cov(r) >= 0.4] or ranking,
                  key=lambda r: -(0.4 * r["components"]["projects"] + 0.3 * r["components"]["education"] + 0.3 * r["components"]["skills"]))),
        }
        base_ids = {r["candidate_id"] for r in ranking[:n]}
        scenarios = []
        for k, (label, lst) in strategies.items():
            top = lst[:n]
            if not top:
                continue
            avg_total = sum(r["total"] for r in top) / len(top)
            avg_ev = sum(_ev_ratio(r) for r in top) / len(top)
            avg_comp = sum(profiles[r["candidate_id"]]["completeness"] for r in top) / len(top)
            full_cov = sum(1 for r in top if not r["missing_required"])
            composite = round(0.5 * avg_total / 100 + 0.3 * avg_ev + 0.2 * avg_comp, 3)
            scenarios.append({"id": k, "label": label, "avg_score": round(avg_total, 1), "avg_evidence_ratio": round(avg_ev, 2),
                              "avg_completeness": round(avg_comp, 2), "fully_matching": full_cov, "composite": composite,
                              "overlap_with_balanced": len({r["candidate_id"] for r in top} & base_ids), "candidate_ids": [r["candidate_id"] for r in top]})
        chosen = max(scenarios, key=lambda s: s["composite"]) if scenarios else None
        sel = {r["candidate_id"]: r for r in ranking}
        order = [sel[c] for c in chosen["candidate_ids"]] if chosen else []

        # ---- reflection: self-review before presenting
        revisions, needs_info, final = [], [], []
        pool = list(order)
        backfill = [r for r in strategies["B"][1] if r["candidate_id"] not in {x["candidate_id"] for x in order}]
        for r in pool + backfill:
            if len(final) >= n:
                break
            p = profiles[r["candidate_id"]]
            problems = []
            if req and not r["matched_required"]:
                problems.append("no required skill matched")
            if p["completeness"] < 0.5:
                problems.append(f"profile only {int(p['completeness']*100)}% complete")
            if strict and req and not r["evidenced_required"]:
                problems.append("no required skill backed by project/experience evidence")
            if problems:
                needs_info.append({"candidate_id": r["candidate_id"], "name": r["name"], "reasons": problems})
                if r in pool:
                    revisions.append(f"Removed {r['name']} from shortlist: {'; '.join(problems)}")
                continue
            final.append(r)
        final.sort(key=lambda r: (-r["total"], r["name"]))
        ctx.reflect(self.key, f"Self-review complete: {len(revisions)} revision(s)" + (" (strict mode)" if strict else ""), revisions=revisions)

        scored = []
        for i, r in enumerate(final):
            p = profiles[r["candidate_id"]]
            nxt = final[i + 1]["total"] if i + 1 < len(final) else r["total"]
            margin = min(1.0, abs(r["total"] - nxt) / 10)
            conf = round(0.45 * p["completeness"] + 0.35 * _ev_ratio(r) + 0.10 * margin + 0.10 * (1 if not r["missing_required"] else 0.4), 2)
            unc = []
            if p["completeness"] < 0.8: unc.append(f"Missing profile fields: {', '.join(p['missing_fields'])}")
            if r["matched_required"] and len(r["evidenced_required"]) < len(r["matched_required"]):
                unc.append("Some matched skills are claims without project/experience evidence")
            if p["flags"]: unc.append("Data flags: " + "; ".join(p["flags"]))
            if margin < 0.2: unc.append("Score is within ~2 points of neighbouring candidates; ordering is not decisive")
            scored.append({"candidate_id": r["candidate_id"], "name": r["name"], "rank": r["rank"], "score": r["total"], "band": r["band"],
                           "confidence": conf, "uncertainty": unc, "strengths": r["strengths"], "gaps": r["gaps"],
                           "matched_required": r["matched_required"], "missing_required": r["missing_required"],
                           "evidence": {s: p["skill_evidence"].get(s, []) for s in r["matched_required"]},
                           "status": "recommended for human review"})
        rationale, src = None, "template (demo mode)"
        if chosen:
            rationale = (f"Strategy '{chosen['label']}' scored highest on a composite of mean match score ({chosen['avg_score']}), "
                         f"evidence ratio ({chosen['avg_evidence_ratio']}) and data completeness ({chosen['avg_completeness']}). "
                         f"{chosen['fully_matching']} of {n} candidates match every required skill.")
            try:
                rationale = ctx.llm.complete("You explain hiring-support recommendations. Use ONLY the JSON facts provided. Max 90 words. "
                                             "State that a human makes the final decision.",
                                             str({"scenarios": scenarios, "chosen": chosen["label"], "revisions": revisions}), 300)
                src = "llm"
            except LLMError:
                pass
        res = {"scenarios": scenarios, "chosen": chosen["id"] if chosen else None, "chosen_label": chosen["label"] if chosen else None,
               "rationale": rationale, "rationale_source": src, "shortlist": scored, "needs_more_info": needs_info,
               "not_shortlisted": len(ranking) - len(scored),
               "mean_confidence": round(sum(s["confidence"] for s in scored) / len(scored), 2) if scored else 0,
               "reflection": {"revisions": revisions, "strict": strict},
               "policy": "Candidates outside the shortlist are NOT rejected; they are referred to training and remain available for human review."}
        if chosen:
            ctx.msg(self.key, "qa", f"Recommending {len(scored)} candidates via '{chosen['label']}' (mean confidence {res['mean_confidence']})")
        return res
