from app.schemas.enums import HumanGate1Status, HumanGate2Status
from app.schemas.human_gate import (
    Gate1ApprovalPayload,
    Gate2ApprovalPayload,
    ModificationItem,
)


def test_human_gate_1_payloads():
    """Test Human Gate 1 approval, modification, and rejection contracts."""
    # 1. Direct Approval
    p_approve = Gate1ApprovalPayload(
        decision=HumanGate1Status.APPROVED,
        reviewer_id="lead_data_engineer",
        comments="Approved as proposed.",
    )
    assert p_approve.decision == HumanGate1Status.APPROVED
    assert p_approve.reviewer_id == "lead_data_engineer"

    # 2. Modification with overrides
    mod = ModificationItem(
        recommendation_id="rec_salary_impute",
        action=HumanGate1Status.MODIFIED,
        override_strategy="median",
        override_parameters={"fill_value": 50000},
        comments="Use median instead of KNN due to compute constraints.",
    )
    p_modify = Gate1ApprovalPayload(
        decision=HumanGate1Status.MODIFIED,
        reviewer_id="lead_data_engineer",
        modifications=[mod],
    )
    assert p_modify.decision == HumanGate1Status.MODIFIED
    assert len(p_modify.modifications) == 1
    assert p_modify.modifications[0].override_strategy == "median"

    # 3. Rejection
    p_reject = Gate1ApprovalPayload(
        decision=HumanGate1Status.REJECTED,
        reviewer_id="lead_data_engineer",
        comments="Too many high-risk column drops proposed.",
    )
    assert p_reject.decision == HumanGate1Status.REJECTED


def test_human_gate_2_payloads():
    """Test Human Gate 2 final verification approval and rejection contracts."""
    # 1. Final Approval
    p_approve = Gate2ApprovalPayload(
        decision=HumanGate2Status.APPROVED,
        reviewer_id="ml_architect",
        comments="Dataset is clean and ML-ready. Ready for production training.",
    )
    assert p_approve.decision == HumanGate2Status.APPROVED

    # 2. Final Rejection with structured feedback
    p_reject = Gate2ApprovalPayload(
        decision=HumanGate2Status.REJECTED,
        reviewer_id="ml_architect",
        comments="Do not remove high Salary outliers. They represent legitimate elite customers.",
        target_columns_feedback={"Salary": "Preserve high-end distribution without dropping."},
    )
    assert p_reject.decision == HumanGate2Status.REJECTED
    assert p_reject.target_columns_feedback["Salary"] is not None
