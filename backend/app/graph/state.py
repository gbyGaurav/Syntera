from typing import Any

from typing_extensions import TypedDict


class SynteraGraphState(TypedDict, total=False):
    """LangGraph state representation passed between graph nodes."""
    workflow_id: str
    dataset_id: str
    original_file_path: str
    current_version: str
    current_version_id: str | None
    candidate_version_id: str | None
    final_version_id: str | None
    workflow_status: str
    repair_iteration: int
    max_repair_iterations: int

    # Agent payloads (serialized dicts / schemas)
    profile: dict[str, Any] | None
    quality_report: dict[str, Any] | None
    repair_plan: dict[str, Any] | None
    repair_execution_summary: dict[str, Any] | None
    validation_results: dict[str, Any] | None
    validation_report: dict[str, Any] | None
    critic_result: dict[str, Any] | None
    critic_report: dict[str, Any] | None
    ml_readiness: dict[str, Any] | None
    ml_evaluation: dict[str, Any] | None

    # Human Gate 1 (Repair Plan Approval)
    human_gate_1_status: str  # PENDING, APPROVED, MODIFIED, REJECTED
    human_gate_1_comments: str | None
    human_gate_1_modifications: list[dict[str, Any]] | None

    # Human Gate 2 (Final Dataset Verification)
    human_gate_2_status: str  # PENDING, APPROVED, REJECTED
    human_gate_2_comments: str | None

    # Telemetry and Execution Auditing
    active_agent: str | None
    agent_executions: list[dict[str, Any]]
    lineage_events: list[dict[str, Any]]
    errors: list[str]
    is_completed: bool
