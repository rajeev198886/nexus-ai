import re
from .base import BaseAgent, Ctx
from ..services.llm import LLMError


class ResearchAgent(BaseAgent):
    key = "research"
    name = "Research Agent"
    role = "Retrieves requirements and policy from approved sources, separating verified facts from assumptions"
    description = "RAG over the curated knowledge base and uploaded documents. Every reference carries source, date and verification status."
    tools = ["search_knowledge"]

    def execute(self, ctx: Ctx, step: dict, state: dict) -> dict:
        action = step["action"]
        question = ctx.params.get("message", "")
        if action == "answer":
            queries = [question]
        else:
            title = ctx.job["title"] if ctx.job else "software developer"
            skills = " ".join(ctx.job["parsed"]["required_skills"]) if ctx.job else ""
            queries = [f"{title} role required skills {skills}", "human oversight fair hiring policy no automatic rejection",
                       "cohort training programme threshold readiness report"]
        refs, seen = [], set()
        for q in queries:
            for h in self.call(ctx, "search_knowledge", query=q, k=3):
                key = (h["source"], h["text"][:60])
                if key not in seen:
                    seen.add(key)
                    refs.append({**h, "text": h["text"][:500], "query": q})
        verified = [r for r in refs if r["verification"] == "internal-curated"]
        user_docs = [r for r in refs if r["scope"] == "resume"]
        assumptions = ["Knowledge-base notes are internal, project-curated guidance (not external market research).",
                       "Thresholds such as the 40% cohort-gap trigger are configurable project defaults."]
        res = {"queries": queries, "references": refs[:8], "verified_count": len(verified), "user_document_hits": len(user_docs),
               "assumptions": assumptions}
        if action == "answer":
            if not refs:
                res["answer"] = "No approved source or uploaded document covers this question."
                res["answer_source"] = "none"
            else:
                try:
                    ctx_txt = "\n\n".join(f"[{i+1}] ({r['source']}, {r['date']}) {r['text']}" for i, r in enumerate(refs[:5]))
                    res["answer"] = ctx.llm.complete("Answer ONLY from the numbered sources; cite them like [1]. If they do not contain the answer, say so.",
                                                     f"Question: {question}\n\nSources:\n{ctx_txt}", 500)
                    res["answer_source"] = "llm"
                except LLMError:
                    top = refs[0]
                    res["answer"] = f"From {top['source']} ({top['date']}): " + re.sub(r"\s+", " ", top["text"])[:420]
                    res["answer_source"] = "extractive (demo mode - top retrieved passage, no LLM)"
        ctx.msg(self.key, "reasoning", f"{len(refs)} references retrieved ({len(verified)} from curated KB, {len(user_docs)} from uploaded docs)")
        return res
