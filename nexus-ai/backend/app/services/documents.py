"""Document validation, text extraction (PDF/DOCX) and structured resume profile extraction."""
import io, re, hashlib, zipfile, datetime
from typing import Optional
from ..config import settings
from . import taxonomy

ALLOWED_EXT = {".pdf", ".docx"}


class UploadError(ValueError):
    pass


def validate_upload(filename: str, data: bytes) -> str:
    """Validate extension, size and magic bytes. Returns normalized extension."""
    name = (filename or "").strip()
    if not name or "/" in name or "\\" in name or ".." in name:
        raise UploadError("Invalid file name")
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in ALLOWED_EXT:
        raise UploadError(f"Unsupported file type '{ext}'. Only PDF and DOCX are accepted.")
    if len(data) == 0:
        raise UploadError("File is empty")
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise UploadError(f"File exceeds {settings.max_upload_mb} MB limit")
    if ext == ".pdf" and not data.startswith(b"%PDF"):
        raise UploadError("File content is not a valid PDF")
    if ext == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if "word/document.xml" not in z.namelist():
                    raise UploadError("File content is not a valid DOCX")
        except zipfile.BadZipFile:
            raise UploadError("File content is not a valid DOCX")
    return ext


def extract_text(data: bytes, ext: str) -> str:
    if ext == ".pdf":
        import pymupdf
        doc = pymupdf.open(stream=data, filetype="pdf")
        if doc.page_count > 12:
            raise UploadError("PDF has too many pages for a resume (max 12)")
        return "\n".join(page.get_text() for page in doc)
    import docx
    d = docx.Document(io.BytesIO(data))
    lines = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            lines.append(" | ".join(c.text for c in row.cells))
    return "\n".join(lines)


# ---------------------------------------------------------------- profile extraction
SECTION_RE = re.compile(
    r"^\s*(summary|objective|profile|education|academics?(?: background)?|(?:work |professional )?experience|internships?|"
    r"projects?|(?:technical )?skills|interests?|hobbies|certifications?|achievements)\s*:?\s*$", re.I)
SECTION_MAP = {"summary": "summary", "objective": "summary", "profile": "summary", "education": "education",
               "academic": "education", "academics": "education", "experience": "experience", "internship": "experience",
               "internships": "experience", "project": "projects", "projects": "projects", "skills": "skills",
               "interest": "interests", "interests": "interests", "hobbies": "interests",
               "certification": "certifications", "certifications": "certifications", "achievements": "certifications"}
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_D = r"(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}|\d{1,2}/\d{4}|\d{4})"
RANGE_RE = re.compile(rf"({_D})\s*(?:-|–|—|to)\s*({_D}|Present|Current|Ongoing)", re.I)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){9,11}\d(?!\d)")
DEGREE_RE = re.compile(r"(B\.?\s?Tech|B\.?E\.?|BCA|MCA|M\.?\s?Tech|B\.?Sc|M\.?Sc|MBA|BBA|Bachelor|Master|Diploma|Ph\.?D)", re.I)
INST_RE = re.compile(r"(University|Institute|College|School|Academy|IIT|NIT|Technology)", re.I)


def _parse_point(s: str):
    s = s.strip().lower()
    if s in ("present", "current", "ongoing"):
        t = datetime.date.today()
        return t.year, t.month
    m = re.match(r"([a-z]{3})[a-z]*\.?\s+(\d{4})", s)
    if m:
        return int(m.group(2)), MONTHS[m.group(1)]
    m = re.match(r"(\d{1,2})/(\d{4})", s)
    if m:
        return int(m.group(2)), min(12, max(1, int(m.group(1))))
    return int(s[:4]), 1


def _months(a: str, b: str) -> int:
    (y1, m1), (y2, m2) = _parse_point(a), _parse_point(b)
    return max(0, (y2 - y1) * 12 + (m2 - m1) + 1)


def split_sections(text: str):
    sections, header, cur = {}, [], None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = SECTION_RE.match(line)
        if m:
            cur = SECTION_MAP.get(m.group(1).lower().split()[-1], SECTION_MAP.get(m.group(1).lower(), "other"))
            sections.setdefault(cur, [])
            continue
        (sections.setdefault(cur, []) if cur else header).append(line)
    return header, sections


def _parse_education(lines):
    out = []
    for i, line in enumerate(lines):
        if not DEGREE_RE.search(line):
            continue
        window = " ".join(lines[i:i + 3])
        year = re.findall(r"(?:19|20)\d{2}", window)
        cg = re.search(r"(?:CGPA|GPA)\s*[:\-]?\s*(\d+(?:\.\d+)?)", window, re.I)
        pct = re.search(r"(\d{2}(?:\.\d+)?)\s*%", window)
        cgpa = float(cg.group(1)) if cg else (float(pct.group(1)) / 10 if pct else None)
        inst = next((l for l in lines[i:i + 3] if INST_RE.search(l) and not DEGREE_RE.search(l)), None)
        if not inst and INST_RE.search(line):
            inst = line
        out.append({"degree": line[:120], "institution": (inst or "")[:120] or None,
                    "year": int(year[-1]) if year else None, "cgpa": cgpa})
    return out


def _parse_experience(lines):
    entries, total = [], 0
    for line in lines:
        m = RANGE_RE.search(line)
        if m:
            mo = _months(m.group(1), m.group(2))
            total += mo
            entries.append({"role": RANGE_RE.sub("", line).strip(" -–|,()")[:120], "months": mo, "text": ""})
        elif entries:
            entries[-1]["text"] += " " + line.lstrip("-•* ")
        else:
            mm = re.search(r"(\d+)\s*months?", line, re.I)
            if mm:
                total += int(mm.group(1))
                entries.append({"role": line[:120], "months": int(mm.group(1)), "text": ""})
    return entries, total


def _parse_projects(lines):
    projects = []
    for line in lines:
        if line[0] in "-•*▪–" and projects:
            projects[-1]["text"] += " " + line.lstrip("-•*▪– ")
        else:
            projects.append({"title": line[:120], "text": ""})
    for p in projects:
        p["skills"] = taxonomy.find_skills(p["title"] + " " + p["text"])
    return projects


def _split_list(lines):
    items = []
    for l in lines:
        for part in re.split(r"[,;|•]", l):
            part = part.strip(" -*")
            if part:
                items.append(part)
    return items


def extract_profile(text: str, filename: str = "") -> dict:
    header, sec = split_sections(text)
    name = next((l for l in header if "@" not in l and len(l.split()) <= 5 and len(l) < 60 and not re.search(r"\d", l)), None)
    if not name:
        name = re.sub(r"[_\-]+", " ", filename.rsplit(".", 1)[0]).title() if filename else "Unknown"
    head_text = "\n".join(header)
    em = EMAIL_RE.search(text)
    email = em.group(0) if em else None
    phone_m = PHONE_RE.search(head_text) or PHONE_RE.search(text)
    phone = phone_m.group(0).strip() if phone_m else None
    links = re.findall(r"(?:https?://|www\.)\S+|(?:github|linkedin)\.com/\S+", text, re.I)
    education = _parse_education(sec.get("education", []))
    exp, exp_months = _parse_experience(sec.get("experience", []))
    projects = _parse_projects(sec.get("projects", []))
    listed = taxonomy.find_skills(" ".join(sec.get("skills", [])))
    all_skills = sorted(set(listed) | set(taxonomy.find_skills(text)))
    evidence = {}
    for s in all_skills:
        ev = []
        if s in listed:
            ev.append("skills section")
        ev += [f"project: {p['title'][:40]}" for p in projects if s in p["skills"]]
        ev += [f"experience: {e['role'][:40]}" for e in exp if s in taxonomy.find_skills(e["role"] + " " + e["text"])]
        evidence[s] = ev
    soft = taxonomy.find_soft_skills(text)
    interests = _split_list(sec.get("interests", []))[:12]
    certs = _split_list(sec.get("certifications", []))[:10]

    missing, flags = [], []
    checks = {"email": bool(email), "phone": bool(phone), "education": bool(education), "skills": bool(all_skills),
              "projects": bool(projects), "experience": bool(exp), "interests": bool(interests)}
    weights = {"email": 2, "phone": 1, "education": 3, "skills": 3, "projects": 2, "experience": 1, "interests": 1}
    for k, ok in checks.items():
        if not ok:
            missing.append(k)
    score = sum(w for k, w in weights.items() if checks[k]) / sum(weights.values())
    for e in education:
        if e["cgpa"] is not None and (e["cgpa"] > 10 or e["cgpa"] < 0):
            flags.append(f"Implausible CGPA value ({e['cgpa']}) - verify")
        if e["year"] and (e["year"] < 1990 or e["year"] > 2032):
            flags.append(f"Implausible graduation year ({e['year']}) - verify")
    if exp_months > 120:
        flags.append("Experience exceeds 10 years - unusual for a campus candidate, verify")
    if len(text.strip()) < 200:
        flags.append("Very little text extracted - document may be scanned or image-based")

    return {
        "name": name, "email": email, "phone": phone, "links": links[:5], "summary": " ".join(sec.get("summary", []))[:400],
        "education": education, "experience": exp, "experience_months": exp_months, "projects": projects,
        "skills": all_skills, "skills_listed": listed, "skill_evidence": evidence,
        "skills_by_category": {c: [s for s in all_skills if taxonomy.category_of(s) == c]
                               for c in sorted({taxonomy.category_of(s) for s in all_skills})},
        "soft_skills": soft, "certifications": certs, "interests": interests,
        "completeness": round(score, 2), "missing_fields": missing, "flags": flags,
    }


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "ignore")).hexdigest()[:16]
