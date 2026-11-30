# 5-7 minute demonstration script
Setup: backend with `AGENT_STEP_DELAY=0.6` (so collaboration is visible) and `ALLOW_FAULT_INJECTION=true`; frontend running; two browser windows (Command Center and Workflow).

**0:00 - Framing (30 s).** "Placement offices get hundreds of resumes. NEXUS AI doesn't just rank them - agents plan, divide the work, check each other, and a human approves every consequential step."

**0:30 - Load the cohort (45 s).** Sign in as coordinator. Overview → *Load demo cohort*. Say clearly: 35 synthetic resumes. Open Document Intelligence: point at incomplete files (missing fields), the CGPA 11.2 flag, and the duplicate.

**1:15 - Job description (30 s).** Opportunity Matching: show the parsed required/preferred skills. Drag the *experience* weight to 100% and back: ranking recomputes; expand one candidate to show the explanation (every point traced to a component).

**1:45 - Start the complex request (90 s).** Workflow Automation → Full analysis, shortlist 8. In the second window (Command Center) narrate the graph: Orchestrator → Data ("34 profiles, 1 duplicate excluded") → Skills → Research → Matching → Reasoning → QA gate → Automation → QA final check. Open the trace: tool calls, the reflection step, the QA validation message.

**3:15 - Decision Engine (60 s).** Three strategies compared (skills-first, balanced, potential-first) with composite scores; the chosen one and why; per-candidate confidence and *uncertainty* ("claims without project evidence"). Show the QA checks including the fairness warning.

**4:15 - Human in the loop (45 s).** Pending approvals: preview the draft email, add a note, *Approve* the share action, *Reject* or approve the notification. Show the outbox. Try approving again: refused (no duplicate send).

**5:00 - Resilience (45 s).** Start another run with fault injection on *skills*: show "retrying, 2 attempts" and completion. Mention (and optionally show) hard-failure → **Resume** skips finished steps and creates no duplicate approvals.

**5:45 - Copilot + report (45 s).** In AI Copilot type "Identify candidates suitable for Python developer positions", then "Find the most common skill gaps" (conversation remembers the job). Download the PDF report.

**6:30 - Honest close (30 s).** "Demo mode here is rule-based; with a Claude key the planner, narration and Q&A use the LLM - scoring and validation stay deterministic and auditable. Next: LLM-assisted extraction, real data sources, parallel agents, other sectors."

Fallbacks: if the network is down everything still runs (demo mode is offline). If a run misbehaves, open Command Center → Execution history.
