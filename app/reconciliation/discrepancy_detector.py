"""Discrepancy detection between clinical and billing data."""

from __future__ import annotations
from loguru import logger
from app.models.schemas import (
    ExtractionResult, Discrepancy, DiscrepancyType,
)

try:
    from rapidfuzz import fuzz
except ImportError:
    fuzz = None


class DiscrepancyDetector:
    """Detects discrepancies between clinical documentation and billing."""

    def detect(self, extraction: ExtractionResult) -> list[Discrepancy]:
        """Identify all discrepancies in the extraction."""
        discrepancies = []

        discrepancies.extend(self._check_missing_codes(extraction))
        discrepancies.extend(self._check_unbilled_procedures(extraction))
        discrepancies.extend(self._check_code_mismatches(extraction))
        discrepancies.extend(self._check_duplicate_charges(extraction))
        discrepancies.extend(self._check_documentation_gaps(extraction))

        return discrepancies

    def _check_missing_codes(self, extraction: ExtractionResult) -> list[Discrepancy]:
        """Check for diagnoses/procedures without proper billing codes."""
        results = []

        for diag in extraction.clinical.diagnoses:
            if not diag.icd10_code:
                results.append(Discrepancy(
                    discrepancy_type=DiscrepancyType.MISSING_CODE,
                    severity="high",
                    description=f"Diagnosis '{diag.description}' has no ICD-10 code assigned",
                    clinical_item=diag.description,
                    suggested_action="Assign appropriate ICD-10 code to ensure proper reimbursement",
                    revenue_impact=500.0,  # Estimated impact
                ))

        for proc in extraction.clinical.procedures:
            if not proc.cpt_code:
                results.append(Discrepancy(
                    discrepancy_type=DiscrepancyType.MISSING_CODE,
                    severity="high",
                    description=f"Procedure '{proc.description}' has no CPT code assigned",
                    clinical_item=proc.description,
                    suggested_action="Assign appropriate CPT code for billing",
                    revenue_impact=1000.0,
                ))

        return results

    def _check_unbilled_procedures(self, extraction: ExtractionResult) -> list[Discrepancy]:
        """Check for documented procedures not reflected in billing."""
        results = []
        billed_items = extraction.financial.financial.line_items
        billed_descriptions = [item.description.lower() for item in billed_items]

        for proc in extraction.clinical.procedures:
            proc_lower = proc.description.lower()
            is_billed = False

            for billed_desc in billed_descriptions:
                if fuzz:
                    score = fuzz.partial_ratio(proc_lower, billed_desc)
                    if score > 70:
                        is_billed = True
                        break
                else:
                    if proc_lower in billed_desc or billed_desc in proc_lower:
                        is_billed = True
                        break

            if not is_billed and proc.description:
                results.append(Discrepancy(
                    discrepancy_type=DiscrepancyType.UNBILLED_PROCEDURE,
                    severity="critical",
                    description=f"Procedure '{proc.description}' documented clinically but not found in billing",
                    clinical_item=proc.description,
                    suggested_action="Add procedure to bill with appropriate CPT code",
                    revenue_impact=2000.0,
                ))

        return results

    def _check_code_mismatches(self, extraction: ExtractionResult) -> list[Discrepancy]:
        """Check for mismatches between clinical documentation and billed codes."""
        results = []
        billed_items = extraction.financial.financial.line_items

        for item in billed_items:
            if item.code:
                # Check if billed code corresponds to any documented diagnosis/procedure
                code_found = False
                for diag in extraction.clinical.diagnoses:
                    if diag.icd10_code == item.code:
                        code_found = True
                        break
                for proc in extraction.clinical.procedures:
                    if proc.cpt_code == item.code:
                        code_found = True
                        break

                if not code_found and item.description:
                    results.append(Discrepancy(
                        discrepancy_type=DiscrepancyType.CODE_MISMATCH,
                        severity="medium",
                        description=f"Billed code '{item.code}' for '{item.description}' not found in clinical documentation",
                        billing_item=f"{item.code}: {item.description}",
                        suggested_action="Verify code matches clinical documentation or add supporting documentation",
                        revenue_impact=-500.0,
                    ))

        return results

    def _check_duplicate_charges(self, extraction: ExtractionResult) -> list[Discrepancy]:
        """Check for duplicate billing line items."""
        results = []
        items = extraction.financial.financial.line_items
        seen = {}

        for item in items:
            key = (item.description.lower().strip(), item.total_price)
            if key in seen:
                results.append(Discrepancy(
                    discrepancy_type=DiscrepancyType.DUPLICATE_CHARGE,
                    severity="high",
                    description=f"Possible duplicate charge: '{item.description}' at {item.total_price}",
                    billing_item=item.description,
                    suggested_action="Review and remove duplicate charge if confirmed",
                    revenue_impact=-(item.total_price or 0),
                ))
            else:
                seen[key] = True

        return results

    def _check_documentation_gaps(self, extraction: ExtractionResult) -> list[Discrepancy]:
        """Check for billing items without supporting clinical documentation."""
        results = []

        # Check if high-value items have supporting clinical data
        for item in extraction.financial.financial.line_items:
            if item.total_price and item.total_price > 5000:
                has_support = False
                desc_lower = item.description.lower()

                for proc in extraction.clinical.procedures:
                    if fuzz:
                        if fuzz.partial_ratio(desc_lower, proc.description.lower()) > 60:
                            has_support = True
                            break
                    elif proc.description.lower() in desc_lower:
                        has_support = True
                        break

                if not has_support:
                    results.append(Discrepancy(
                        discrepancy_type=DiscrepancyType.MISSING_DOCUMENTATION,
                        severity="high",
                        description=f"High-value item '{item.description}' ({item.total_price}) lacks supporting clinical documentation",
                        billing_item=item.description,
                        suggested_action="Add clinical documentation to support this charge",
                        revenue_impact=0,
                    ))

        return results
