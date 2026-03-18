"""Tests for clinical and financial extraction modules."""

import pytest
from app.extraction.clinical_extractor import ClinicalExtractor
from app.extraction.financial_extractor import FinancialExtractor
from app.extraction.nlp_pipeline import NLPPipeline


@pytest.fixture
def clinical_extractor():
    nlp = NLPPipeline()
    return ClinicalExtractor(nlp)


@pytest.fixture
def financial_extractor():
    return FinancialExtractor()


SAMPLE_TEXT = """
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

Medications:
1. Aspirin 150 mg once daily
2. Metformin 500 mg twice daily

Lab Results:
Hemoglobin: 13.2 g/dl
Creatinine: 1.1 mg/dl
Blood Glucose: 186 mg/dl

Billing Summary:
Total Charges: Rs. 346,200.00
Insurance Covered: Rs. 280,000.00
Patient Responsibility: Rs. 66,200.00
Claim Number: CLM-2024-98765
Bill Date: 22/01/2024
"""


class TestClinicalExtractor:
    def test_extract_patient(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert result.patient.name is not None
        assert "Rajesh" in result.patient.name or "Kumar" in result.patient.name

    def test_extract_patient_id(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert result.patient.patient_id is not None

    def test_extract_age(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert result.patient.age == 58

    def test_extract_gender(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert result.patient.gender == "Male"

    def test_extract_diagnoses(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert len(result.diagnoses) >= 2
        codes = [d.icd10_code for d in result.diagnoses if d.icd10_code]
        assert "I21.9" in codes or "I10" in codes

    def test_extract_procedures(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert len(result.procedures) >= 1

    def test_extract_medications(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert len(result.medications) >= 1

    def test_extract_lab_results(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert len(result.lab_results) >= 1
        test_names = [r.test_name for r in result.lab_results]
        assert "Hemoglobin" in test_names or "Creatinine" in test_names

    def test_extract_chief_complaint(self, clinical_extractor):
        result = clinical_extractor.extract(SAMPLE_TEXT)
        assert result.chief_complaint is not None

    def test_empty_text(self, clinical_extractor):
        result = clinical_extractor.extract("")
        assert len(result.diagnoses) == 0


class TestFinancialExtractor:
    def test_extract_total_charges(self, financial_extractor):
        result = financial_extractor.extract(SAMPLE_TEXT)
        assert result.financial.total_charges == 346200.0

    def test_extract_insurance(self, financial_extractor):
        result = financial_extractor.extract(SAMPLE_TEXT)
        assert result.financial.insurance_covered == 280000.0

    def test_extract_patient_responsibility(self, financial_extractor):
        result = financial_extractor.extract(SAMPLE_TEXT)
        assert result.financial.patient_responsibility == 66200.0

    def test_extract_claim_number(self, financial_extractor):
        result = financial_extractor.extract(SAMPLE_TEXT)
        assert result.financial.claim_number is not None

    def test_empty_text(self, financial_extractor):
        result = financial_extractor.extract("")
        assert result.financial.total_charges is None
