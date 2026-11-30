from collections import Counter
from .base import BaseAgent, Ctx
from ..services import taxonomy

DEFAULT_CORE = ["python", "sql", "git", "rest api", "data structures", "oop"]


class SkillIntelligenceAgent(BaseAgent):
    key = "skills"
    name = "Skill Intelligence Agent"
    role = "Identifies skills, detects gaps and recommends learning paths"
    description = "Builds the skill matrix, separates claimed from evidenced skills, finds cohort gaps and proposes training."
    tools = ["get_training_path"]

    def execute(self, ctx: Ctx, step: dict, state: dict) -> dict:
        ids = state["results"]["data"]["candidate_ids"]
        profiles = ctx.load_profiles(ids)
        assumptions = []
        if ctx.job:
            req, pref, title = ctx.job["parsed"]["required_skills"], ctx.job["parsed"]["preferred_skills"], ctx.job["title"]
        else:
            req, pref, title = DEFAULT_CORE, [], "core software-developer skills (assumed - no job description selected)"
            assumptions.append("No job description selected: gaps are measured against a default core skill set "
                               f"({', '.join(DEFAULT_CORE)}). This is an assumption, not a verified requirement.")
        n = len(profiles) or 1
        miss, dist, per = Counter(), Counter(), {}
        for p in profiles:
            have = set(p["skills"])
            dist.update(have)
            m = [s for s in req if s not in have]
            miss.update(m)
            ev = [s for s in req if s in have and any(not e.startswith("skills section") for e in p["skill_evidence"].get(s, []))]
            per[p["id"]] = {"name": p["name"], "missing": m, "evidenced": ev,
                            "claimed_only": [s for s in req if s in have and s not in ev]}
        cohort = [{"skill": s, "missing": miss[s], "pct_missing": round(100 * miss[s] / n, 1),
                   "severity": "high" if miss[s] / n > 0.4 else "medium" if miss[s] / n > 0.2 else "low"}
                  for s in req]
        cohort.sort(key=lambda r: -r["pct_missing"])
        cohort_programmes = []
        for g in cohort:
            if g["pct_missing"] > 40:
                cohort_programmes.append({**self.call(ctx, "get_training_path", skill=g["skill"]), "skill": g["skill"],
                                          "reason": f"{g['pct_missing']}% of candidates lack it (project default threshold: 40%)"})
        individual = {}
        for cid, info in per.items():
            gaps = sorted(info["missing"], key=lambda s: -miss[s])[:3]
            individual[cid] = [{**self.call(ctx, "get_training_path", skill=s), "skill": s} for s in gaps]
        cats = Counter()
        for p in profiles:
            cats.update(p["skills_by_category"].keys())
        res = {"target": title, "required": req, "preferred": pref, "cohort_gaps": cohort, "per_candidate": per,
               "skill_distribution": [{"skill": s, "count": c} for s, c in dist.most_common(15)],
               "category_coverage": [{"category": c, "candidates": k} for c, k in cats.most_common()],
               "training": {"cohort": cohort_programmes, "individual": individual}, "assumptions": assumptions}
        top = cohort[0] if cohort else None
        ctx.msg(self.key, "reasoning", f"Largest cohort gap: {top['skill']} ({top['pct_missing']}% missing)" if top else "No gaps found")
        return res
