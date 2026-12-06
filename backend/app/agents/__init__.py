from app.agents.base import BaseAgent
from app.agents.placeholders import (
    CriticAgent,
    DataProfilingAgent,
    DownstreamEvaluator,
    DuplicateAgent,
    EncodingAgent,
    FeatureProcessingAgent,
    MissingValueAgent,
    OrchestratorAgent,
    OutlierAgent,
    QualityAssessmentAgent,
    RepairPlannerAgent,
    ReportGenerator,
    TransformationAgent,
    ValidationAgent,
    register_all_placeholder_agents,
)
from app.agents.readiness_agent import MLReadinessAgent
from app.agents.registry import AgentRegistry, agent_registry

# Auto-register all agents on package import
register_all_placeholder_agents()
agent_registry.register(MLReadinessAgent())

__all__ = [
    "BaseAgent",
    "AgentRegistry",
    "agent_registry",
    "OrchestratorAgent",
    "DataProfilingAgent",
    "QualityAssessmentAgent",
    "RepairPlannerAgent",
    "DuplicateAgent",
    "MissingValueAgent",
    "OutlierAgent",
    "EncodingAgent",
    "TransformationAgent",
    "FeatureProcessingAgent",
    "ValidationAgent",
    "CriticAgent",
    "MLReadinessAgent",
    "DownstreamEvaluator",
    "ReportGenerator",
    "register_all_placeholder_agents",
]
