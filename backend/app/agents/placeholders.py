from app.agents.base import BaseAgent
from app.agents.critic_agent import CriticAgent
from app.agents.duplicate_agent import DuplicateAgent
from app.agents.encoding_agent import EncodingAgent
from app.agents.feature_processing_agent import FeatureProcessingAgent
from app.agents.missing_value_agent import MissingValueAgent
from app.agents.outlier_agent import OutlierAgent
from app.agents.profiler_agent import DataProfilingAgent
from app.agents.quality_assessor_agent import QualityAssessmentAgent
from app.agents.registry import agent_registry
from app.agents.repair_planner_agent import RepairPlannerAgent
from app.agents.transformation_agent import TransformationAgent
from app.agents.validation_agent import ValidationAgent
from app.schemas.state import WorkflowState


class OrchestratorAgent(BaseAgent):
    """Central coordinator managing workflow transitions and human gate interactions."""
    def __init__(self) -> None:
        super().__init__(
            name="OrchestratorAgent",
            description="Coordinates multi-agent execution, state updates, and human gates.",
        )
        self.default_operation = "ORCHESTRATE"

    async def execute(self, state: WorkflowState) -> WorkflowState:
        self.logger.info(f"Orchestrating workflow state for {state.workflow_id}")
        return state


class MLReadinessAgent(BaseAgent):
    """Evaluates readiness for Machine Learning / Deep Learning model consumption."""
    def __init__(self) -> None:
        super().__init__(
            name="MLReadinessAgent",
            description="Assesses ML readiness score (0-100) and tensor compatibility.",
        )
        self.default_operation = "ASSESS_ML_READINESS"

    async def execute(self, state: WorkflowState) -> WorkflowState:
        self.logger.info("Assessing ML/DL readiness (Placeholder)")
        return state


class DownstreamEvaluator(BaseAgent):
    """Measures empirical downstream ML performance delta (Raw Baseline vs Cleaned)."""
    def __init__(self) -> None:
        super().__init__(
            name="DownstreamEvaluator",
            description="Evaluates benchmark ML models to objectively quantify data quality lift.",
        )
        self.default_operation = "BENCHMARK_ML"

    async def execute(self, state: WorkflowState) -> WorkflowState:
        self.logger.info("Executing downstream ML benchmarking (Placeholder)")
        return state


class ReportGenerator(BaseAgent):
    """Compiles publication-grade PDF reports, JSON lineage manifests, and clean datasets."""
    def __init__(self) -> None:
        super().__init__(
            name="ReportGenerator",
            description="Generates final audit reports, executive summaries, and export bundles.",
        )
        self.default_operation = "GENERATE_REPORT"

    async def execute(self, state: WorkflowState) -> WorkflowState:
        self.logger.info("Generating final reports and export bundle (Placeholder)")
        return state


def register_all_placeholder_agents() -> None:
    """Instantiates and registers all 15 core SYNTERA agents into the central registry."""
    agents = [
        OrchestratorAgent(),
        DataProfilingAgent(),
        QualityAssessmentAgent(),
        RepairPlannerAgent(),
        DuplicateAgent(),
        MissingValueAgent(),
        OutlierAgent(),
        EncodingAgent(),
        TransformationAgent(),
        FeatureProcessingAgent(),
        ValidationAgent(),
        CriticAgent(),
        MLReadinessAgent(),
        DownstreamEvaluator(),
        ReportGenerator(),
    ]
    for agent in agents:
        agent_registry.register(agent)
