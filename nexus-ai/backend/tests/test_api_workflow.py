from conftest import login, wait_run


def test_auth_and_rbac(client, coord):
    assert client.get("/api/candidates").status_code == 401
    bad = client.post("/api/auth/login", json={"email": "coordinator@nexus.local", "password": "wrong"})
    assert bad.status_code == 401
    stu = login(client, "student")
    assert client.post("/api/demo/load", headers=stu).status_code == 403
    assert client.get("/api/candidates", headers=stu).status_code == 403
    assert client.get("/api/audit", headers=coord).status_code == 403
    assert client.get("/api/audit", headers=login(client, "admin")).status_code == 200


def test_upload_endpoint_rejects_bad_files(client, coord):
    r = client.post("/api/documents/upload", headers=coord, files=[("files", ("evil.exe", b"MZ...", "application/octet-stream")),
                                                                    ("files", ("fake.pdf", b"hello", "application/pdf"))])
    assert r.status_code == 200 and all(not x["ok"] for x in r.json()["results"])


def test_contact_masking_and_audit(client, coord, loaded):
    c = client.get("/api/candidates", headers=coord).json()
    assert len(c) == 35  # duplicate is only flagged and excluded once the Data agent runs
    assert "***" in (next(x["email"] for x in c if x["email"]))


def test_full_workflow_end_to_end(client, coord, loaded):
    rid = client.post("/api/runs", headers=coord, json={"message": "Compare candidates against the job description and prepare a shortlist", "top_n": 8}).json()["run_id"]
    run = wait_run(client, coord, rid)
    assert run["status"] == "completed", run.get("error")
    agents_used = {s["agent"] for s in run["plan"]}
    assert agents_used == {"data", "skills", "research", "matching", "reasoning", "qa", "automation"}
    assert all(s["status"] == "done" for s in run["plan"])
    f = run["final"]
    assert f["data_quality"]["profiles"] == 34 and f["data_quality"]["duplicates"] == 1
    assert len(f["shortlist"]) == 8 and f["qa"]["verdict"] in ("pass", "warn")
    assert all(0 <= c["confidence"] <= 1 and c["strengths"] is not None for c in f["shortlist"])
    assert f["skill_gaps"] and f["mode"] == "demo" and "demo" in f["summary_source"]
    msgs = [e for e in run["events"] if e["type"] == "message"]
    assert any(e["agent"] == "orchestrator" and e["to"] == "matching" for e in msgs) and any(e["agent"] == "data" for e in msgs)
    assert any(e["type"] == "tool_call" for e in run["events"]) and any(e["type"] == "reflection" for e in run["events"])
    # human-in-the-loop: nothing sent yet
    assert client.get("/api/outbox", headers=coord).json() == []
    aps = client.get("/api/approvals?status=pending", headers=coord).json()
    assert {a["type"] for a in aps} == {"share_shortlist", "notify_candidates"}
    # report downloads
    rep = client.get(f"/api/reports/{f['report_id']}/download?format=pdf", headers=coord)
    assert rep.status_code == 200 and rep.content.startswith(b"%PDF")
    assert b"Placement Intelligence Report" in client.get(f"/api/reports/{f['report_id']}/download?format=html", headers=coord).content


def test_approval_gate_and_idempotency(client, coord, loaded):
    rid = client.post("/api/runs", headers=coord, json={"intent": "full_analysis", "top_n": 5}).json()["run_id"]
    wait_run(client, coord, rid)
    aps = {a["type"]: a for a in client.get("/api/approvals?status=pending", headers=coord).json()}
    n = client.post(f"/api/approvals/{aps['notify_candidates']['id']}/decision", headers=coord, json={"decision": "approve"})
    assert n.status_code == 200 and n.json()["result"]["queued"] > 0
    sent = len(client.get("/api/outbox", headers=coord).json())
    assert client.post(f"/api/approvals/{aps['notify_candidates']['id']}/decision", headers=coord, json={"decision": "approve"}).status_code == 409
    assert len(client.get("/api/outbox", headers=coord).json()) == sent  # no duplicate sends
    rj = client.post(f"/api/approvals/{aps['share_shortlist']['id']}/decision", headers=coord, json={"decision": "reject", "note": "needs more review"})
    assert rj.json()["status"] == "rejected"
    assert client.post(f"/api/approvals/{aps['share_shortlist']['id']}/decision", headers=login(client, "student"), json={"decision": "approve"}).status_code == 403


def test_external_tool_blocked_without_approval(client, coord, loaded):
    from app import runtime
    from app.agents import tools as T
    from app.agents.base import Ctx
    import pytest
    ap = runtime.store().insert("approvals", {"run_id": "x", "type": "notify_candidates", "status": "pending", "payload": {"messages": []}})
    ctx = Ctx(store=runtime.store(), bus=runtime.bus(), run_id="x")
    with pytest.raises(T.ToolError): T.call(ctx, "automation", "send_notifications", ["send_notifications"], approval_id=ap["id"])
    with pytest.raises(T.ToolError): T.call(ctx, "reasoning", "generate_report", [], state={})  # not on allow-list


def test_recovery_retry_and_resume(client, coord, loaded):
    rid = client.post("/api/runs", headers=coord, json={"intent": "skill_gap", "inject_failure": "skills"}).json()["run_id"]
    run = wait_run(client, coord, rid)
    assert run["status"] == "completed"
    sk = next(s for s in run["plan"] if s["agent"] == "skills")
    assert sk["attempts"] == 2
    assert any(e["data"].get("state") == "retrying" for e in run["events"] if e["type"] == "agent_status")


def test_resume_after_hard_failure(client, coord, loaded, monkeypatch):
    monkeypatch.setenv("AGENT_MAX_RETRIES", "0")
    rid = client.post("/api/runs", headers=coord, json={"intent": "full_analysis", "inject_failure": "matching", "top_n": 5}).json()["run_id"]
    run = wait_run(client, coord, rid)
    assert run["status"] == "failed"
    done_before = {s["id"] for s in run["plan"] if s["status"] == "done"}
    assert client.post(f"/api/runs/{rid}/retry", headers=coord).status_code == 200
    run2 = wait_run(client, coord, rid)
    assert run2["status"] == "completed" and done_before <= {s["id"] for s in run2["plan"] if s["status"] == "done"}
    assert len(client.get("/api/approvals?status=pending", headers=coord).json()) == 2  # still exactly two, no duplicates


def test_qa_detects_tampering(client, coord, loaded):
    from app import runtime
    from app.agents.qa_agent import QualityAssuranceAgent
    from app.agents.base import Ctx
    rid = client.post("/api/runs", headers=coord, json={"intent": "full_analysis", "top_n": 5}).json()["run_id"]
    run = wait_run(client, coord, rid)
    res = run["results"]
    res["matching"]["ranking"][0]["total"] += 7  # tamper
    res["reasoning"]["shortlist"][1]["matched_required"].append("kubernetes")  # unsupported claim
    ctx = Ctx(store=runtime.store(), bus=runtime.bus(), run_id=rid)
    out = QualityAssuranceAgent().execute(ctx, {"action": "validate"}, {"results": res})
    assert out["verdict"] == "fail"
    failed = {c["name"] for c in out["checks"] if c["status"] == "fail"}
    assert {"Score arithmetic", "Claims verified against source profiles"} <= failed
    assert {r["agent"] for r in out["rework"]} == {"matching", "reasoning"}


def test_copilot_commands_and_memory(client, coord, loaded):
    from app.agents.orchestrator import classify_intent
    cases = {"Analyze all uploaded resumes": "analyze_resumes", "Identify candidates suitable for Python developer positions": "match_role",
             "Find the most common skill gaps": "skill_gap", "Generate a placement readiness report": "readiness_report",
             "Compare candidates against a job description": "full_analysis", "Recommend training programs": "training",
             "What is the policy on automatic rejection?": "knowledge_qa"}
    for msg, intent in cases.items():
        assert classify_intent(msg)["intent"] == intent, msg
    r = client.post("/api/copilot/chat", headers=coord, json={"message": "Identify candidates suitable for Python developer positions"}).json()
    run = wait_run(client, coord, r["run_id"])
    assert run["status"] == "completed" and run["final"]["shortlist"]
    assert all("python" in c["matched_required"] for c in run["final"]["shortlist"])
    hist = client.get("/api/copilot/history", headers=coord).json()
    assert hist[0]["messages"][-1]["role"] == "assistant"
    r2 = client.post("/api/copilot/chat", headers=coord, json={"message": "Find the most common skill gaps", "conversation_id": r["conversation_id"]}).json()
    run2 = wait_run(client, coord, r2["run_id"])
    assert run2["status"] == "completed" and run2["final"]["skill_gaps"]


def test_knowledge_qa_cites_sources_and_student_limits(client, loaded):
    stu = login(client, "student")
    r = client.post("/api/copilot/chat", headers=stu, json={"message": "Can AI automatically reject a candidate?"})
    assert r.status_code == 200
    run = wait_run(client, stu, r.json()["run_id"])
    assert run["status"] == "completed" and "automatic" in run["final"]["answer"].lower() or "human" in run["final"]["answer"].lower()
    assert run["final"]["evidence"] and run["final"]["evidence"][0]["source"]
    blocked = client.post("/api/copilot/chat", headers=stu, json={"message": "Shortlist the top candidates and rank them"})
    assert blocked.status_code == 403


def test_needs_job_graceful(client, coord):
    r = client.post("/api/runs", headers=coord, json={"intent": "full_analysis"}).json()
    run = wait_run(client, coord, r["run_id"])
    assert run["status"] == "needs_input"


def test_live_ranking_endpoint_with_weights(client, coord, loaded):
    jobs = client.get("/api/jobs", headers=coord).json()
    base = client.post("/api/matching/rank", headers=coord, json={"job_id": jobs[0]["id"]}).json()
    alt = client.post("/api/matching/rank", headers=coord, json={"job_id": jobs[0]["id"], "weights": {"skills": 0, "semantic": 0, "experience": 1, "education": 0, "projects": 0}}).json()
    assert base["ranking"][0]["candidate_id"] != alt["ranking"][0]["candidate_id"] or base["ranking"][5]["candidate_id"] != alt["ranking"][5]["candidate_id"]
    assert "fairness" in base and len(base["ranking"]) == 35  # duplicate not yet excluded until the Data agent runs
