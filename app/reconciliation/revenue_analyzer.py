"""Revenue analysis and reconciliation scoring."""

from __future__ import annotations
from app.models.schemas import (
    ExtractionResult, ReconciliationResult, Discrepancy, DiscrepancyType,
)
from app.reconciliation.code_matcher import CodeMatcher
from app.reconciliation.discrepancy_detector import DiscrepancyDetector


class RevenueAnalyzer:
    """Comprehensive revenue reconciliation analysis."""

    def __init__(self):
        self.code_matcher = CodeMatcher()
        self.discrepancy_detector = DiscrepancyDetector()

    def analyze(self, extraction: ExtractionResult) -> ReconciliationResult:
        """Run full reconciliation analysis."""
        # Step 1: Suggest missing codes
        diagnoses_dicts = [d.model_dump() for d in extraction.clinical.diagnoses]
        procedures_dicts = [p.model_dump() for p in extraction.clinical.procedures]
        code_suggestions = self.code_matcher.suggest_codes(diagnoses_dicts, procedures_dicts)

        # Update extraction with suggested codes
        for i, diag in enumerate(extraction.clinical.diagnoses):
            if i < len(diagnoses_dicts) and diagnoses_dicts[i].get("icd10_code"):
                diag.icd10_code = diagnoses_dicts[i]["icd10_code"]
                diag.icd10_description = diagnoses_dicts[i].get("icd10_description")

        for i, proc in enumerate(extraction.clinical.procedures):
            if i < len(procedures_dicts) and procedures_dicts[i].get("cpt_code"):
                proc.cpt_code = procedures_dicts[i]["cpt_code"]
                proc.cpt_description = procedures_dicts[i].get("cpt_description")

        # Step 2: Detect discrepancies
        discrepancies = self.discrepancy_detector.detect(extraction)

        # Step 3: Calculate revenue impact
        total_impact = sum(d.revenue_impact or 0 for d in discrepancies)

        # Step 4: Calculate reconciliation score
        score = self._calculate_score(extraction, discrepancies)

        # Step 5: Generate recommendations
        recommendations = self._generate_recommendations(extraction, discrepancies, code_suggestions)

        return ReconciliationResult(
            document_id=extraction.document_id,
            total_discrepancies=len(discrepancies),
            discrepancies=discrepancies,
            estimated_revenue_impact=round(total_impact, 2),
            reconciliation_score=round(score, 1),
            recommendations=recommendations,
        )

    def _calculate_score(self, extraction: ExtractionResult, discrepancies: list[Discrepancy]) -> float:
        """Calculate reconciliation score (0-100). Higher = better alignment."""
        score = 100.0

        # Deductions based on discrepancy severity
        severity_weights = {
            "critical": 15.0,
            "high": 10.0,
            "medium": 5.0,
            "low": 2.0,
        }
        for d in discrepancies:
            score -= severity_weights.get(d.severity, 5.0)

        # Bonus for having codes assigned
        coded_diagnoses = sum(1 for d in extraction.clinical.diagnoses if d.icd10_code)
        total_diagnoses = len(extraction.clinical.diagnoses)
        if total_diagnoses > 0:
            code_coverage = coded_diagnoses / total_diagnoses
            score += code_coverage * 10  # Up to 10 point bonus

        coded_procedures = sum(1 for p in extraction.clinical.procedures if p.cpt_code)
        total_procedures = len(extraction.clinical.procedures)
        if total_procedures > 0:
            proc_coverage = coded_procedures / total_procedures
            score += proc_coverage * 10

        return max(0.0, min(100.0, score))

    def _generate_recommendations(
        self,
        extraction: ExtractionResult,
        discrepancies: list[Discrepancy],
        code_suggestions: dict,
    ) -> list[str]:
        """Generate actionable recommendations."""
        recommendations = []

        # Count discrepancy types
        type_counts = {}
        for d in discrepancies:
            type_counts[d.discrepancy_type] = type_counts.get(d.discrepancy_type, 0) + 1

        if type_counts.get(DiscrepancyType.MISSING_CODE, 0) > 0:
            count = type_counts[DiscrepancyType.MISSING_CODE]
            recommendations.append(
                f"Assign billing codes to {count} uncodified diagnosis/procedure entries. "
                f"AI-suggested codes are available for review."
            )

        if type_counts.get(DiscrepancyType.UNBILLED_PROCEDURE, 0) > 0:
            count = type_counts[DiscrepancyType.UNBILLED_PROCEDURE]
            recommendations.append(
                f"REVENUE LEAK: {count} documented procedure(s) not reflected in billing. "
                f"Review and add to claims for potential revenue recovery."
            )

        if type_counts.get(DiscrepancyType.DUPLICATE_CHARGE, 0) > 0:
            count = type_counts[DiscrepancyType.DUPLICATE_CHARGE]
            recommendations.append(
                f"COMPLIANCE RISK: {count} potential duplicate charge(s) detected. "
                f"Review and remove to avoid audit flags."
            )

        if type_counts.get(DiscrepancyType.MISSING_DOCUMENTATION, 0) > 0:
            count = type_counts[DiscrepancyType.MISSING_DOCUMENTATION]
            recommendations.append(
                f"AUDIT RISK: {count} high-value billing item(s) lack supporting clinical documentation. "
                f"Ensure documentation supports all billed services."
            )

        if type_counts.get(DiscrepancyType.CODE_MISMATCH, 0) > 0:
            count = type_counts[DiscrepancyType.CODE_MISMATCH]
            recommendations.append(
                f"CODE REVIEW: {count} billed code(s) don't match clinical documentation. "
                f"Verify codes align with documented conditions."
            )

        # Financial summary
        financial = extraction.financial.financial
        if financial.total_charges and financial.insurance_covered:
            coverage_rate = (financial.insurance_covered / financial.total_charges) * 100
            recommendations.append(
                f"Insurance coverage rate: {coverage_rate:.1f}%. "
                f"Review claim submission for any denied items."
            )

        if not recommendations:
            recommendations.append("No significant discrepancies found. Documentation appears well-aligned with billing.")

        return recommendations
