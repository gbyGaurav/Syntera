import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models.db_models import AuditReportModel
from app.schemas.audit import AuditReport
from app.schemas.enums import LineageEventType
from app.schemas.ml_evaluation import ComparativeEvaluationResult
from app.services.lineage_service import lineage_service

logger = get_logger("syntera.services.pdf")


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas for dynamic total page count, running headers, and running footers."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_header_footer(num_pages)
            super().showPage()
        super().save()

    def draw_header_footer(self, page_count: int) -> None:
        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#64748B"))

        # Running Header (pages > 1)
        if self._pageNumber > 1:
            self.drawString(36, 756, "SYNTERA — Autonomous Data Quality Audit & Governance Report")
            self.drawRightString(576, 756, f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(36, 750, 576, 750)

        # Running Footer (all pages)
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(36, 42, 576, 42)
        self.drawString(36, 30, "Confidential — Academic & Technical Evaluation Report | SYNTERA Framework")
        self.drawRightString(576, 30, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


class PDFReportGenerator:
    """Generates publication-quality PDF reports for SYNTERA datasets."""

    def __init__(self) -> None:
        self.styles = getSampleStyleSheet()
        self._init_custom_styles()

    def _init_custom_styles(self) -> None:
        """Configures typography styles for clean academic audit formatting."""
        self.styles.add(
            ParagraphStyle(
                name="ReportTitle",
                fontName="Helvetica-Bold",
                fontSize=20,
                leading=24,
                textColor=colors.HexColor("#0F172A"),
                spaceAfter=4,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="ReportSubtitle",
                fontName="Helvetica",
                fontSize=9,
                leading=13,
                textColor=colors.HexColor("#475569"),
                spaceAfter=10,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="SectionHeading",
                fontName="Helvetica-Bold",
                fontSize=12,
                leading=15,
                textColor=colors.HexColor("#0F172A"),
                spaceBefore=14,
                spaceAfter=6,
                keepWithNext=True,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="SubSectionHeading",
                fontName="Helvetica-Bold",
                fontSize=10,
                leading=13,
                textColor=colors.HexColor("#1E293B"),
                spaceBefore=8,
                spaceAfter=4,
                keepWithNext=True,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="BodyDark",
                fontName="Helvetica",
                fontSize=8.5,
                leading=11.5,
                textColor=colors.HexColor("#334155"),
                spaceAfter=6,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="TableCell",
                fontName="Helvetica",
                fontSize=7.5,
                leading=9.5,
                textColor=colors.HexColor("#1E293B"),
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="TableCellBold",
                fontName="Helvetica-Bold",
                fontSize=7.5,
                leading=9.5,
                textColor=colors.HexColor("#0F172A"),
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="TableCellHeader",
                fontName="Helvetica-Bold",
                fontSize=8,
                leading=10,
                textColor=colors.white,
            )
        )
        self.styles.add(
            ParagraphStyle(
                name="CalloutText",
                fontName="Helvetica-Oblique",
                fontSize=8,
                leading=11,
                textColor=colors.HexColor("#0F172A"),
            )
        )

    def generate_pdf(self, report: AuditReport, db: Session | None = None) -> tuple[Path, str]:
        """Renders the complete 18-section audit report into a PDF file and returns its path and SHA-256 fingerprint."""
        logger.info(f"Generating PDF for report {report.report_id}")
        dataset_reports_dir = settings.reports_dir / report.dataset_id
        dataset_reports_dir.mkdir(parents=True, exist_ok=True)

        pdf_path = dataset_reports_dir / f"audit_report_{report.report_id}.pdf"
        doc = SimpleDocTemplate(
            str(pdf_path),
            pagesize=letter,
            leftMargin=36,
            rightMargin=36,
            topMargin=46,
            bottomMargin=50,
        )

        story: list[Any] = []

        # ------------------------------------------------------------------
        # COVER / HEADER BLOCK
        # ------------------------------------------------------------------
        story.append(Paragraph("SYNTERA", self.styles["ReportTitle"]))
        story.append(
            Paragraph(
                "<b>Tagline:</b> From Raw Data to Trusted Intelligence.<br/>"
                "<b>Academic Title:</b> <i>SYNTERA: An Autonomous Multi-Agent Framework for Data Quality "
                "Assessment, Intelligent Repair, Validation, and ML/DL Readiness with Human-in-the-Loop Verification.</i>",
                self.styles["ReportSubtitle"],
            )
        )
        story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#0284C7"), spaceAfter=10))

        # Metadata banner table
        meta_data = [
            [
                Paragraph("<b>Dataset:</b>", self.styles["TableCellBold"]),
                Paragraph(report.dataset_overview.filename, self.styles["TableCell"]),
                Paragraph("<b>Dataset ID:</b>", self.styles["TableCellBold"]),
                Paragraph(report.dataset_id, self.styles["TableCell"]),
            ],
            [
                Paragraph("<b>Report ID:</b>", self.styles["TableCellBold"]),
                Paragraph(report.report_id, self.styles["TableCell"]),
                Paragraph("<b>Generated:</b>", self.styles["TableCellBold"]),
                Paragraph(report.generated_at.strftime("%Y-%m-%d %H:%M UTC"), self.styles["TableCell"]),
            ],
            [
                Paragraph("<b>Status:</b>", self.styles["TableCellBold"]),
                Paragraph(f"<b>{report.executive_summary.pipeline_status}</b>", self.styles["TableCellBold"]),
                Paragraph("<b>Gate 2 Decision:</b>", self.styles["TableCellBold"]),
                Paragraph(f"<b>{report.executive_summary.human_gate_2_decision or 'PENDING'}</b>", self.styles["TableCellBold"]),
            ],
        ]
        meta_table = Table(meta_data, colWidths=[65, 205, 80, 190])
        meta_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(meta_table)
        story.append(Spacer(1, 12))

        # ------------------------------------------------------------------
        # SECTION 1: EXECUTIVE SUMMARY
        # ------------------------------------------------------------------
        story.append(Paragraph("1. Executive Summary", self.styles["SectionHeading"]))
        story.append(Paragraph(report.executive_summary.summary_narrative, self.styles["BodyDark"]))

        exec_kpi_data = [
            [
                Paragraph("Initial DQS", self.styles["TableCellHeader"]),
                Paragraph("Post-Repair DQS", self.styles["TableCellHeader"]),
                Paragraph("Readiness Score", self.styles["TableCellHeader"]),
                Paragraph("Gate 1 Decision", self.styles["TableCellHeader"]),
                Paragraph("Gate 2 Decision", self.styles["TableCellHeader"]),
                Paragraph("Finalization", self.styles["TableCellHeader"]),
            ],
            [
                Paragraph(f"<b>{report.executive_summary.original_dqs:.1f}/100</b>", self.styles["TableCell"]),
                Paragraph(f"<b>{report.executive_summary.post_repair_dqs:.1f}/100</b>" if report.executive_summary.post_repair_dqs is not None else "N/A", self.styles["TableCell"]),
                Paragraph(f"<b>{report.executive_summary.readiness_score:.1f}/100</b>" if report.executive_summary.readiness_score is not None else "N/A", self.styles["TableCell"]),
                Paragraph(str(report.executive_summary.human_gate_1_decision or "PENDING"), self.styles["TableCellBold"]),
                Paragraph(str(report.executive_summary.human_gate_2_decision or "PENDING"), self.styles["TableCellBold"]),
                Paragraph(f"<b>{report.executive_summary.finalization_status}</b>", self.styles["TableCellBold"]),
            ],
        ]
        t_exec = Table(exec_kpi_data, colWidths=[80, 85, 85, 95, 95, 100])
        t_exec.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0F172A")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(t_exec)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 2: DATASET OVERVIEW
        # ------------------------------------------------------------------
        story.append(Paragraph("2. Dataset Overview", self.styles["SectionHeading"]))
        overview_data = [
            [
                Paragraph("Parameter", self.styles["TableCellHeader"]),
                Paragraph("Value / Details", self.styles["TableCellHeader"]),
            ],
            [
                Paragraph("Initial Snapshot Dimensions", self.styles["TableCellBold"]),
                Paragraph(f"{report.dataset_overview.initial_row_count:,} rows × {report.dataset_overview.initial_column_count} columns (Format: {report.dataset_overview.file_format.upper()})", self.styles["TableCell"]),
            ],
            [
                Paragraph("Ingestion Timestamp", self.styles["TableCellBold"]),
                Paragraph(report.dataset_overview.ingestion_timestamp.strftime("%Y-%m-%d %H:%M:%S UTC"), self.styles["TableCell"]),
            ],
            [
                Paragraph("Original File SHA-256", self.styles["TableCellBold"]),
                Paragraph(f"<font name='Courier'>{report.dataset_overview.original_sha256}</font>", self.styles["TableCell"]),
            ],
            [
                Paragraph("Version Lineage Sequence", self.styles["TableCellBold"]),
                Paragraph(f"<b>{report.repair_execution_and_lineage.lineage_path}</b>", self.styles["TableCell"]),
            ],
        ]
        t_over = Table(overview_data, colWidths=[160, 380])
        t_over.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#1E293B")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(t_over)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 3: INITIAL DATA PROFILE
        # ------------------------------------------------------------------
        story.append(Paragraph("3. Initial Data Profile (v0)", self.styles["SectionHeading"]))
        story.append(
            Paragraph(
                f"Statistical profiling evaluated {report.initial_profile.total_columns} columns across {report.initial_profile.total_rows:,} rows. "
                f"Constant features: {len(report.initial_profile.constant_columns)}, Primary Key candidates: {len(report.initial_profile.primary_key_candidates)}, "
                f"Designated target: {report.initial_profile.potential_target_column or 'None'}.",
                self.styles["BodyDark"],
            )
        )

        p_rows = [
            [
                Paragraph("Column", self.styles["TableCellHeader"]),
                Paragraph("Type", self.styles["TableCellHeader"]),
                Paragraph("Null Count (%)", self.styles["TableCellHeader"]),
                Paragraph("Unique Levels", self.styles["TableCellHeader"]),
                Paragraph("Mean / Median", self.styles["TableCellHeader"]),
                Paragraph("Std Dev", self.styles["TableCellHeader"]),
            ]
        ]
        for col in report.initial_profile.columns[:15]:  # top 15 columns for readability
            mean_med = f"{col.mean:.2f} / {col.median:.2f}" if (col.mean is not None and col.median is not None) else "—"
            std_str = f"{col.std:.2f}" if col.std is not None else "—"
            p_rows.append(
                [
                    Paragraph(col.name, self.styles["TableCellBold"]),
                    Paragraph(col.inferred_type, self.styles["TableCell"]),
                    Paragraph(f"{col.null_count} ({col.null_percentage:.1f}%)", self.styles["TableCell"]),
                    Paragraph(f"{col.unique_count:,}", self.styles["TableCell"]),
                    Paragraph(mean_med, self.styles["TableCell"]),
                    Paragraph(std_str, self.styles["TableCell"]),
                ]
            )

        t_prof = Table(p_rows, colWidths=[110, 70, 95, 80, 105, 80])
        t_prof.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#1E293B")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]
            )
        )
        story.append(t_prof)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 4: INITIAL DATA QUALITY ASSESSMENT
        # ------------------------------------------------------------------
        story.append(Paragraph("4. Initial Data Quality Assessment (6 Canonical Dimensions)", self.styles["SectionHeading"]))
        story.append(
            Paragraph(
                "Evaluates defects across the 6 canonical data-quality dimensions using expert-defined heuristic weights. "
                "<i>Note: Weights are expert heuristic baselines, not calibrated probabilities.</i>",
                self.styles["BodyDark"],
            )
        )

        dim_table_data = [
            [
                Paragraph("Canonical Dimension", self.styles["TableCellHeader"]),
                Paragraph("Heuristic Weight", self.styles["TableCellHeader"]),
                Paragraph("Score (0–100)", self.styles["TableCellHeader"]),
                Paragraph("Defect Severity Status", self.styles["TableCellHeader"]),
            ]
        ]
        for dim, weight in report.initial_quality.weights.items():
            sc = report.initial_quality.dimension_scores.get(dim, report.initial_quality.dimension_scores.get(dim.lower(), 0.0))
            stat = "HEALTHY" if sc >= 80 else ("WARNING" if sc >= 60 else "POOR")
            dim_table_data.append(
                [
                    Paragraph(dim.replace("_", " "), self.styles["TableCellBold"]),
                    Paragraph(f"{weight*100:.0f}%", self.styles["TableCell"]),
                    Paragraph(f"<b>{sc:.1f}</b>", self.styles["TableCellBold"]),
                    Paragraph(stat, self.styles["TableCell"]),
                ]
            )
        dim_table_data.append(
            [
                Paragraph("<b>OVERALL EXPLAINABLE DQS</b>", self.styles["TableCellBold"]),
                Paragraph("<b>100%</b>", self.styles["TableCellBold"]),
                Paragraph(f"<b>{report.initial_quality.overall_score:.1f}</b>", self.styles["TableCellBold"]),
                Paragraph("COMPOSITE", self.styles["TableCellBold"]),
            ]
        )
        t_dims = Table(dim_table_data, colWidths=[180, 110, 110, 140])
        t_dims.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F1F5F9")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0F172A")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(t_dims)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 5: REPAIR PLAN
        # ------------------------------------------------------------------
        story.append(Paragraph("5. AI Repair Plan (Phase 3 Synthesis)", self.styles["SectionHeading"]))
        story.append(
            Paragraph(
                f"Generated plan '{report.repair_plan.plan_id}' with {report.repair_plan.total_operations} operations "
                f"({report.repair_plan.high_risk_count} high-risk).",
                self.styles["BodyDark"],
            )
        )

        plan_table_data = [
            [
                Paragraph("Op ID", self.styles["TableCellHeader"]),
                Paragraph("Operation Type", self.styles["TableCellHeader"]),
                Paragraph("Target Columns", self.styles["TableCellHeader"]),
                Paragraph("Risk", self.styles["TableCellHeader"]),
                Paragraph("Rationale & Evidence", self.styles["TableCellHeader"]),
                Paragraph("Status", self.styles["TableCellHeader"]),
            ]
        ]
        for op in report.repair_plan.operations:
            plan_table_data.append(
                [
                    Paragraph(op.operation_id, self.styles["TableCellBold"]),
                    Paragraph(op.operation_type, self.styles["TableCell"]),
                    Paragraph(", ".join(op.target_columns) if op.target_columns else "—", self.styles["TableCell"]),
                    Paragraph(str(op.risk), self.styles["TableCell"]),
                    Paragraph(op.reason, self.styles["TableCell"]),
                    Paragraph(f"<b>{op.status}</b>", self.styles["TableCellBold"]),
                ]
            )
        t_plan = Table(plan_table_data, colWidths=[55, 95, 95, 55, 170, 70])
        t_plan.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#1E293B")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]
            )
        )
        story.append(t_plan)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 6: HUMAN GATE 1
        # ------------------------------------------------------------------
        story.append(Paragraph("6. Human Gate 1 Governance Checkpoint", self.styles["SectionHeading"]))
        g1_date_str = report.gate_1.decided_at.strftime("%Y-%m-%d %H:%M:%S UTC") if report.gate_1.decided_at else "Pending Decision"
        g1_data = [
            [
                Paragraph("Decision Outcome", self.styles["TableCellBold"]),
                Paragraph(f"<b>{report.gate_1.decision}</b>", self.styles["TableCellBold"]),
                Paragraph("Reviewer ID", self.styles["TableCellBold"]),
                Paragraph(report.gate_1.reviewer_id, self.styles["TableCell"]),
            ],
            [
                Paragraph("Timestamp", self.styles["TableCellBold"]),
                Paragraph(g1_date_str, self.styles["TableCell"]),
                Paragraph("Operations Count", self.styles["TableCellBold"]),
                Paragraph(f"Approved: {report.gate_1.approved_operations_count} | Customized: {report.gate_1.customized_operations_count} | Rejected: {report.gate_1.rejected_operations_count}", self.styles["TableCell"]),
            ],
            [
                Paragraph("Reviewer Comments", self.styles["TableCellBold"]),
                Paragraph(report.gate_1.comments or "None recorded", self.styles["TableCell"]),
                Paragraph("Authorization Principle", self.styles["TableCellBold"]),
                Paragraph("Enforced strict human sign-off before executing modifications.", self.styles["TableCell"]),
            ],
        ]
        t_g1 = Table(g1_data, colWidths=[100, 170, 110, 160])
        t_g1.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(t_g1)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 7: REPAIR EXECUTION & VERSION LINEAGE
        # ------------------------------------------------------------------
        story.append(Paragraph("7. Repair Execution & Version Lineage Tree", self.styles["SectionHeading"]))
        lineage_table_data = [
            [
                Paragraph("Version", self.styles["TableCellHeader"]),
                Paragraph("Parent ID", self.styles["TableCellHeader"]),
                Paragraph("Dimensions", self.styles["TableCellHeader"]),
                Paragraph("SHA-256 Fingerprint", self.styles["TableCellHeader"]),
                Paragraph("Agent / Service", self.styles["TableCellHeader"]),
                Paragraph("Created Timestamp", self.styles["TableCellHeader"]),
            ]
        ]
        for v in report.repair_execution_and_lineage.versions:
            p_id = v.parent_version_id[:8] if v.parent_version_id else "ROOT (None)"
            lineage_table_data.append(
                [
                    Paragraph(f"<b>{v.version_tag}</b>", self.styles["TableCellBold"]),
                    Paragraph(p_id, self.styles["TableCell"]),
                    Paragraph(f"{v.row_count:,} × {v.column_count}", self.styles["TableCell"]),
                    Paragraph(f"<font name='Courier'>{v.sha256_hash[:16]}...</font>", self.styles["TableCell"]),
                    Paragraph(v.agent, self.styles["TableCell"]),
                    Paragraph(v.created_at.strftime("%Y-%m-%d %H:%M"), self.styles["TableCell"]),
                ]
            )
        t_lin = Table(lineage_table_data, colWidths=[55, 75, 80, 130, 110, 90])
        t_lin.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0F172A")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]
            )
        )
        story.append(t_lin)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 8: VALIDATION REPORT
        # ------------------------------------------------------------------
        story.append(Paragraph("8. Empirical Differential Validation Report (Phase 5)", self.styles["SectionHeading"]))
        if report.validation.has_validation:
            story.append(
                Paragraph(
                    f"Differential analysis compared candidate version against parent version. Overall Validation Status: <b>{report.validation.overall_status}</b>. "
                    f"Score delta: <b>{report.validation.score_delta:+.1f} pts</b> (pre: {report.validation.pre_repair_score:.1f} → post: {report.validation.post_repair_score:.1f}). "
                    f"Row retention: {report.validation.row_retention_ratio*100:.1f}%.",
                    self.styles["BodyDark"],
                )
            )
            v_rows = [
                [
                    Paragraph("Dimension", self.styles["TableCellHeader"]),
                    Paragraph("Pre-Repair Score", self.styles["TableCellHeader"]),
                    Paragraph("Post-Repair Score", self.styles["TableCellHeader"]),
                    Paragraph("Score Delta", self.styles["TableCellHeader"]),
                    Paragraph("Status", self.styles["TableCellHeader"]),
                ]
            ]
            for vr in report.validation.dimension_results:
                v_rows.append(
                    [
                        Paragraph(vr.dimension.replace("_", " "), self.styles["TableCellBold"]),
                        Paragraph(f"{vr.score_before:.1f}", self.styles["TableCell"]),
                        Paragraph(f"{vr.score_after:.1f}", self.styles["TableCell"]),
                        Paragraph(f"{vr.score_delta:+.1f}", self.styles["TableCellBold"]),
                        Paragraph(str(vr.status), self.styles["TableCell"]),
                    ]
                )
            t_v = Table(v_rows, colWidths=[150, 100, 100, 95, 95])
            t_v.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#1E293B")),
                        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                    ]
                )
            )
            story.append(t_v)
        else:
            story.append(Paragraph("Differential validation has not been performed on this dataset.", self.styles["CalloutText"]))
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 9: ADVERSARIAL CRITIC REPORT
        # ------------------------------------------------------------------
        story.append(Paragraph("9. Adversarial Critic Defect Audit", self.styles["SectionHeading"]))
        if report.critic.has_critic:
            story.append(
                Paragraph(
                    f"Adversarial Critic verdict: <b>{report.critic.verdict}</b> (Iteration: {report.critic.iteration}, Composite Risk Score: {report.critic.risk_score:.1f}/100). "
                    f"Escalated: {'YES (Exceeded Max 3 Iterations)' if report.critic.is_escalated else 'NO'}.",
                    self.styles["BodyDark"],
                )
            )
            if report.critic.findings:
                cr_findings_table = [
                    [
                        Paragraph("Finding ID", self.styles["TableCellHeader"]),
                        Paragraph("Type", self.styles["TableCellHeader"]),
                        Paragraph("Severity", self.styles["TableCellHeader"]),
                        Paragraph("Defect Title", self.styles["TableCellHeader"]),
                        Paragraph("Empirical Evidence", self.styles["TableCellHeader"]),
                    ]
                ]
                for f in report.critic.findings:
                    cr_findings_table.append(
                        [
                            Paragraph(f.finding_id, self.styles["TableCellBold"]),
                            Paragraph(f.finding_type, self.styles["TableCell"]),
                            Paragraph(str(f.severity), self.styles["TableCellBold"]),
                            Paragraph(f.title, self.styles["TableCell"]),
                            Paragraph(f.evidence, self.styles["TableCell"]),
                        ]
                    )
                t_cf = Table(cr_findings_table, colWidths=[65, 85, 65, 145, 180])
                t_cf.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#1E293B")),
                            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                        ]
                    )
                )
                story.append(t_cf)
            else:
                story.append(Paragraph("Zero high or critical adversarial defects flagged.", self.styles["CalloutText"]))
        else:
            story.append(Paragraph("Adversarial critique has not been performed on this dataset.", self.styles["CalloutText"]))
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 10: ML/DL READINESS REPORT
        # ------------------------------------------------------------------
        story.append(Paragraph("10. ML/DL Readiness Assessment (Phase 6)", self.styles["SectionHeading"]))
        if report.readiness.has_readiness:
            story.append(
                Paragraph(
                    f"Readiness Score: <b>{report.readiness.readiness_score:.1f}/100</b> | Status: <b>{report.readiness.overall_status}</b>. "
                    f"Target column: {report.readiness.target_column or 'None designated'}, Type: {report.readiness.target_type or 'N/A'}. "
                    f"Features needing scaling: {report.readiness.features_needing_scaling_count}, Leakage concerns: {report.readiness.leakage_risks_count}.",
                    self.styles["BodyDark"],
                )
            )
            r_checks_data = [
                [
                    Paragraph("Check ID", self.styles["TableCellHeader"]),
                    Paragraph("Check Name", self.styles["TableCellHeader"]),
                    Paragraph("Impact", self.styles["TableCellHeader"]),
                    Paragraph("Severity", self.styles["TableCellHeader"]),
                    Paragraph("Status", self.styles["TableCellHeader"]),
                    Paragraph("Recommendation", self.styles["TableCellHeader"]),
                ]
            ]
            for chk in report.readiness.checks:
                r_checks_data.append(
                    [
                        Paragraph(chk.check_id, self.styles["TableCellBold"]),
                        Paragraph(chk.check_name, self.styles["TableCell"]),
                        Paragraph("BLOCKING" if chk.is_blocking else "ADVISORY", self.styles["TableCellBold"]),
                        Paragraph(str(chk.severity), self.styles["TableCell"]),
                        Paragraph(chk.status, self.styles["TableCellBold"]),
                        Paragraph(chk.recommendation or "Compliant", self.styles["TableCell"]),
                    ]
                )
            t_rc = Table(r_checks_data, colWidths=[65, 125, 65, 60, 55, 170])
            t_rc.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0F172A")),
                        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                    ]
                )
            )
            story.append(t_rc)
        else:
            story.append(Paragraph("ML/DL readiness evaluation has not been performed on this dataset.", self.styles["CalloutText"]))
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 11 & 12: HUMAN GATE 2 & FINAL ARTIFACT CERTIFICATION
        # ------------------------------------------------------------------
        story.append(Paragraph("11. Human Gate 2 Governance Checkpoint", self.styles["SectionHeading"]))
        g2_date_str = report.gate_2.decided_at.strftime("%Y-%m-%d %H:%M:%S UTC") if report.gate_2.decided_at else "Pending Decision"
        g2_table_data = [
            [
                Paragraph("Evaluated Version", self.styles["TableCellBold"]),
                Paragraph(report.gate_2.evaluated_version or "N/A", self.styles["TableCell"]),
                Paragraph("Sovereign Decision", self.styles["TableCellBold"]),
                Paragraph(f"<b>{report.gate_2.decision}</b>", self.styles["TableCellBold"]),
            ],
            [
                Paragraph("Timestamp", self.styles["TableCellBold"]),
                Paragraph(g2_date_str, self.styles["TableCell"]),
                Paragraph("Reviewer", self.styles["TableCellBold"]),
                Paragraph(report.gate_2.reviewer_id, self.styles["TableCell"]),
            ],
            [
                Paragraph("Outcome Rationale", self.styles["TableCellBold"]),
                Paragraph(report.gate_2.outcome_summary, self.styles["TableCell"]),
                Paragraph("Mandatory Comments", self.styles["TableCellBold"]),
                Paragraph(report.gate_2.comments or "None recorded", self.styles["TableCell"]),
            ],
        ]
        t_g2 = Table(g2_table_data, colWidths=[100, 170, 110, 160])
        t_g2.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(t_g2)
        story.append(Spacer(1, 10))

        story.append(Paragraph("12. Final Artifact Certification", self.styles["SectionHeading"]))
        if report.final_certification.is_finalized:
            cert_data = [
                [
                    Paragraph("Status Message", self.styles["TableCellBold"]),
                    Paragraph(f"<b>{report.final_certification.status_message}</b>", self.styles["TableCell"]),
                ],
                [
                    Paragraph("Final Version ID", self.styles["TableCellBold"]),
                    Paragraph(report.final_certification.vfinal_id or "vFinal", self.styles["TableCellBold"]),
                ],
                [
                    Paragraph("Certified Dimensions", self.styles["TableCellBold"]),
                    Paragraph(f"{report.final_certification.final_row_count:,} rows × {report.final_certification.final_column_count} columns", self.styles["TableCell"]),
                ],
                [
                    Paragraph("Certified SHA-256", self.styles["TableCellBold"]),
                    Paragraph(f"<font name='Courier'>{report.final_certification.sha256_hash}</font>", self.styles["TableCellBold"]),
                ],
                [
                    Paragraph("Storage Artifact", self.styles["TableCellBold"]),
                    Paragraph(report.final_certification.parquet_path or "vFinal.parquet", self.styles["TableCell"]),
                ],
                [
                    Paragraph("Finalization Timestamp", self.styles["TableCellBold"]),
                    Paragraph(report.final_certification.finalized_at.strftime("%Y-%m-%d %H:%M:%S UTC") if report.final_certification.finalized_at else "N/A", self.styles["TableCell"]),
                ],
            ]
            t_cert = Table(cert_data, colWidths=[130, 410])
            t_cert.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F0FDF4")),
                        ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#16A34A")),
                        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBF7D0")),
                        ("TOPPADDING", (0, 0), (-1, -1), 3),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ]
                )
            )
            story.append(t_cert)
        else:
            story.append(
                Paragraph(
                    "<b>No vFinal was created because Human Gate 2 was not approved.</b><br/>"
                    "Candidate versions remain preserved byte-for-byte in the version lake without promotion.",
                    self.styles["BodyDark"],
                )
            )
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 13: COMPLETE LINEAGE TIMELINE
        # ------------------------------------------------------------------
        story.append(Paragraph("13. Complete Lineage Timeline", self.styles["SectionHeading"]))
        tl_data = [
            [
                Paragraph("Timestamp", self.styles["TableCellHeader"]),
                Paragraph("Event Type", self.styles["TableCellHeader"]),
                Paragraph("Agent / Component", self.styles["TableCellHeader"]),
                Paragraph("Summary Details", self.styles["TableCellHeader"]),
            ]
        ]
        for item in report.lineage_timeline[:20]:  # Up to 20 events
            tl_data.append(
                [
                    Paragraph(item.timestamp.strftime("%Y-%m-%d %H:%M:%S"), self.styles["TableCell"]),
                    Paragraph(item.event_type, self.styles["TableCellBold"]),
                    Paragraph(item.agent_name, self.styles["TableCell"]),
                    Paragraph(item.summary, self.styles["TableCell"]),
                ]
            )
        t_tl = Table(tl_data, colWidths=[100, 130, 110, 200])
        t_tl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#1E293B")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t_tl)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 14: AGENT EXECUTION AUDIT
        # ------------------------------------------------------------------
        story.append(Paragraph("14. Specialized Agent Execution Audit", self.styles["SectionHeading"]))
        ag_data = [
            [
                Paragraph("Agent Name", self.styles["TableCellHeader"]),
                Paragraph("Operation", self.styles["TableCellHeader"]),
                Paragraph("Phase", self.styles["TableCellHeader"]),
                Paragraph("Duration", self.styles["TableCellHeader"]),
                Paragraph("Status", self.styles["TableCellHeader"]),
                Paragraph("Versions Transition", self.styles["TableCellHeader"]),
            ]
        ]
        for ag in report.agent_executions:
            ag_data.append(
                [
                    Paragraph(ag.agent_name, self.styles["TableCellBold"]),
                    Paragraph(ag.operation, self.styles["TableCell"]),
                    Paragraph(ag.phase, self.styles["TableCell"]),
                    Paragraph(f"{ag.duration_ms:.0f} ms", self.styles["TableCell"]),
                    Paragraph(str(ag.status), self.styles["TableCellBold"]),
                    Paragraph(f"{ag.input_version_id or '—'} → {ag.output_version_id or '—'}", self.styles["TableCell"]),
                ]
            )
        t_ag = Table(ag_data, colWidths=[120, 120, 90, 60, 65, 85])
        t_ag.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0F172A")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(t_ag)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 15: DATA QUALITY BEFORE vs AFTER
        # ------------------------------------------------------------------
        story.append(Paragraph("15. Data Quality Progression (Before vs After)", self.styles["SectionHeading"]))
        q_comp_data = [
            [
                Paragraph("Quality Dimension", self.styles["TableCellHeader"]),
                Paragraph("Initial Score (v0)", self.styles["TableCellHeader"]),
                Paragraph("Post-Repair Score", self.styles["TableCellHeader"]),
                Paragraph("Score Delta", self.styles["TableCellHeader"]),
                Paragraph("Progression Status", self.styles["TableCellHeader"]),
            ]
        ]
        for row in report.quality_comparison:
            delta_str = f"{row.delta:+.2f}" if row.delta != 0 else "0.00"
            is_overall = row.dimension == "OVERALL_DQS"
            q_comp_data.append(
                [
                    Paragraph(f"<b>{row.dimension.replace('_', ' ')}</b>" if is_overall else row.dimension.replace("_", " "), self.styles["TableCellBold"] if is_overall else self.styles["TableCell"]),
                    Paragraph(f"{row.before_score:.2f}", self.styles["TableCellBold"] if is_overall else self.styles["TableCell"]),
                    Paragraph(f"{row.after_score:.2f}", self.styles["TableCellBold"] if is_overall else self.styles["TableCell"]),
                    Paragraph(f"<b>{delta_str}</b>", self.styles["TableCellBold"]),
                    Paragraph(row.status, self.styles["TableCellBold"] if is_overall else self.styles["TableCell"]),
                ]
            )
        t_qc = Table(q_comp_data, colWidths=[160, 95, 95, 95, 95])
        t_qc.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#F1F5F9")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#1E293B")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]
            )
        )
        story.append(t_qc)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 16: REPAIR IMPACT SUMMARY
        # ------------------------------------------------------------------
        story.append(Paragraph("16. Repair Impact Summary", self.styles["SectionHeading"]))
        imp = report.repair_impact
        impact_data = [
            [
                Paragraph("Dimension / Category", self.styles["TableCellHeader"]),
                Paragraph("Before", self.styles["TableCellHeader"]),
                Paragraph("After", self.styles["TableCellHeader"]),
                Paragraph("Net Change", self.styles["TableCellHeader"]),
            ],
            [
                Paragraph("Row Count", self.styles["TableCellBold"]),
                Paragraph(f"{imp.rows_before:,}", self.styles["TableCell"]),
                Paragraph(f"{imp.rows_after:,}", self.styles["TableCell"]),
                Paragraph(f"{imp.rows_delta:+,}", self.styles["TableCellBold"]),
            ],
            [
                Paragraph("Column Count", self.styles["TableCellBold"]),
                Paragraph(f"{imp.columns_before}", self.styles["TableCell"]),
                Paragraph(f"{imp.columns_after}", self.styles["TableCell"]),
                Paragraph(f"{imp.columns_delta:+}", self.styles["TableCellBold"]),
            ],
            [
                Paragraph("Missing Cells Remediated", self.styles["TableCellBold"]),
                Paragraph("—", self.styles["TableCell"]),
                Paragraph("0", self.styles["TableCell"]),
                Paragraph(f"{imp.missing_cells_reduced:,} cells filled/dropped", self.styles["TableCell"]),
            ],
            [
                Paragraph("Duplicate Rows Purged", self.styles["TableCellBold"]),
                Paragraph("—", self.styles["TableCell"]),
                Paragraph("0", self.styles["TableCell"]),
                Paragraph(f"{imp.duplicates_purged:,} rows removed", self.styles["TableCell"]),
            ],
            [
                Paragraph("Encodings Generated", self.styles["TableCellBold"]),
                Paragraph("0", self.styles["TableCell"]),
                Paragraph(f"{imp.encodings_performed}", self.styles["TableCell"]),
                Paragraph(f"+{imp.encodings_performed} tensor features", self.styles["TableCell"]),
            ],
            [
                Paragraph("Overall Impact Verdict", self.styles["TableCellBold"]),
                Paragraph("—", self.styles["TableCell"]),
                Paragraph("—", self.styles["TableCell"]),
                Paragraph(f"<b>{imp.overall_impact_verdict}</b>", self.styles["TableCellBold"]),
            ],
        ]
        t_imp = Table(impact_data, colWidths=[180, 110, 110, 140])
        t_imp.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0F172A")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]
            )
        )
        story.append(t_imp)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 17: RISK & EXCEPTION SUMMARY
        # ------------------------------------------------------------------
        story.append(Paragraph("17. Risk & Exception Summary", self.styles["SectionHeading"]))
        story.append(
            Paragraph(
                f"Consolidated risks: {len(report.risk_and_exceptions.blocking_items)} blocking, "
                f"{len(report.risk_and_exceptions.warning_items)} warnings, "
                f"{len(report.risk_and_exceptions.informational_items)} informational.",
                self.styles["BodyDark"],
            )
        )
        risk_table_data = [
            [
                Paragraph("Category", self.styles["TableCellHeader"]),
                Paragraph("Origin / Source", self.styles["TableCellHeader"]),
                Paragraph("Risk Description & Context", self.styles["TableCellHeader"]),
            ]
        ]
        for b in report.risk_and_exceptions.blocking_items:
            risk_table_data.append(
                [
                    Paragraph("<b>BLOCKING</b>", self.styles["TableCellBold"]),
                    Paragraph(b.source, self.styles["TableCell"]),
                    Paragraph(b.description, self.styles["TableCell"]),
                ]
            )
        for w in report.risk_and_exceptions.warning_items[:10]:
            risk_table_data.append(
                [
                    Paragraph("WARNING", self.styles["TableCell"]),
                    Paragraph(w.source, self.styles["TableCell"]),
                    Paragraph(w.description, self.styles["TableCell"]),
                ]
            )
        for inf in report.risk_and_exceptions.informational_items:
            risk_table_data.append(
                [
                    Paragraph("INFORMATIONAL", self.styles["TableCell"]),
                    Paragraph(inf.source, self.styles["TableCell"]),
                    Paragraph(inf.description, self.styles["TableCell"]),
                ]
            )
        t_risk = Table(risk_table_data, colWidths=[90, 110, 340])
        t_risk.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#1E293B")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]
            )
        )
        story.append(t_risk)
        story.append(Spacer(1, 10))

        # ------------------------------------------------------------------
        # SECTION 18: IMMUTABILITY & CRYPTOGRAPHIC AUDIT
        # ------------------------------------------------------------------
        story.append(Paragraph("18. Immutability & Cryptographic Audit", self.styles["SectionHeading"]))
        story.append(
            Paragraph(
                f"Cryptographic verification of storage snapshots on disk. All snapshots confirmed immutable: "
                f"<b>{'TRUE (PASSED)' if report.cryptographic_audit.all_snapshots_immutable else 'FAILED'}</b>.",
                self.styles["BodyDark"],
            )
        )
        crypto_table_data = [
            [
                Paragraph("Snapshot Tag", self.styles["TableCellHeader"]),
                Paragraph("Version ID", self.styles["TableCellHeader"]),
                Paragraph("SHA-256 Fingerprint", self.styles["TableCellHeader"]),
                Paragraph("File Status", self.styles["TableCellHeader"]),
                Paragraph("Immutability", self.styles["TableCellHeader"]),
            ]
        ]
        for sn in report.cryptographic_audit.snapshots:
            crypto_table_data.append(
                [
                    Paragraph(f"<b>{sn.version_tag}</b>", self.styles["TableCellBold"]),
                    Paragraph(sn.version_id[:8], self.styles["TableCell"]),
                    Paragraph(f"<font name='Courier'>{sn.sha256_hash}</font>", self.styles["TableCell"]),
                    Paragraph("Present on Disk" if sn.file_exists else "Missing", self.styles["TableCell"]),
                    Paragraph("VERIFIED (PASS)" if sn.is_immutable else "TAMPER DETECTED", self.styles["TableCellBold"]),
                ]
            )
        t_cr = Table(crypto_table_data, colWidths=[75, 75, 230, 80, 80])
        t_cr.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                    ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0F172A")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]
            )
        )
        story.append(t_cr)
        story.append(Spacer(1, 14))

        # ------------------------------------------------------------------
        # SECTION 19: DOWNSTREAM ML EVALUATION & COMPARATIVE BENCHMARKING
        # ------------------------------------------------------------------
        if report.downstream_ml_evaluation:
            ml_comp = report.downstream_ml_evaluation
            if isinstance(ml_comp, dict):
                try:
                    ml_comp = ComparativeEvaluationResult.model_validate(ml_comp)
                except Exception as e:
                    logger.warning(f"Could not parse downstream_ml_evaluation dict for PDF: {e}")
                    ml_comp = None
            if ml_comp:
                story.append(Paragraph("19. Downstream Machine Learning Evaluation & Benchmarking", self.styles["SectionHeading"]))
                story.append(
                    Paragraph(
                        f"<b>Empirical Evaluation Conclusion:</b> <b>{ml_comp.overall_conclusion}</b><br/>"
                        f"<i>{ml_comp.conclusion_narrative}</i>",
                        self.styles["BodyDark"],
                    )
                )
                ml_table_data = [
                    [
                        Paragraph("Metric", self.styles["TableCellHeader"]),
                        Paragraph(f"Raw ({ml_comp.raw_result.dataset_version}) Mean ± Std", self.styles["TableCellHeader"]),
                        Paragraph(f"Trusted ({ml_comp.final_result.dataset_version}) Mean ± Std", self.styles["TableCellHeader"]),
                        Paragraph("Delta", self.styles["TableCellHeader"]),
                        Paragraph("Improvement %", self.styles["TableCellHeader"]),
                        Paragraph("Winner", self.styles["TableCellHeader"]),
                    ]
                ]
                for m_name, raw_mean in ml_comp.raw_result.mean_metrics.items():
                    raw_std = ml_comp.raw_result.std_metrics.get(m_name, 0.0)
                    fin_mean = ml_comp.final_result.mean_metrics.get(m_name, 0.0)
                    fin_std = ml_comp.final_result.std_metrics.get(m_name, 0.0)
                    diff = ml_comp.metric_differences.get(m_name, 0.0)
                    pct = ml_comp.improvement_percentages.get(m_name, 0.0)
                    winner = ml_comp.winner_by_metric.get(m_name, "TIE")

                    ml_table_data.append(
                        [
                            Paragraph(f"<b>{m_name}</b>", self.styles["TableCellBold"]),
                            Paragraph(f"{raw_mean:.4f} ± {raw_std:.4f}", self.styles["TableCell"]),
                            Paragraph(f"{fin_mean:.4f} ± {fin_std:.4f}", self.styles["TableCellBold"]),
                            Paragraph(f"{'+' if diff > 0 else ''}{diff:.4f}", self.styles["TableCell"]),
                            Paragraph(f"{'+' if pct > 0 else ''}{pct:.1f}%", self.styles["TableCell"]),
                            Paragraph(f"<b>{winner}</b>", self.styles["TableCellBold"]),
                        ]
                    )
                t_ml = Table(ml_table_data, colWidths=[90, 110, 110, 75, 75, 80])
                t_ml.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#0F172A")),
                            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                        ]
                    )
                )
                story.append(t_ml)
                story.append(Spacer(1, 14))

        # ------------------------------------------------------------------
        # TECHNICAL APPENDIX & SIGN-OFF
        # ------------------------------------------------------------------
        story.append(
            Paragraph(
                "<b>Technical Appendix & Document Integrity:</b><br/>"
                f"Report JSON Hash: <font name='Courier'>{report.report_sha256 or 'N/A'}</font><br/>"
                f"Execution Identifier: <font name='Courier'>{report.execution_id}</font><br/>"
                "Framework Version: SYNTERA v0.1.0 | Academic Multi-Agent Engineering Core.",
                self.styles["CalloutText"],
            )
        )

        # Build document with NumberedCanvas
        doc.build(story, canvasmaker=NumberedCanvas)

        # Compute SHA-256 of the generated PDF file
        sha256_hash = hashlib.sha256()
        with open(pdf_path, "rb") as f:
            for byte_block in iter(lambda: f.read(65536), b""):
                sha256_hash.update(byte_block)
        pdf_sha256 = sha256_hash.hexdigest()

        # Update database record if db session provided
        if db:
            rec = db.query(AuditReportModel).filter(AuditReportModel.id == report.report_id).first()
            if rec:
                rec.pdf_path = str(pdf_path)
                rec.report_sha256 = pdf_sha256
                db.commit()

            lineage_service.record_event(
                dataset_id=report.dataset_id,
                event_type=LineageEventType.PDF_REPORT_GENERATED,
                agent_name="PDFReportGenerator",
                operation="GENERATE_PDF_REPORT",
                source_version_id=report.dataset_overview.latest_version,
                resulting_version_id=report.final_certification.vfinal_id,
                execution_id=report.execution_id,
                parameters={"pdf_path": str(pdf_path)},
                metadata={
                    "pdf_sha256": pdf_sha256,
                    "pages_generated": "dynamic",
                    "file_size_bytes": pdf_path.stat().st_size,
                },
                db_session=db,
            )

        logger.info(f"PDF generated successfully at {pdf_path} (SHA-256: {pdf_sha256[:12]})")
        return pdf_path, pdf_sha256


pdf_report_generator = PDFReportGenerator()
