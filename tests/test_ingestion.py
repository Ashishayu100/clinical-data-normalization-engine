"""Tests for the data ingestion module."""

import pytest
from app.ingestion.document_classifier import DocumentClassifier
from app.models.schemas import DocumentType


@pytest.fixture
def classifier():
    return DocumentClassifier()


SAMPLE_DISCHARGE = """
DISCHARGE SUMMARY
Patient Name: John Doe
Date of Admission: 01/01/2024
Date of Discharge: 05/01/2024
Chief Complaint: Chest pain
Diagnosis: Acute Myocardial Infarction
Hospital Course: Patient was managed with antiplatelet therapy.
"""

SAMPLE_LAB = """
LABORATORY REPORT
Specimen: Blood
Hemoglobin: 13.5 g/dl (Reference Range: 12-16)
WBC: 9500 /cumm (4000-11000)
Platelet: 250000 /cumm (150000-400000)
Creatinine: 0.9 mg/dl (0.6-1.2)
Blood Glucose: 110 mg/dl (70-110)
"""

SAMPLE_BILL = """
HOSPITAL BILL
Invoice No: INV-2024-001
Patient Name: Jane Smith
Bill Date: 05/01/2024
Room Charges                    5000.00
Laboratory                      2500.00
Medications                     1800.00
Total Charges: Rs. 9,300.00
Amount Paid: Rs. 7,000.00
Patient Responsibility: Rs. 2,300.00
"""

SAMPLE_CLAIM = """
INSURANCE CLAIM FORM
Claim Number: CLM-2024-5678
Payer: National Insurance Co.
ICD-10 Code: I21.9 - Acute Myocardial Infarction
CPT Code: 93306 - Echocardiography
Pre-authorization: Approved
"""


class TestDocumentClassifier:
    def test_classify_discharge_summary(self, classifier):
        doc_type, confidence = classifier.classify(SAMPLE_DISCHARGE)
        assert doc_type == DocumentType.DISCHARGE_SUMMARY
        assert confidence > 0.3

    def test_classify_lab_report(self, classifier):
        doc_type, confidence = classifier.classify(SAMPLE_LAB)
        assert doc_type == DocumentType.LAB_REPORT
        assert confidence > 0.3

    def test_classify_bill(self, classifier):
        doc_type, confidence = classifier.classify(SAMPLE_BILL)
        assert doc_type == DocumentType.BILL
        assert confidence > 0.3

    def test_classify_claim(self, classifier):
        doc_type, confidence = classifier.classify(SAMPLE_CLAIM)
        assert doc_type == DocumentType.CLAIM
        assert confidence > 0.3

    def test_classify_empty(self, classifier):
        doc_type, confidence = classifier.classify("")
        assert doc_type == DocumentType.UNKNOWN
        assert confidence == 0.0

    def test_classify_with_details(self, classifier):
        result = classifier.classify_with_details(SAMPLE_DISCHARGE)
        assert "predicted_type" in result
        assert "confidence" in result
        assert "all_scores" in result
