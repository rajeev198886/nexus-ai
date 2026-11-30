# Test results

Executed in the build environment with `cd backend && pytest -v` (database: mongomock in-memory; LLM: demo mode; no network services).

```
tests/test_api_workflow.py::test_auth_and_rbac PASSED                   
tests/test_api_workflow.py::test_upload_endpoint_rejects_bad_files PASSED
tests/test_api_workflow.py::test_contact_masking_and_audit PASSED       
tests/test_api_workflow.py::test_full_workflow_end_to_end PASSED        
tests/test_api_workflow.py::test_approval_gate_and_idempotency PASSED   
tests/test_api_workflow.py::test_external_tool_blocked_without_approval PASSED
tests/test_api_workflow.py::test_recovery_retry_and_resume PASSED       
tests/test_api_workflow.py::test_resume_after_hard_failure PASSED       
tests/test_api_workflow.py::test_qa_detects_tampering PASSED            
tests/test_api_workflow.py::test_copilot_commands_and_memory PASSED     
tests/test_api_workflow.py::test_knowledge_qa_cites_sources_and_student_limits PASSED
tests/test_api_workflow.py::test_needs_job_graceful PASSED              
tests/test_api_workflow.py::test_live_ranking_endpoint_with_weights PASSED
tests/test_core.py::test_taxonomy_boundaries PASSED                     
tests/test_core.py::test_extraction_docx_and_pdf PASSED                 
tests/test_core.py::test_upload_validation PASSED                       
tests/test_core.py::test_data_quality_problems_detected PASSED          
tests/test_core.py::test_jd_parse PASSED                                
tests/test_core.py::test_matching_explainable_and_weights PASSED        
tests/test_core.py::test_protected_attributes_not_scoring_features PASSED
tests/test_core.py::test_fairness_flags_disparity PASSED                
============================= 21 passed in 14.46s ==============================
```

## What the tests prove
- **Extraction**: DOCX and PDF resumes parse into profiles; deliberate data problems (missing projects/email, CGPA 11.2) are detected.
- **Upload safety**: wrong extension, fake PDF/DOCX, path traversal, empty and oversize files are rejected.
- **Matching**: totals equal the weighted sum of components; changing weights changes the order; protected attributes are not scoring features; fairness flags fire on a synthetic disparity.
- **End-to-end workflow** on 35 resumes: 7 agents / 8 steps complete, 34 unique profiles + 1 duplicate excluded, 8-candidate shortlist, QA verdict pass/warn, inter-agent messages + tool calls + reflection present in the event log, nothing sent before approval, PDF and HTML reports download.
- **Human-in-the-loop**: approval executes once; second approval returns 409; no duplicate outbox rows; students cannot approve; external tool refuses without approval; tools outside an agent's allow-list are refused.
- **Recovery**: a transient fault is retried (2 attempts); a hard failure is resumed via `/retry` without redoing finished steps or duplicating approvals.
- **QA independence**: tampered score and an unsupported skill claim are caught and rework targets the right agents.
- **Copilot**: all six example commands from the brief classify to the right intent and run; conversation memory reuses the job; students are restricted to Q&A with cited sources.

## What was NOT tested
Real Claude API calls, a real MongoDB server, Docker builds, sentence-transformers, browser rendering of the UI (the frontend was type-checked and built, and the REST/WebSocket contract was exercised against a live uvicorn server), non-synthetic resumes, load/performance, penetration testing.
