"""Tests for Phase 2: Deterministic Quality Assessment Agent and Dimension Scoring."""

import pandas as pd
import pytest

from app.agents.profiler_agent import DataProfilingAgent
from app.agents.quality_assessor_agent import QualityAssessmentAgent
from app.core.config import settings
from app.schemas.enums import QualityDimension, RiskLevel


@pytest.fixture
def profiler_agent():
    return DataProfilingAgent()


@pytest.fixture
def quality_agent():
    return QualityAssessmentAgent()


def test_quality_assessment_clean_dataset(profiler_agent, quality_agent):
    """Verify quality assessment on a completely clean dataset achieves near-perfect score."""
    clean_df = pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 5],
            "age": [25, 30, 35, 40, 45],
            "salary": [50000.0, 60000.0, 70000.0, 80000.0, 90000.0],
            "city": ["New York", "Chicago", "Boston", "Denver", "Seattle"],
            "is_active": [True, False, True, True, False],
        }
    )

    profile = profiler_agent.profile_dataframe(clean_df, dataset_id="ds_clean", version_id="ds_clean_v0")
    report = quality_agent.assess_quality(profile)

    assert report.dataset_id == "ds_clean"
    assert report.version_id == "ds_clean_v0"
    # With no missing, no dupes, no outliers, score should be >= 95.0
    assert report.overall_score >= 95.0
    assert report.dimension_scores.completeness == 100.0
    assert report.dimension_scores.uniqueness == 100.0
    assert report.dimension_scores.validity == 100.0
    assert report.dimension_scores.consistency == 100.0
    assert report.dimension_scores.accuracy_plausibility == 100.0
    assert report.dimension_scores.integrity >= 95.0

    # Should have 0 critical or high issues
    critical_or_high = [
        issue
        for issue in report.issues
        if issue.severity in (RiskLevel.CRITICAL, RiskLevel.HIGH)
    ]
    assert len(critical_or_high) == 0


def test_quality_assessment_dirty_dataset(profiler_agent, quality_agent):
    """Verify quality assessment detects missingness, duplicates, outliers, and inconsistency."""
    dirty_df = pd.DataFrame(
        {
            "id": [1, 2, 3, 4, 5, 5, 7, 8, 9, 10],  # duplicate row at 4 & 5
            "num_missing": [10.0, None, None, None, 20.0, 20.0, 30.0, None, 40.0, 50.0],  # 40% missing -> HIGH
            "num_outlier": [100.0, 102.0, 99.0, 101.0, 100.0, 100.0, 98.0, 103.0, 101.0, 99999.0],  # extreme outlier
            "casing": ["USA", "usa", "USA", "Usa", "USA", "USA", "usa", "USA", "USA", "USA"],  # mixed casing
            "constant": ["Const", "Const", "Const", "Const", "Const", "Const", "Const", "Const", "Const", "Const"],
        }
    )

    profile = profiler_agent.profile_dataframe(dirty_df, dataset_id="ds_dirty", version_id="ds_dirty_v0")
    report = quality_agent.assess_quality(profile)

    assert report.overall_score < 95.0
    assert report.dimension_scores.completeness < 100.0
    assert report.dimension_scores.uniqueness < 100.0
    assert report.dimension_scores.accuracy_plausibility < 100.0

    # Verify detected issue dimensions
    dimensions = [i.dimension for i in report.issues]
    assert QualityDimension.COMPLETENESS in dimensions
    assert QualityDimension.UNIQUENESS in dimensions
    assert QualityDimension.ACCURACY_PLAUSIBILITY in dimensions
    assert QualityDimension.CONSISTENCY in dimensions
    assert QualityDimension.INTEGRITY in dimensions

    # Verify specific issue severity and evidence
    missing_issue = next(
        i for i in report.issues
        if i.dimension == QualityDimension.COMPLETENESS and i.column == "num_missing"
    )
    assert missing_issue.severity == RiskLevel.HIGH
    assert missing_issue.observed_value == 40.0
    assert missing_issue.threshold == settings.MISSING_HIGH_THRESHOLD

    dupe_issue = next(i for i in report.issues if i.dimension == QualityDimension.UNIQUENESS)
    assert dupe_issue.observed_value == 10.0  # 1 duplicate row out of 10 = 10%


def test_quality_dimensions_and_thresholds(profiler_agent, quality_agent):
    """Verify explainable weighted scoring computes the overall score correctly."""
    df = pd.DataFrame(
        {
            "a": [1, 2, 3, 4],
            "b": [None, None, 1, 2],
        }
    )
    profile = profiler_agent.profile_dataframe(df, dataset_id="ds_w", version_id="ds_w_v0")
    report = quality_agent.assess_quality(profile)

    # Weights: completeness 0.25, uniqueness 0.15, validity 0.20, consistency 0.15, accuracy_plausibility 0.15, integrity 0.10
    expected_overall = (
        report.dimension_scores.completeness * 0.25
        + report.dimension_scores.uniqueness * 0.15
        + report.dimension_scores.validity * 0.20
        + report.dimension_scores.consistency * 0.15
        + report.dimension_scores.accuracy_plausibility * 0.15
        + report.dimension_scores.integrity * 0.10
    )
    assert abs(report.overall_score - round(expected_overall, 2)) < 1e-2
    assert report.overall_score == quality_agent.calculate_overall_score(report.dimension_scores, report.weights)
    assert "missing_warning" in report.thresholds
