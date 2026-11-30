from .base import BaseAgent, Ctx
from ..services import matching


class OpportunityMatchingAgent(BaseAgent):
    key = "matching"
    name = "Opportunity Matching Agent"
    role = "Scores candidates against job requirements with explainable, adjustable weights"
    description = "Weighted scoring across skills, semantic similarity, experience, education and projects with per-candidate explanations."
    tools = ["rank_candidates"]

    def execute(self, ctx: Ctx, step: dict, state: dict) -> dict:
        profiles = ctx.load_profiles(state["results"]["data"]["candidate_ids"])
        w = matching.normalize_weights(ctx.weights)
        ranking = self.call(ctx, "rank_candidates", profiles=profiles, job=ctx.job, weights=w)
        bins = [0] * 10
        for r in ranking:
            bins[min(9, int(r["total"] // 10))] += 1
        res = {"job_id": ctx.job["id"], "job_title": ctx.job["title"], "weights": w, "embedder": matching.embedder_name(),
               "ranking": ranking, "distribution": [{"range": f"{i*10}-{i*10+9}", "count": c} for i, c in enumerate(bins)],
               "bands": {b: sum(1 for r in ranking if r["band"] == b) for b in ("strong", "potential", "developing")}}
        if ranking:
            ctx.msg(self.key, "reasoning", f"Ranked {len(ranking)} candidates; top: {ranking[0]['name']} ({ranking[0]['total']}); "
                                          f"{res['bands']['strong']} strong, {res['bands']['potential']} potential")
        return res
