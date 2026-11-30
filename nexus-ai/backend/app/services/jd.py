"""Job description parsing."""
import re
from . import taxonomy

REQ_MARK = re.compile(r"(required|must[- ]have|requirements|qualifications|what you.ll need|mandatory)", re.I)
PREF_MARK = re.compile(r"(preferred|nice[- ]to[- ]have|good to have|bonus|plus|optional)", re.I)
DEGREE_KW = ["computer", "information technology", "software", "data science", "electronics", "electrical",
             "artificial intelligence", "bca", "mca", "engineering"]


def parse_jd(text: str, title: str = "") -> dict:
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if not title:
        m = re.search(r"(?:title|role|position)\s*[:\-]\s*(.+)", text, re.I)
        title = m.group(1).strip() if m else (lines[0][:80] if lines else "Untitled role")
    mode, req, pref = "req", set(), set()
    for l in lines:
        if len(l) < 70 and l.endswith(":") or (len(l) < 40 and (REQ_MARK.search(l) or PREF_MARK.search(l)) and not taxonomy.find_skills(l)):
            if PREF_MARK.search(l):
                mode = "pref"
            elif REQ_MARK.search(l):
                mode = "req"
            continue
        found = taxonomy.find_skills(l)
        if PREF_MARK.search(l) and found and len(l) > 40:
            pref.update(found)
        else:
            (req if mode == "req" else pref).update(found)
    pref -= req
    exp = 0
    if not re.search(r"fresher|entry[- ]level|campus|graduate", text, re.I):
        m = re.search(r"(\d+)\+?\s*(year|yr|month)s?", text, re.I)
        if m:
            exp = int(m.group(1)) * (12 if m.group(2).lower().startswith(("y")) else 1)
    return {"title": title, "required_skills": sorted(req), "preferred_skills": sorted(pref),
            "min_experience_months": exp, "degree_keywords": DEGREE_KW,
            "soft_skills": taxonomy.find_soft_skills(text)}
