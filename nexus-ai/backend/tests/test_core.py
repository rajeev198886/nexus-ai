import io, zipfile
from app.services import documents, matching, jd as jdsvc, taxonomy, bias
from app.demo import generate as demo
from app.config import settings


def test_taxonomy_boundaries():
    assert taxonomy.find_skills("Java and JavaScript, MySQL") == ["java", "javascript", "mysql"]
    assert "sql" not in taxonomy.find_skills("I know MySQL and PostgreSQL")
    assert "c++" in taxonomy.find_skills("C++ projects")


def test_extraction_docx_and_pdf():
    files = demo.generate(35)
    assert len(files) == 35
    for fname, data in (files[0], files[30]):
        ext = documents.validate_upload(fname, data)
        text = documents.extract_text(data, ext)
        p = documents.extract_profile(text, fname)
        assert p["name"] and p["education"] and p["skills"]
        assert p["education"][0]["cgpa"] is not None


def test_upload_validation():
    import pytest
    with pytest.raises(documents.UploadError): documents.validate_upload("x.exe", b"abc")
    with pytest.raises(documents.UploadError): documents.validate_upload("x.pdf", b"not a pdf")
    with pytest.raises(documents.UploadError): documents.validate_upload("x.docx", b"PK-not-really")
    with pytest.raises(documents.UploadError): documents.validate_upload("../x.pdf", b"%PDF-1.4")
    with pytest.raises(documents.UploadError): documents.validate_upload("x.pdf", b"")
    with pytest.raises(documents.UploadError): documents.validate_upload("x.pdf", b"%PDF" + b"0" * (settings.max_upload_mb * 1024 * 1024))


def test_data_quality_problems_detected():
    profs = [documents.extract_profile(documents.extract_text(d, documents.validate_upload(f, d)), f) for f, d in demo.generate(35)]
    assert any("projects" in p["missing_fields"] for p in profs)
    assert any("email" in p["missing_fields"] for p in profs)
    assert any(p["flags"] for p in profs)  # CGPA 11.2


def test_jd_parse():
    j = jdsvc.parse_jd(demo.JD_SAMPLE)
    assert {"python", "sql", "rest api", "git", "data structures", "oop"} == set(j["required_skills"])
    assert "fastapi" in j["preferred_skills"] and j["min_experience_months"] == 0


def _prof(name, skills, cgpa=8, months=6):
    return {"candidate_id": name, "name": name, "skills": skills, "skill_evidence": {s: ["skills section", "project: x"] for s in skills},
            "education": [{"degree": "B.Tech Computer Science", "institution": "X", "year": 2026, "cgpa": cgpa}], "experience": [],
            "experience_months": months, "projects": [{"title": "p", "text": "", "skills": skills}], "summary": "", "completeness": 1.0}


def test_matching_explainable_and_weights():
    jd = jdsvc.parse_jd(demo.JD_SAMPLE)
    a, b = _prof("A", ["python", "sql", "git", "rest api", "oop", "data structures"], months=2), _prof("B", ["python"], cgpa=9.5, months=24)
    r = matching.rank([a, b], jd)
    assert r[0]["name"] == "A" and r[0]["total"] > r[1]["total"]
    for x in r:
        assert abs(sum(x["contributions"].values()) - x["total"]) < 0.05
    assert set(r[1]["missing_required"]) == {"sql", "rest api", "git", "data structures", "oop"}
    r2 = matching.rank([a, b], jd, {"skills": 0, "semantic": 0, "experience": 1, "education": 0, "projects": 0})
    assert r2[0]["name"] == "B"  # recruiter-changed weights change the order
    assert abs(sum(matching.normalize_weights({"skills": 5}).values()) - 1) < 0.01


def test_protected_attributes_not_scoring_features():
    assert not set(matching.SCORING_FEATURES) & set(matching.PROTECTED_ATTRIBUTES)
    import inspect
    src = inspect.getsource(matching.score_candidate)
    for banned in ("gender", "age", "photo", "institution", 'p["name"]'):
        assert banned not in src.replace("p['name']", "").replace('"name": p["name"]', "")


def test_fairness_flags_disparity():
    ranked = [{"candidate_id": f"a{i}", "total": 80} for i in range(4)] + [{"candidate_id": f"b{i}", "total": 40} for i in range(4)]
    profs = {f"a{i}": {"education": [{"institution": "Alpha"}]} for i in range(4)} | {f"b{i}": {"education": [{"institution": "Beta"}]} for i in range(4)}
    fc = bias.fairness_check(ranked, profs, {f"a{i}" for i in range(4)})
    assert len(fc["flags"]) == 2
