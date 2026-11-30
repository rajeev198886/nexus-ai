from collections import Counter
from .base import BaseAgent, Ctx


class DataIntelligenceAgent(BaseAgent):
    key = "data"
    name = "Data Intelligence Agent"
    role = "Reads documents, extracts structured profiles, finds missing and inconsistent data"
    description = "Validates every uploaded resume, builds structured profiles, flags incomplete, inconsistent and duplicate records."
    tools = ["extract_profile"]

    def execute(self, ctx: Ctx, step: dict, state: dict) -> dict:
        docs = ctx.store.find("documents")
        wanted = ctx.params.get("doc_ids")
        if wanted:
            docs = [d for d in docs if d["id"] in wanted]
        profiles, seen_email, seen_hash, dups = [], {}, {}, []
        for d in docs:
            c = ctx.store.find_one("candidates", {"doc_id": d["id"]}) or self.call(ctx, "extract_profile", doc_id=d["id"])
            first = seen_hash.get(d["text_hash"]) or (seen_email.get(c.get("email")) if c.get("email") else None)
            if first:
                dups.append({"candidate_id": c["id"], "name": c["name"], "duplicate_of": first})
                ctx.store.update("candidates", c["id"], {"duplicate_of": first})
                continue
            seen_hash[d["text_hash"]] = c["id"]
            if c.get("email"):
                seen_email[c["email"]] = c["id"]
            if c.get("duplicate_of"):
                ctx.store.update("candidates", c["id"], {"duplicate_of": None})
            profiles.append(c)
        incomplete = [{"candidate_id": p["id"], "name": p["name"], "missing": p["missing_fields"], "completeness": p["completeness"]}
                      for p in profiles if p["missing_fields"]]
        flagged = [{"candidate_id": p["id"], "name": p["name"], "flags": p["flags"]} for p in profiles if p["flags"]]
        miss_counter = Counter(f for p in profiles for f in p["missing_fields"])
        avg = round(sum(p["completeness"] for p in profiles) / len(profiles), 2) if profiles else 0
        res = {"documents": len(docs), "profiles": len(profiles), "candidate_ids": [p["id"] for p in profiles],
               "avg_completeness": avg, "incomplete": incomplete, "inconsistent": flagged, "duplicates": dups,
               "missing_field_counts": dict(miss_counter), "source": "rule-based extraction (PyMuPDF / python-docx + taxonomy)"}
        ctx.msg(self.key, "skills", f"{len(profiles)} profiles ready; {len(incomplete)} incomplete, {len(flagged)} flagged, {len(dups)} duplicate(s) excluded")
        ctx.msg(self.key, "matching", f"Candidate pool finalised: {len(profiles)} unique profiles")
        return res
