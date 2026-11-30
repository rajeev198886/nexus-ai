# API reference
Base URL `http://localhost:8000`. All routes except `/api/auth/login` and `/api/health` need `Authorization: Bearer <token>`. Interactive docs: `/docs`.
Roles: **A**dmin, **C**oordinator, **S**tudent.

| Method & path | Roles | Purpose |
|---|---|---|
| `POST /api/auth/login` `{email,password}` | all | Returns `{token,user}`. 5 failures/5 min throttle |
| `GET /api/auth/me`, `GET /api/health` | all | Identity; status, DB mode, LLM mode |
| `POST /api/documents/upload` (multipart `files`) | A,C | Validate + ingest PDF/DOCX. Per-file `{ok,error}` |
| `GET /api/documents`, `DELETE /api/documents/{id}` | A,C | List with completeness/flags; delete |
| `GET /api/candidates?reveal=bool`, `GET /api/candidates/{id}` | A,C | Profiles; contact masked unless `reveal=true` (audited) |
| `GET/POST /api/jobs`, `DELETE /api/jobs/{id}` | A,C | Job descriptions (`{title,text}`), parsed into required/preferred skills |
| `POST /api/matching/rank` `{job_id,weights}` | A,C | Instant (non-agent) ranking with explanations + fairness screen |
| `POST /api/runs` `{message,intent,job_id,weights,top_n,inject_failure,request_approvals}` | A,C | Start an agent workflow; returns `run_id` |
| `GET /api/runs`, `GET /api/runs/{id}` | A,C (S redacted) | History; plan, per-agent results, events, final decision |
| `POST /api/runs/{id}/retry` | A,C | Resume a failed/partial run; completed steps are skipped |
| `POST /api/copilot/chat` `{message,conversation_id,job_id}` | A,C,S | Natural-language command; students limited to `knowledge_qa` |
| `GET /api/copilot/history` | A,C,S | Own conversations (session memory) |
| `GET /api/agents`, `GET /api/events`, `GET /api/tools` | A,C,S | Agent state/tasks/stats; event feed; tool registry with risk levels |
| `GET /api/approvals?status=`, `POST /api/approvals/{id}/decision` `{decision: approve|reject, note}` | A,C | Human decision; approving runs the external tool once (409 if already decided) |
| `GET /api/outbox` | A,C | Queued notifications (recipients masked) |
| `GET /api/reports`, `GET /api/reports/{id}/download?format=pdf|html` | A,C | Placement intelligence report |
| `GET /api/analytics/overview` | A,C | Dashboard figures |
| `GET /api/settings`, `POST /api/settings/reindex`, `GET /api/audit` | A (reindex/audit); settings A,C,S | Config view; KB reindex; audit log |
| `POST /api/demo/load`, `DELETE /api/demo` | A,C | Load/remove 35 synthetic resumes + sample JD |
| `WS /ws/events?token=` | A,C,S (S redacted) | Live event stream |

Run `intent` values: `full_analysis`, `readiness_report`, `match_role`, `skill_gap`, `training`, `analyze_resumes`, `knowledge_qa` (auto-classified from `message` when omitted).
Errors use `{ "detail": "..." }` with 401/403/404/409/422/429.
