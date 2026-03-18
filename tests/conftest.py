"""Shared test fixtures for the Clinical Normalization Engine."""

import pytest
from app.ingestion.document_classifier import DocumentClassifier
from app.extraction.clinical_extractor import ClinicalExtractor
from app.extraction.financial_extractor import FinancialExtractor
from app.extraction.nlp_pipeline import NLPPipeline
from app.fhir.mapper import FHIRMapper
from app.fhir.validator import FHIRValidator
from app.reconciliation.code_matcher import CodeMatcher
from app.reconciliation.revenue_analyzer import RevenueAnalyzer
from app.models.schemas import (
    ExtractionResult, ClinicalExtraction, FinancialExtraction, FinancialInfo,
    PatientInfo, DiagnosisInfo, ProcedureInfo, MedicationInfo, LabResult,
    BillingLineItem, DocumentType,
)


@pytest.fixture(scope="session")
def nlp_pipeline():
    return NLPPipeline()


@pytest.fixture(scope="session")
def classifier():
    return DocumentClassifier()


@pytest.fixture(scope="session")
def clinical_extractor(nlp_pipeline):
    return ClinicalExtractor(nlp_pipeline)


@pytest.fixture(scope="session")
def financial_extractor():
    return FinancialExtractor()


@pytest.fixture(scope="session")
def fhir_mapper():
    return FHIRMapper()


@pytest.fixture(scope="session")
def fhir_validator():
    return FHIRValidator()


@pytest.fixture(scope="session")
def code_matcher():
    return CodeMatcher()


@pytest.fixture(scope="session")
def revenue_analyzer():
    return RevenueAnalyzer()


@pytest.fixture
def sample_discharge_text():
    return """
DISCHARGE SUMMARY
Hospital Name: City General Hospital
Patient Name: Rajesh Kumar
Patient ID: MRN-2024-7845
Age: 58 years    Gender: Male
Date of Admission: 15/01/2024
Date of Discharge: 22/01/2024
Attending Physician: Dr. Priya Sharma

Chief Complaint: Chest pain and shortness of breath

Diagnosis:
1. I21.9 - Acute Myocardial Infarction
2. I10 - Essential Hypertension
3. E11.9 - Type 2 Diabetes Mellitus

Procedures:
1. Coronary angiography
2. PCI with stent placement
3. Echocardiography

Medications:
1. Aspirin 150 mg once daily
2. Metformin 500 mg twice daily
3. Atorvastatin 40 mg once daily

Lab Results:
Hemoglobin: 13.2 g/dl
Creatinine: 1.1 mg/dl
Blood Glucose: 186 mg/dl
SGOT: 42 U/L

Billing Summary:
Total Charges: Rs. 346,200.00
Insurance Covered: Rs. 280,000.00
Patient Responsibility: Rs. 66,200.00
Claim Number: CLM-2024-98765
Bill Date: 22/01/2024
"""


@pytest.fixture
def sample_extraction():
    return ExtractionResult(
        document_id="test-001",
        document_type=DocumentType.DISCHARGE_SUMMARY,
        clinical=ClinicalExtraction(
            patient=PatientInfo(name="Rajesh Kumar", patient_id="MRN-001", age=58, gender="Male"),
            diagnoses=[
                DiagnosisInfo(description="Acute Myocardial Infarction", icd10_code="I21.9", confidence=0.95, is_primary=True),
                DiagnosisInfo(description="Essential Hypertension", icd10_code="I10", confidence=0.9),
                DiagnosisInfo(description="Type 2 Diabetes Mellitus", confidence=0.8),
            ],
            procedures=[
                ProcedureInfo(description="Coronary angiography", cpt_code="93306", confidence=0.85),
                ProcedureInfo(description="Echocardiography", confidence=0.8),
            ],
            medications=[
                MedicationInfo(name="Aspirin", dosage="150 mg", frequency="once daily"),
                MedicationInfo(name="Metformin", dosage="500 mg", frequency="twice daily"),
            ],
            lab_results=[
                LabResult(test_name="Hemoglobin", value="13.2", unit="g/dl"),
                LabResult(test_name="Creatinine", value="1.1", unit="mg/dl"),
            ],
            chief_complaint="Chest pain and shortness of breath",
            admission_date="15/01/2024",
            discharge_date="22/01/2024",
        ),
        financial=FinancialExtraction(
            financial=FinancialInfo(
                total_charges=346200.0,
                insurance_covered=280000.0,
                patient_responsibility=66200.0,
                claim_number="CLM-2024-98765",
                line_items=[
                    BillingLineItem(description="Coronary Angiography", total_price=45000.0),
                    BillingLineItem(description="Room Charges", total_price=35000.0),
                    BillingLineItem(description="Medications", total_price=18200.0),
                ],
            )
        ),
    )
