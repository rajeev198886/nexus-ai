"""Explainable candidate-job matching with adjustable weights.

Scoring uses ONLY job-relevant features: skills, semantic text similarity, experience, education (CGPA + field
relevance) and projects. Name, gender, age, photo, location and institution are never used (see PROTECTED_ATTRIBUTES).
"""
import re
from typing import Optional
from ..config import settings

DEFAULT_WEIGHTS = {"skills": 0.40, "semantic": 0.20, "experience": 0.10, "education": 0.10, "projects": 0.20}
SCORING_FEATURES = ["skills", "semantic", "experience", "education", "projects"]
PROTECTED_ATTRIBUTES = ["name", "gender", "age", "photo", "location", "institution", "religion", "caste", "marital_status"]


def normalize_weights(w: Optional[dict]) -> dict:
    w = {k: max(0.0, float((w or {}).get(k, DEFAULT_WEIGHTS[k]))) for k in DEFAULT_WEIGHTS}
    total = sum(w.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {k: round(v / total, 4) for k, v in w.items()}


# ------------------------------------------------------------------ semantic similarity
_st_model = None


def embedder_name() -> str:
    if settings.use_sentence_transformers:
        try:
            import sentence_transformers  # noqa
            return f"sentence-transformers:{settings.embedding_model}"
        except ImportError:
            pass
    return "tfidf-cosine (fallback)"


def candidate_text(p: dict) -> str:
    parts = [" ".join(p.get("skills", [])), p.get("summary", "")]
    parts += [f"{x['title']} {x['text']}" for x in p.get("projects", [])]
    parts += [f"{x['role']} {x['text']}" for x in p.get("experience", [])]
    return " ".join(parts)


def semantic_scores(jd_text: str, texts: list) -> list:
    """Return similarity in [0,1] between the JD and each candidate text."""
    if not texts:
        return []
    if settings.use_sentence_transformers:
        try:
            global _st_model
            from sentence_transformers import SentenceTransformer, util
            _st_model = _st_model or SentenceTransformer(settings.embedding_model)
            sims = util.cos_sim(_st_model.encode([jd_text]), _st_model.encode(texts))[0].tolist()
            return [max(0.0, min(1.0, s)) for s in sims]
        except Exception:
            pass
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    m = vec.fit_transform([jd_text] + texts)
    sims = cosine_similarity(m[0], m[1:])[0]
    top = float(sims.max()) or 1.0
    return [float(s / top) for s in sims]  # relative to the best in the cohort


# ------------------------------------------------------------------ component scores
def _education_score(p: dict, jd: dict):
    eds = p.get("education", [])
    cg = next((e["cgpa"] for e in sorted(eds, key=lambda e: e.get("year") or 0, reverse=True) if e.get("cgpa") is not None), None)
    cg_score = 0.5 if cg is None or cg > 10 else max(0.0, min(1.0, (cg - 5) / 3))
    kws = jd.get("degree_keywords", [])
    rel = any(any(k in (e["degree"] or "").lower() for k in kws) for e in eds)
    deg_score = 1.0 if rel else (0.6 if eds else 0.4)
    return 0.7 * cg_score + 0.3 * deg_score, cg


def score_candidate(p: dict, jd: dict, weights: dict, sem: float) -> dict:
    cand = set(p.get("skills", []))
    req, pref = jd.get("required_skills", []), jd.get("preferred_skills", [])
    matched_req = [s for s in req if s in cand]
    missing_req = [s for s in req if s not in cand]
    matched_pref = [s for s in pref if s in cand]
    req_cov = len(matched_req) / len(req) if req else 1.0
    pref_cov = len(matched_pref) / len(pref) if pref else None
    skills = req_cov if pref_cov is None else 0.8 * req_cov + 0.2 * pref_cov

    target = jd.get("min_experience_months") or 6
    experience = min(1.0, p.get("experience_months", 0) / target)

    education, cgpa = _education_score(p, jd)

    jd_sk = set(req) | set(pref)
    projs = p.get("projects", [])
    relevant = [x for x in projs if jd_sk & set(x.get("skills", []))]
    projects = min(1.0, len(relevant) / 3) * 0.8 + min(1.0, len(projs) / 3) * 0.2

    comps = {"skills": skills, "semantic": sem, "experience": experience, "education": education, "projects": projects}
    contrib = {k: round(weights[k] * comps[k] * 100, 2) for k in comps}
    total = round(sum(contrib.values()), 2)

    evidenced = [s for s in matched_req if any(not e.startswith("skills section") for e in p.get("skill_evidence", {}).get(s, []))]
    strengths, gaps = [], []
    if matched_req:
        strengths.append(f"Matches {len(matched_req)}/{len(req)} required skills ({', '.join(matched_req[:6])})")
    if evidenced:
        strengths.append(f"{len(evidenced)} required skills are backed by project/experience evidence")
    if relevant:
        strengths.append(f"{len(relevant)} project(s) use job-relevant skills")
    if p.get("experience_months", 0) >= target:
        strengths.append(f"{p['experience_months']} months of experience meets the target")
    if cgpa is not None and cgpa >= 8:
        strengths.append(f"Strong academic record (CGPA {cgpa})")
    if missing_req:
        gaps.append(f"Missing required skills: {', '.join(missing_req)}")
    if matched_req and len(evidenced) < len(matched_req):
        gaps.append(f"{len(matched_req) - len(evidenced)} matched skills are listed without project/experience evidence")
    if p.get("experience_months", 0) < target:
        gaps.append("Limited hands-on experience relative to the target")
    if not projs:
        gaps.append("No projects found in the resume")

    band = "strong" if total >= 70 else "potential" if total >= 50 else "developing"
    return {
        "candidate_id": p["candidate_id"], "name": p["name"], "total": total, "band": band,
        "components": {k: round(v, 3) for k, v in comps.items()}, "contributions": contrib,
        "matched_required": matched_req, "missing_required": missing_req, "matched_preferred": matched_pref,
        "evidenced_required": evidenced, "strengths": strengths, "gaps": gaps,
        "explanation": f"Score {total}/100 = " + " + ".join(f"{k} {contrib[k]}" for k in comps if weights[k] > 0),
    }


def rank(profiles: list, jd: dict, weights: Optional[dict] = None, jd_text: str = "") -> list:
    """profiles must each carry candidate_id. Returns scored list, best first."""
    w = normalize_weights(weights)
    jd_doc = jd_text or " ".join(jd.get("required_skills", []) + jd.get("preferred_skills", []) + [jd.get("title", "")])
    sems = semantic_scores(jd_doc, [candidate_text(p) for p in profiles])
    out = [score_candidate(p, jd, w, s) for p, s in zip(profiles, sems)]
    out.sort(key=lambda r: (-r["total"], r["name"]))
    for i, r in enumerate(out, 1):
        r["rank"] = i
    return out
