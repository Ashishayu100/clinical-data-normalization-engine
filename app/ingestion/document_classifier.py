"""Document classification module - identifies document type from content."""

from __future__ import annotations
import re
from app.models.schemas import DocumentType


# Keyword patterns for each document type with weights
CLASSIFICATION_RULES: dict[DocumentType, list[tuple[str, float]]] = {
    DocumentType.DISCHARGE_SUMMARY: [
        (r"discharge\s+summary", 5.0),
        (r"date\s+of\s+admission", 3.0),
        (r"date\s+of\s+discharge", 3.0),
        (r"chief\s+complaint", 2.5),
        (r"history\s+of\s+present\s+illness", 2.5),
        (r"hospital\s+course", 2.0),
        (r"discharge\s+(diagnosis|medications|instructions)", 2.0),
        (r"admitted\s+(to|on|for)", 1.5),
        (r"follow[\s-]?up", 1.0),
    ],
    DocumentType.LAB_REPORT: [
        (r"lab(oratory)?\s+report", 5.0),
        (r"reference\s+range", 3.0),
        (r"specimen", 2.5),
        (r"(hemoglobin|hematocrit|wbc|rbc|platelet)", 2.0),
        (r"(glucose|creatinine|bilirubin|albumin)", 2.0),
        (r"(normal|abnormal|high|low)\s+(range|flag)", 1.5),
        (r"(blood|urine|serum)\s+(test|sample|analysis)", 2.0),
        (r"(mg/dl|mmol/l|g/dl|u/l|meq/l)", 1.5),
    ],
    DocumentType.DIAGNOSTIC_REPORT: [
        (r"diagnostic\s+report", 5.0),
        (r"(x[\s-]?ray|ct\s+scan|mri|ultrasound|ecg|ekg)", 3.0),
        (r"(radiology|imaging)\s+report", 3.5),
        (r"impression", 2.0),
        (r"findings", 2.0),
        (r"(radiologist|pathologist)", 2.0),
        (r"(biopsy|cytology|histopathology)", 2.5),
    ],
    DocumentType.BILL: [
        (r"(hospital|medical)\s+bill", 5.0),
        (r"invoice", 3.5),
        (r"(total\s+)?charges?", 2.0),
        (r"amount\s+(due|payable|paid)", 2.5),
        (r"(payment|billing)\s+(date|details|summary)", 2.0),
        (r"(unit\s+price|quantity|subtotal)", 1.5),
        (r"(insurance|copay|deductible)", 1.5),
        (r"(Rs\.?|INR|\$|USD)\s*[\d,]+", 1.0),
    ],
    DocumentType.CLAIM: [
        (r"(insurance\s+)?claim", 4.0),
        (r"claim\s+(number|id|form)", 3.5),
        (r"(pre[\s-]?authorization|prior\s+auth)", 3.0),
        (r"(payer|insurer|tpa)", 2.5),
        (r"(icd[\s-]?10|cpt|hcpcs)", 2.0),
        (r"(denial|rejection|adjudication)", 2.0),
        (r"(ub[\s-]?04|cms[\s-]?1500|hcfa)", 3.0),
    ],
    DocumentType.PRESCRIPTION: [
        (r"prescription", 5.0),
        (r"(rx|℞)", 3.0),
        (r"(tablet|capsule|syrup|injection|mg|ml)", 2.0),
        (r"(once|twice|thrice)\s+(daily|a\s+day)", 2.0),
        (r"(before|after)\s+(food|meals)", 1.5),
        (r"(sig|dispense|refill)", 2.0),
    ],
}


class DocumentClassifier:
    """Classifies medical documents based on content analysis."""

    def classify(self, text: str) -> tuple[DocumentType, float]:
        """Classify document type from text content.

        Returns (DocumentType, confidence_score).
        """
        if not text or len(text.strip()) < 10:
            return DocumentType.UNKNOWN, 0.0

        text_lower = text.lower()
        scores: dict[DocumentType, float] = {}

        for doc_type, patterns in CLASSIFICATION_RULES.items():
            score = 0.0
            matched_patterns = 0
            for pattern, weight in patterns:
                matches = re.findall(pattern, text_lower)
                if matches:
                    score += weight * min(len(matches), 3)  # Cap repeated matches
                    matched_patterns += 1
            # Bonus for matching multiple distinct patterns
            if matched_patterns >= 3:
                score *= 1.2
            scores[doc_type] = score

        if not scores or max(scores.values()) == 0:
            return DocumentType.UNKNOWN, 0.0

        best_type = max(scores, key=scores.get)
        max_score = scores[best_type]

        # Normalize confidence to 0-1 range
        confidence = min(max_score / 20.0, 1.0)

        return best_type, round(confidence, 3)

    def classify_with_details(self, text: str) -> dict:
        """Classify with full score breakdown."""
        doc_type, confidence = self.classify(text)
        text_lower = text.lower()

        all_scores = {}
        for dt, patterns in CLASSIFICATION_RULES.items():
            score = 0.0
            for pattern, weight in patterns:
                if re.search(pattern, text_lower):
                    score += weight
            all_scores[dt.value] = round(score, 2)

        return {
            "predicted_type": doc_type,
            "confidence": confidence,
            "all_scores": all_scores,
        }
