"""Synthetic demo cohort. ALL people, emails and institutions are fictional (example.edu addresses)."""
import io, random, textwrap

FIRST = ["Aarav", "Diya", "Kabir", "Meera", "Rohan", "Isha", "Vihaan", "Anaya", "Arjun", "Sara", "Neel", "Tara", "Dev", "Riya", "Kian",
         "Zoya", "Aditya", "Nisha", "Yash", "Pooja", "Manav", "Leela", "Ishaan", "Kriti", "Samar", "Tanvi", "Harsh", "Mira", "Veer", "Anika", "Rudra", "Sneha", "Omkar", "Pari", "Jay"]
LAST = ["Sharma", "Verma", "Nair", "Iyer", "Patel", "Das", "Reddy", "Mehta", "Gupta", "Rao", "Menon", "Joshi", "Kulkarni", "Bose", "Chopra", "Pillai", "Sethi", "Mishra", "Naidu", "Ghosh"]
INSTITUTIONS = ["Northfield Institute of Technology", "Riverbend University", "Lakeside College of Engineering",
                "Hilltop Technical University", "Coastal Institute of Technology"]
ARCH = {
    "backend": (9, ["python", "fastapi", "flask", "django", "sql", "mongodb", "rest api", "git", "docker", "data structures", "oop", "unit testing", "postgresql"]),
    "frontend": (6, ["javascript", "typescript", "react", "html", "css", "git", "rest api", "tailwind", "node.js"]),
    "fullstack": (6, ["javascript", "react", "node.js", "express", "mongodb", "sql", "rest api", "git", "docker", "html", "css"]),
    "data": (6, ["python", "pandas", "numpy", "machine learning", "sql", "scikit-learn", "data analysis", "git", "tableau"]),
    "java": (5, ["java", "spring boot", "sql", "oop", "data structures", "git", "mysql", "rest api"]),
    "novice": (3, ["html", "css", "c programming", "python", "communication"]),
}
PROJECT_TEMPLATES = {
    "backend": ["Inventory REST service", "Expense tracker API", "URL shortener", "Library management backend"],
    "frontend": ["Portfolio website", "Weather dashboard", "Kanban board UI", "E-commerce storefront"],
    "fullstack": ["Campus events platform", "Real-time chat app", "Job board", "Recipe sharing app"],
    "data": ["Sales forecasting model", "Customer churn analysis", "Sentiment classifier", "Housing price predictor"],
    "java": ["Banking console system", "Hotel booking service", "Student records portal"],
    "novice": ["Personal blog page", "Calculator app"],
}
INTERESTS = ["open source", "competitive programming", "hackathons", "data visualization", "robotics", "cloud computing", "chess", "photography", "mentoring juniors", "cybersecurity"]
JD_SAMPLE = """Title: Software Developer (Campus Hiring)
We are hiring fresh graduates for backend-focused software developer roles.
Required skills:
Python, SQL, REST API, Git, Data Structures, OOP
Preferred skills:
FastAPI, Docker, MongoDB, React, Unit testing
Fresher / entry level. Computer Science or related engineering degree."""


def _resume_text(rng, i, kind, name, pool_skills, quirks):
    first, last = name.split()
    email = f"{first.lower()}.{last.lower()}{i}@example.edu"
    phone = f"+91 9{rng.randint(100000000, 999999999)}"
    inst = rng.choice(INSTITUTIONS)
    cgpa = round(rng.uniform(6.2, 9.4), 1)
    if "bad_cgpa" in quirks:
        cgpa = 11.2
    listed = rng.sample(pool_skills, k=min(len(pool_skills), rng.randint(4, 8))) if kind != "novice" else pool_skills[:4]
    lines = [name, " | ".join(x for x in [None if "no_email" in quirks else email, None if "no_phone" in quirks else phone, f"github.com/{first.lower()}{last.lower()}"] if x),
             "", "Summary", f"Final-year student interested in {kind if kind != 'data' else 'data and machine learning'} engineering roles.",
             "", "Education", "B.Tech Computer Science and Engineering", f"{inst}, 2022 - 2026", f"CGPA: {cgpa}", "", "Skills", ", ".join(listed), ""]
    if "no_projects" not in quirks:
        lines.append("Projects")
        for t in rng.sample(PROJECT_TEMPLATES[kind], k=min(len(PROJECT_TEMPLATES[kind]), rng.randint(1, 3))):
            used = rng.sample(listed, k=min(len(listed), rng.randint(1, 3)))
            lines += [t, f"- Built using {', '.join(used)}; handled {rng.choice(['authentication', 'data validation', 'reporting', 'deployment'])} for {rng.randint(20, 400)} test users."]
        lines.append("")
    if kind != "novice" and rng.random() < 0.65:
        mo = rng.choice([2, 3, 4, 6])
        used = rng.sample(listed, k=min(len(listed), 2))
        lines += ["Experience", f"Software Intern, Example Labs Pvt Ltd (Jun 2025 - {['Aug', 'Sep', 'Oct', 'Dec'][[2,3,4,6].index(mo)]} 2025)",
                  f"- Worked with {', '.join(used)} on internal tooling.", ""]
    lines += ["Interests", ", ".join(rng.sample(INTERESTS, 3)), ""]
    if rng.random() < 0.4:
        lines += ["Certifications", "Introductory certificate in software engineering (self-paced)"]
    return "\n".join(lines), email


def _docx(text: str) -> bytes:
    import docx
    d = docx.Document()
    for line in text.splitlines():
        d.add_paragraph(line)
    b = io.BytesIO()
    d.save(b)
    return b.getvalue()


def _pdf(text: str) -> bytes:
    import pymupdf
    doc = pymupdf.open()
    page, y = doc.new_page(), 60
    for raw in text.splitlines() or [""]:
        for line in (textwrap.wrap(raw, 95) or [""]):
            if y > 780:
                page, y = doc.new_page(), 60
            page.insert_text((50, y), line, fontsize=10)
            y += 14
    return doc.tobytes()


def generate(n: int = 35, seed: int = 7) -> list:
    """Returns [(filename, bytes)]. Includes deliberate data-quality problems to exercise the Data Intelligence Agent."""
    rng = random.Random(seed)
    kinds = [k for k, (c, _) in ARCH.items() for _ in range(c)]
    kinds = (kinds * 2)[:n]
    rng.shuffle(kinds)
    names, used = [], set()
    while len(names) < n:
        nm = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
        if nm not in used:
            used.add(nm); names.append(nm)
    quirks = {3: {"no_projects"}, 9: {"no_phone"}, 14: {"no_email"}, 20: {"bad_cgpa"}, 26: {"no_projects", "no_phone"}, 31: {"no_projects"}}
    out, first_text = [], None
    for i in range(n - 1):  # last slot is a duplicate submission
        text, _ = _resume_text(rng, i, kinds[i], names[i], ARCH[kinds[i]][1], quirks.get(i, set()))
        if i == 5:
            first_text = text
        fname = f"{names[i].replace(' ', '_')}_Resume." + ("docx" if i < 22 else "pdf")
        out.append((fname, _docx(text) if i < 22 else _pdf(text)))
    out.append((f"{names[5].replace(' ', '_')}_Resume_final_v2.docx", _docx(first_text)))
    return out
