# Database schema (MongoDB, database `nexus_ai`)
All documents carry `id` (12-char hex), `created_at`, and `updated_at` when modified. `_id` is never exposed.

| Collection | Key fields |
|---|---|
| `users` | `email` (unique), `role`, `name`, `password_hash` |
| `documents` | `filename`, `ext`, `size`, `text`, `text_hash`, `uploaded_by`, `is_demo`, `status` |
| `candidates` | `doc_id`, `name`, `email`, `phone`, `education[]`, `experience[]`, `experience_months`, `projects[]{title,text,skills}`, `skills[]`, `skill_evidence{skill:[sources]}`, `skills_by_category`, `soft_skills`, `interests`, `certifications`, `completeness`, `missing_fields`, `flags`, `duplicate_of`, `is_demo` |
| `jobs` | `title`, `text`, `parsed{required_skills, preferred_skills, min_experience_months, degree_keywords}`, `ad_hoc`, `created_by` |
| `runs` | `message`, `intent`, `intent_source`, `status` (queued/running/completed/partial/failed/needs_input), `params`, `plan[]{id,agent,action,title,depends,status,attempts,error}`, `results{agent:output}`, `final`, `mode` |
| `events` | `run_id`, `type` (plan/message/agent_status/tool_call/reflection/validation/approval/error/run_status/log), `agent`, `to`, `summary`, `data`, `level`, `ts` (index on `run_id`) |
| `approvals` | `run_id`, `type` (`share_shortlist`/`notify_candidates`), `title`, `payload`, `status` (pending/approved/rejected), `idempotency_key`, `decided_by`, `decision_note`, `result` |
| `outbox` | `idempotency_key`, `approval_id`, `candidate_id`, `to`, `subject`, `body`, `status`, `sent_at` |
| `shortlists` | `run_id`, `job_id`, `status`, `candidates[]{candidate_id,name,score,confidence,rank}` |
| `reports` | `run_id`, `title`, `files{html,pdf}` |
| `conversations` | `user`, `title`, `messages[]`, `context{job_id,last_run_id,last_intent}` (session memory) |
| `kb_chunks` | `scope` (kb/resume), `source`, `date`, `verification`, `origin`, `doc_id`, `text` |
| `audit_logs` | `user_id`, `email`, `role`, `action`, `detail`, `ts` |
