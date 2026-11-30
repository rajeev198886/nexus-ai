"""Fairness / bias monitoring. These are *screening signals* for a human reviewer, not proof of (non-)discrimination."""
from collections import defaultdict
from .matching import SCORING_FEATURES, PROTECTED_ATTRIBUTES


def fairness_check(ranked: list, profiles_by_id: dict, shortlist_ids: set, min_group: int = 3) -> dict:
    def inst(p):
        eds = p.get("education") or []
        return (eds[0].get("institution") if eds and eds[0].get("institution") else "Unknown")
    groups = defaultdict(list)
    for r in ranked:
        groups[inst(profiles_by_id[r["candidate_id"]])].append(r)
    rows = []
    for g, items in groups.items():
        if len(items) >= min_group:
            rows.append({"group": g, "n": len(items), "mean_score": round(sum(i["total"] for i in items) / len(items), 1),
                         "shortlist_rate": round(sum(1 for i in items if i["candidate_id"] in shortlist_ids) / len(items), 2)})
    flags = []
    if len(rows) >= 2:
        gap = max(r["mean_score"] for r in rows) - min(r["mean_score"] for r in rows)
        if gap > 15:
            flags.append(f"Mean score differs by {gap:.1f} points across institution groups. Institution is NOT a scoring feature; "
                         "review whether skill/experience opportunity gaps explain this.")
        rates = [r["shortlist_rate"] for r in rows]
        if max(rates) > 0 and min(rates) / max(rates) < 0.8:
            flags.append("Shortlist selection rate for at least one institution group is below 80% of the highest group "
                         "(four-fifths screening rule). Human review recommended.")
    return {"features_used": SCORING_FEATURES, "protected_attributes_excluded": PROTECTED_ATTRIBUTES,
            "group_stats": sorted(rows, key=lambda r: -r["mean_score"]), "flags": flags,
            "note": "Screening signal only. Small groups (<%d) are suppressed. CGPA can act as a proxy for opportunity; "
                    "weights are adjustable by the recruiter." % min_group}
