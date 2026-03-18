"""Demo script — runs the full pipeline on all sample documents and prints results."""

import json
import time
from pathlib import Path
from datetime import datetime

from app.ingestion.document_classifier import DocumentClassifier
from app.extraction.clinical_extractor import ClinicalExtractor
from app.extraction.financial_extractor import FinancialExtractor
from app.extraction.nlp_pipeline import NLPPipeline
from app.fhir.mapper import FHIRMapper
from app.fhir.validator import FHIRValidator
from app.reconciliation.revenue_analyzer import RevenueAnalyzer
from app.models.schemas import ExtractionResult

DEMO_DIR = Path(__file__).parent / "samples"
OUTPUT_DIR = Path(__file__).parent / "expected_outputs"


def main():
    print("=" * 70)
    print("  Clinical & Administrative Data Normalization Engine — Demo")
    print("=" * 70)

    nlp = NLPPipeline()
    classifier = DocumentClassifier()
    clinical_ext = ClinicalExtractor(nlp)
    financial_ext = FinancialExtractor()
    fhir_mapper = FHIRMapper()
    fhir_validator = FHIRValidator()
    revenue_analyzer = RevenueAnalyzer()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for sample_file in sorted(DEMO_DIR.glob("*.txt")):
        print(f"\n{'─' * 70}")
        print(f"  Processing: {sample_file.name}")
        print(f"{'─' * 70}")

        text = sample_file.read_text(encoding="utf-8")
        start = time.time()

        # Classify
        doc_type, confidence = classifier.classify(text)
        print(f"  Document Type: {doc_type.value} ({confidence:.0%} confidence)")

        # Extract
        clinical = clinical_ext.extract(text)
        financial = financial_ext.extract(text)
        doc_id = sample_file.stem

        extraction = ExtractionResult(
            document_id=doc_id,
            document_type=doc_type,
            clinical=clinical,
            financial=financial,
            extraction_timestamp=datetime.now().isoformat(),
        )

        print(f"  Diagnoses:    {len(clinical.diagnoses)}")
        print(f"  Procedures:   {len(clinical.procedures)}")
        print(f"  Medications:  {len(clinical.medications)}")
        print(f"  Lab Results:  {len(clinical.lab_results)}")

        # FHIR
        fhir_result = fhir_mapper.map(extraction)
        validation = fhir_validator.validate_bundle(fhir_result.bundle)
        resource_count = fhir_result.bundle["total"] if fhir_result.bundle else 0
        print(f"  FHIR Resources: {resource_count} (Valid: {validation.get('valid', False)})")

        # Reconciliation
        reconciliation = revenue_analyzer.analyze(extraction)
        print(f"  Recon Score:  {reconciliation.reconciliation_score:.0f}/100")
        print(f"  Discrepancies: {reconciliation.total_discrepancies}")
        print(f"  Revenue Impact: ₹{reconciliation.estimated_revenue_impact:,.0f}")

        elapsed = time.time() - start
        print(f"  Time: {elapsed:.2f}s")

        # Save expected outputs
        output = {
            "document_id": doc_id,
            "document_type": doc_type.value,
            "extraction_summary": {
                "diagnoses": len(clinical.diagnoses),
                "procedures": len(clinical.procedures),
                "medications": len(clinical.medications),
                "lab_results": len(clinical.lab_results),
            },
            "fhir_resources": resource_count,
            "fhir_valid": validation.get("valid", False),
            "reconciliation_score": reconciliation.reconciliation_score,
            "discrepancies": reconciliation.total_discrepancies,
            "revenue_impact": reconciliation.estimated_revenue_impact,
            "processing_time": round(elapsed, 3),
        }

        output_file = OUTPUT_DIR / f"{doc_id}_output.json"
        output_file.write_text(json.dumps(output, indent=2))

    print(f"\n{'=' * 70}")
    print(f"  Demo complete. Outputs saved to {OUTPUT_DIR}/")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    main()
