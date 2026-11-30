# Roadmap through 2036
| Horizon | Focus | Milestones |
|---|---|---|
| 2026-27 (hardening) | Make the prototype production-grade | LLM-assisted extraction with schema validation + OCR; run against real MongoDB; SMTP/SES delivery; rate limiting; Redis for shared state; LangGraph checkpointing; parallel agent branches; accessibility audit; first pilot with one institution |
| 2027-29 (platform) | Vertical copilots on shared agent core | Plugin interface for agents/tools; connectors (ATS, LMS, calendars); multilingual resumes; skills ontology (e.g. ESCO/O*NET mapping); fairness dashboard with longitudinal tracking; interview-scheduling agent (approval-gated) |
| 2029-32 (sector expansion) | Same architecture, new domains | Healthcare administration (shift/credential matching), education (course-pathway advising), public services (case triage with mandatory human sign-off), SME operations |
| 2032-36 (autonomy with accountability) | Higher autonomy where evidence supports it | Graduated autonomy levels per action class with measured error budgets; continuous evaluation harness; cryptographically verifiable audit trails; federated/privacy-preserving analytics across institutions; regulator-ready explanation reports (e.g. EU AI Act high-risk obligations for hiring systems) |

Principles that stay fixed: consequential decisions keep a named human owner; autonomy is earned per action class from measured performance; every recommendation stays explainable and auditable.
