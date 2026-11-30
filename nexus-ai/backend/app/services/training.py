"""Training path recommendations from the curated catalog (generic curricula - no vendor or course links invented)."""
import json
from ..config import settings

_cache = None


def catalog() -> dict:
    global _cache
    if _cache is None:
        _cache = json.loads((settings.data_dir / "training_catalog.json").read_text(encoding="utf-8"))
    return _cache


def path_for(skill: str) -> dict:
    c = catalog()
    return c.get(skill) or {"title": f"Foundations of {skill}", "weeks": 3, "format": "self-paced + mini project",
                            "steps": [f"Learn core concepts of {skill}", f"Build a small project using {skill}",
                                      "Add the project to the resume with measurable outcomes"], "generic": True}
