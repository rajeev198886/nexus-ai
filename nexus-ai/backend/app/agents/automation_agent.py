from .base import BaseAgent, Ctx


class AutomationAgent(BaseAgent):
    key = "automation"
    name = "Automation Agent"
    role = "Generates reports, prepares shortlists and drafts communications; external actions only after human approval"
    description = "Creates the placement report, a draft shortlist and approval requests. It cannot send anything without an approved decision."
    tools = ["generate_report", "create_approval"]

    def execute(self, ctx: Ctx, step: dict, state: dict) -> dict:
        r = state["results"]
        sl = r["reasoning"]["shortlist"]
        existing = ctx.store.find_one("shortlists", {"run_id": ctx.run_id})
        shortlist = existing or ctx.store.insert("shortlists", {
            "run_id": ctx.run_id, "job_id": ctx.job["id"], "job_title": ctx.job["title"], "status": "draft - pending human review",
            "candidates": [{k: c[k] for k in ("candidate_id", "name", "score", "confidence", "rank")} for c in sl]})
        report = self.call(ctx, "generate_report", state=state)
        approvals = []
        if ctx.params.get("request_approvals", True) and sl:
            approvals.append(self.call(ctx, "create_approval", type="share_shortlist",
                                       title=f"Share shortlist ({len(sl)} candidates) for '{ctx.job['title']}' with the recruiting team",
                                       payload={"shortlist_id": shortlist["id"], "candidate_ids": [c["candidate_id"] for c in sl]}))
            msgs = []
            for c in sl:
                p = ctx.store.get("candidates", c["candidate_id"])
                if p and p.get("email"):
                    msgs.append({"candidate_id": c["candidate_id"], "to": p["email"], "subject": f"Next steps: {ctx.job['title']} placement process",
                                 "body": f"Dear {p['name']},\n\nYour profile has been selected for review in the {ctx.job['title']} placement process. "
                                         "A member of the placement team will contact you with details of the next stage. "
                                         "This message is not a final selection decision.\n\nPlacement Cell"})
            if msgs:
                approvals.append(self.call(ctx, "create_approval", type="notify_candidates",
                                           title=f"Send {len(msgs)} candidate notification emails (draft)", payload={"messages": msgs}))
        ctx.msg(self.key, "qa", f"Draft shortlist, report and {len(approvals)} approval request(s) prepared; nothing has been sent")
        return {"shortlist_id": shortlist["id"], "report_id": report["id"], "approval_ids": [a["id"] for a in approvals],
                "status": "awaiting human approval" if approvals else "report generated",
                "next_actions": ["Review the ranked shortlist and explanations", "Approve or reject each pending action in Workflow Automation",
                                 "Schedule technical assessments for approved candidates", "Enrol non-shortlisted candidates in the recommended training"]}
