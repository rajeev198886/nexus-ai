from .data_agent import DataIntelligenceAgent
from .skill_agent import SkillIntelligenceAgent
from .research_agent import ResearchAgent
from .matching_agent import OpportunityMatchingAgent
from .reasoning_agent import ReasoningAgent
from .automation_agent import AutomationAgent
from .qa_agent import QualityAssuranceAgent

AGENTS = {a.key: a() for a in (DataIntelligenceAgent, SkillIntelligenceAgent, ResearchAgent, OpportunityMatchingAgent,
                               ReasoningAgent, AutomationAgent, QualityAssuranceAgent)}

ORCHESTRATOR = {"key": "orchestrator", "name": "Orchestrator Agent",
                "role": "Understands requests, plans, delegates, monitors and composes the final decision",
                "description": "LangGraph supervisor: classifies intent, builds an execution plan, routes steps to specialists, handles retries and rework."}
