# Architecture

## System architecture
```mermaid
flowchart TD
  UI[React UI - Vite/TS/Tailwind] -->|REST + JWT| API[FastAPI gateway - RBAC, validation]
  UI <-->|WebSocket events| API
  API --> ORCH[Orchestrator - LangGraph supervisor]
  ORCH --> EXEC[Agent execution layer - retries, status events, idempotent steps]
  EXEC --> AG[Specialist agents x7]
  AG --> TOOLS[Tool registry - allow-lists, risk levels]
  TOOLS --> LLM[LLM provider - Claude or demo mode]
  TOOLS --> RAG[RAG - TF-IDF retrieval]
  TOOLS --> DB[(MongoDB)]
  AG --> QA[QA agent - cross-checks against DB]
  QA --> HITL[Human approval layer]
  HITL --> ACT[Approved actions - outbox, shortlist]
  ORCH --> LOGS[(events + audit_logs)]
  ACT --> LOGS
```

## Agent interaction (LangGraph supervisor loop)
```mermaid
flowchart LR
  S((start)) --> O[Orchestrator]
  O -->|route| D[Data] --> O
  O -->|route| K[Skills] --> O
  O -->|route| R[Research] --> O
  O -->|route| M[Matching] --> O
  O -->|route| Q1[Reasoning] --> O
  O -->|route| V1[QA validate] --> O
  V1 -. rework requested .-> Q1
  O -->|route| A[Automation] --> O
  O -->|route| V2[QA final check] --> O
  O --> E((end + final decision))
```
The orchestrator node (1) creates the plan from the classified intent, (2) picks the next runnable step whose dependencies are done, (3) after each step evaluates the outcome,
(4) on a QA rework request appends `reasoning(strict)` + `qa(revalidate)` once, (5) composes the final decision package when nothing is runnable.

Intents and plans: `full_analysis` (8 steps), `readiness_report`, `match_role`, `skill_gap`, `training`, `analyze_resumes`, `knowledge_qa`.

## Data flow (demo scenario)
```mermaid
flowchart LR
  F[35 resumes PDF/DOCX] --> V[validate type, size, magic bytes] --> T[extract text] --> P[profile extraction] --> C[(candidates)]
  T --> X[(kb_chunks)]
  JD[Job description] --> J[parse required/preferred skills] --> JB[(jobs)]
  C & JB --> M[matching: 5 weighted components] --> RK[ranking + explanations]
  RK --> RS[reasoning: 3 strategies, reflection, confidence] --> QA[QA gate] --> AU[automation: shortlist, report, approvals]
  AU --> AP[(approvals pending)] --> H{human decision} -->|approve| OB[(outbox)]
  H -->|reject| END[recorded]
```

## Security architecture
- **AuthN**: PBKDF2-SHA256 (200k iterations) password hashes; JWT HS256 (secret from env); login throttling (5 failures / 5 min per account).
- **AuthZ**: RBAC (`admin`, `coordinator`, `student`) enforced per endpoint; students get knowledge Q&A only, redacted run output, redacted WebSocket events.
- **Tool layer**: each agent has a tool allow-list; `external` tools require an approved approval record, checked inside the tool dispatcher (not in the agent).
- **Uploads**: extension allow-list, size cap, magic-byte and DOCX structure check, PDF page cap, no file stored on disk (text only), HTML-escaped report rendering.
- **Privacy**: contact details masked by default; reveal is audited; protected attributes never enter scoring.
- **Secrets**: only via environment; `.env` git-ignored; `.env.example` provided.
- **Audit**: every login, upload, run, reveal, approval decision, download is written to `audit_logs`; every agent/tool event to `events`.
- **Not covered yet**: rate limiting, malware scanning, field-level encryption, SSO, multi-tenant isolation.

## Responsible AI controls
Weights visible and adjustable; every score decomposes into component contributions; non-shortlisted candidates are "referred to training", never "rejected" (a QA check scans for rejection language);
fairness screening (group means, four-fifths rule on shortlist rate for groups of >=3); confidence + uncertainty per recommendation; assumptions listed separately from sourced facts.

## Key technical decisions
- **LangGraph supervisor loop** over a fixed linear pipeline: the graph can re-route (rework, retries, resume).
- **Event bus as source of truth for observability**: UI trace, command center, audit and tests all read the same events.
- **Deterministic core, optional LLM**: scoring, validation and gating never depend on an LLM; the LLM only classifies intent, narrates and answers over retrieved text. This keeps decisions reproducible and testable.
- **Idempotency keys** on approvals, outbox rows and reports so retries/resumes never duplicate side effects.
