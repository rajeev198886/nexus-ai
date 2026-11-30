"""Skill taxonomy: canonical skill -> (category, aliases). Used for extraction, JD parsing and gap analysis."""
import re

_RAW = {
    "Programming Languages": {
        "python": [], "java": [], "javascript": ["js", "es6"], "typescript": ["ts"], "c++": ["cpp"],
        "c programming": ["c language"], "c#": ["csharp"], "golang": ["go lang"], "rust": [], "kotlin": [], "php": [],
        "r programming": [],
    },
    "Web & Frontend": {
        "react": ["reactjs", "react.js"], "angular": [], "vue": ["vue.js", "vuejs"], "html": ["html5"], "css": ["css3"],
        "tailwind": ["tailwind css"], "next.js": ["nextjs"], "node.js": ["nodejs", "node js"], "express": ["express.js"],
    },
    "Backend & APIs": {
        "fastapi": [], "flask": [], "django": [], "spring boot": ["springboot"], "rest api": ["rest apis", "restful", "restful api"],
        "graphql": [], "microservices": ["microservice"],
    },
    "Databases": {
        "sql": [], "mysql": [], "postgresql": ["postgres"], "mongodb": ["mongo"], "redis": [], "sqlite": [],
    },
    "Data & AI/ML": {
        "machine learning": ["ml"], "deep learning": [], "nlp": ["natural language processing"], "pandas": [], "numpy": [],
        "scikit-learn": ["sklearn"], "tensorflow": [], "pytorch": [], "data analysis": ["data analytics"],
        "power bi": ["powerbi"], "tableau": [], "llm": ["large language models", "generative ai"], "langchain": [],
    },
    "Cloud & DevOps": {
        "docker": [], "kubernetes": ["k8s"], "aws": ["amazon web services"], "azure": [], "gcp": ["google cloud"],
        "ci/cd": ["cicd", "continuous integration"], "git": ["github", "gitlab"], "linux": [], "jenkins": [],
    },
    "Engineering Fundamentals": {
        "data structures": ["dsa"], "algorithms": [], "oop": ["object oriented programming", "object-oriented programming"],
        "system design": [], "operating systems": [], "dbms": ["database management"], "computer networks": [],
        "unit testing": ["pytest", "junit", "jest", "testing"],
    },
}
SOFT = {
    "communication": ["communication skills"], "teamwork": ["team player", "collaboration"], "leadership": ["team lead"],
    "problem solving": ["problem-solving"], "time management": [], "public speaking": [],
}

SKILLS: dict = {}  # canonical -> {"category":..., "aliases": [...]}
for cat, items in _RAW.items():
    for name, aliases in items.items():
        SKILLS[name] = {"category": cat, "aliases": [name] + aliases}
SOFT_SKILLS: dict = {n: [n] + a for n, a in SOFT.items()}


def _pat(alias: str) -> str:
    return r"(?<![A-Za-z0-9+#.])" + re.escape(alias) + r"(?![A-Za-z0-9+#])"


_COMPILED = {n: re.compile("|".join(_pat(a) for a in info["aliases"]), re.I) for n, info in SKILLS.items()}
_SOFT_COMPILED = {n: re.compile("|".join(_pat(a) for a in al), re.I) for n, al in SOFT_SKILLS.items()}
# 'js'/'ts'/'ml'/'go' style short aliases are matched case-insensitively but only as whole tokens.


def find_skills(text: str) -> list:
    """Return sorted canonical technical skills mentioned in text."""
    return sorted(n for n, rx in _COMPILED.items() if rx.search(text or ""))


def find_soft_skills(text: str) -> list:
    return sorted(n for n, rx in _SOFT_COMPILED.items() if rx.search(text or ""))


def category_of(skill: str) -> str:
    return SKILLS.get(skill, {}).get("category", "Other")
