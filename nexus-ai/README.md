# NEXUS AI - Autonomous Multi-Agent Decision & Workforce Intelligence

A working prototype of an agentic decision-support platform for **campus recruitment, workforce intelligence and career development**.
A placement coordinator uploads resumes and a job description; an **orchestrator agent** plans the work, delegates to **seven specialist agents**
(LangGraph), the agents exchange results, a **QA agent** validates them, and a human approves anything consequential.

> **Human-in-the-loop by design.** No candidate is ever rejected by an AI score. Every shortlist and every external message needs a named human approval.

## What is real, and what is demo (read this first)

| Area | Status |
|---|---|
| Agent orchestration (LangGraph supervisor graph, plan, delegation, retries, rework loop, resume after failure) | Implemented and tested |
| Resume parsing (PDF via PyMuPDF, DOCX via python-docx), validation, profile extraction | Implemented and tested on the synthetic cohort. **Rule-based** (regex + skill taxonomy), so unusual layouts will extract less well |
| Explainable weighted matching, adjustable weights, fairness screening | Implemented and tested |
| RAG (TF-IDF retrieval over knowledge base + uploaded resumes) | Implemented and tested |
| Auth (JWT), RBAC, upload validation, masking, audit log, approval gate, idempotent actions | Implemented and tested |
| Report generation (HTML + PDF) | Implemented and tested |
| React dashboard (10 pages), live WebSocket event stream | Type-checked, built, WebSocket/REST verified against the running server. **Not visually tested in a browser here** - please click through it |
| **Claude LLM integration** (intent classification, narrative summaries, rationale, Q&A) | Code-complete but **not exercised here: no API key was available**. Without `ANTHROPIC_API_KEY` the system runs in labelled **demo mode** (rule-based planner, template summaries, extractive Q&A). Every output states which mode produced it |
| MongoDB | Used through `pymongo`; tests ran against `mongomock`. **Not run against a real mongod**. If Mongo is unreachable the backend falls back to an in-memory store and says so |
| Docker / docker-compose | Written, **not executed** here |
| Sentence-Transformers | Optional (`USE_SENTENCE_TRANSFORMERS=true`); default is TF-IDF cosine. Neural path untested |
| Candidate e-mail delivery | **Stub**: approved messages go to an `outbox` collection. Plug SMTP/SES into `send_notifications` |
| Knowledge base | Small, internal, project-curated notes labelled `internal-curated`. They are **not** external market research |
| Demo resumes | 35 **synthetic, fictional** candidates (`example.edu` addresses), with deliberate data problems (missing fields, bad CGPA, one duplicate) |

Agents run **sequentially** (the plan records dependencies, but there is no parallel execution yet).

## Quick start

### Option A - local (recommended for the hackathon)
```bash
cp .env.example backend/.env            # edit JWT_SECRET; add ANTHROPIC_API_KEY if you have one
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# second terminal
cd frontend && npm install && npm run dev      # http://localhost:5173
```
MongoDB is optional locally: without it the backend uses an in-memory store (data resets on restart).

### Option B - Docker
```bash
cp .env.example .env && docker compose up --build     # http://localhost:8080
```

### Sign in (seeded demo accounts; password = `DEMO_PASSWORD`, default `Nexus@2026` - change it)
`admin@nexus.local` (everything) · `coordinator@nexus.local` (upload, run, approve) · `student@nexus.local` (knowledge Q&A only)

### Run the 2-minute demo
1. Sign in as coordinator → **Overview → Load demo cohort** (35 synthetic resumes + sample JD).
2. **Workflow Automation → Start workflow** (Full analysis). Open **Agent Command Center** in another tab to watch agents message each other.
3. Review **Decision Engine**, approve/reject in **Workflow Automation**, download the PDF report.
Full script: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## Tests
```bash
cd backend && pytest -v        # 21 tests, see docs/TEST_RESULTS.md
cd frontend && npm run build   # type-check + production build
```

## Repository layout
```
backend/app/
  agents/       orchestrator.py (LangGraph) + 7 specialist agents + tools.py (tool registry/permissions)
  services/     documents, taxonomy, jd, matching, rag, bias, training, report, llm, ingest
  main.py       REST + WebSocket API          security.py  JWT/RBAC/masking
  db.py         MongoDB layer (+ in-memory fallback)   events.py  event bus / audit
  data/         knowledge base (*.md), training catalog
  demo/         synthetic resume generator
backend/tests/  pytest suite          frontend/  React + Vite + TS + Tailwind + Framer Motion + Recharts
docs/           architecture, schema, API, analysis, demo script, roadmap, test results, slides
```

## Documentation
[Critical analysis](docs/CRITICAL_ANALYSIS.md) · [Architecture & diagrams](docs/ARCHITECTURE.md) · [Database schema](docs/DATABASE_SCHEMA.md) ·
[API](docs/API.md) · [Demo script](docs/DEMO_SCRIPT.md) · [Roadmap to 2036](docs/ROADMAP_2036.md) · [Test results](docs/TEST_RESULTS.md) · `docs/NEXUS_AI_Hackathon_Deck.pptx`

## Known limitations
Rule-based extraction; scanned/image PDFs are rejected (no OCR); TF-IDF semantic similarity is coarse; no rate limiting beyond login throttling;
the login throttle and WebSocket subscriber list are in-process (single instance); prompt-injection inside resumes is mitigated by source-only prompts but not eliminated;
fairness checks are screening signals, not a legal compliance guarantee.
