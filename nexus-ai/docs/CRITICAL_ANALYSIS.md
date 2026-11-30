# Critical analysis of the project vision

**1. The actual problem.** Placement teams and recruiters drown in unstructured resumes. The costly part is not reading one resume but
triaging hundreds consistently, explaining why someone ranks where they do, finding cohort-wide skill gaps, and producing an auditable shortlist
without letting a score become an automatic decision. The product is *explainable triage plus preparation of human decisions*.

**2. What is innovative.** Not the chatbot. The distinctive parts are: (a) a supervisor graph that plans, delegates, evaluates and *re-delegates* when QA
finds a problem; (b) decisions presented as competing strategies with confidence and uncertainty derived from data (completeness, claimed-vs-evidenced skills, score margins);
(c) an enforced approval gate at the tool layer (external tools physically refuse to run without an approved decision); (d) fairness screening and exclusion of protected attributes built into scoring.

**3. Are all eight agents necessary?** Honest answer: *functionally, four are essential; the rest are justified by separation of duties.*
| Agent | Verdict |
|---|---|
| Orchestrator | Essential - planning, routing, recovery |
| Data Intelligence | Essential - everything depends on data quality |
| Opportunity Matching | Essential - the core computation |
| Quality Assurance | Essential - independent validation is what makes the output trustworthy; it re-reads source records rather than trusting upstream agents |
| Reasoning | Justified - strategy comparison, confidence, reflection. Could be merged with Matching in a leaner product |
| Skill Intelligence | Justified - cohort gaps and training. Overlaps with Matching on per-candidate skill data |
| Research | Weakest case today - with a small internal knowledge base it is mostly policy/context retrieval. It becomes necessary when connected to real labour-market sources |
| Automation | Justified - isolates side effects (reports, approvals) so only one agent can propose external actions |

**4. Most valuable MVP features.** Resume ingestion with data-quality flags; explainable ranking with recruiter-adjustable weights; the approval gate; the skill-gap report. These are what a placement office would pay for.

**5. Technical risks and limitations.**
- Rule-based extraction is brittle on creative layouts and non-English resumes; an LLM-assisted extractor with schema validation is the obvious next step.
- Scores can encode proxies (CGPA, project count reflect opportunity). Screening flags help but do not prove fairness; needs periodic human audit.
- LLM output (when enabled) must stay constrained to retrieved facts; resume text is untrusted input (prompt injection).
- "Agents" are sequential here; true parallelism and long-running durable execution need a queue and LangGraph checkpointing.
- In-process state (login throttle, WebSocket fan-out) breaks with multiple replicas - use Redis.
- The knowledge base is tiny and internal; claims about market trends must not be made until real sources are connected.

**6. Demonstrating genuine agentic behaviour in the hackathon.** Show things a scripted flow cannot do:
(1) the same request produces a *different plan* for a different intent; (2) turn on fault injection and show a retry, then a hard failure and a **resume that skips completed steps and creates no duplicate approvals**;
(3) change the weights live and watch the ranking and the chosen strategy change; (4) try to make the Automation agent send mail without approval and show the tool refusing (covered by a test);
(5) show the QA agent catching a tampered score (test `test_qa_detects_tampering`); (6) open the trace and point at real tool calls and inter-agent messages in the event stream.
