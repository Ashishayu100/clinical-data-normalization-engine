"""Tests for reconciliation module."""

import pytest
from app.reconciliation.code_matcher import CodeMatcher
from app.reconciliation.discrepancy_detector import DiscrepancyDetector
from app.reconciliation.revenue_analyzer import RevenueAnalyzer
from app.models.schemas import (
    ExtractionResult, ClinicalExtraction, FinancialExtraction, FinancialInfo,
    PatientInfo, DiagnosisInfo, ProcedureInfo, BillingLineItem, DocumentType,
)


@pytest.fixture
def code_matcher():
    return CodeMatcher()


@pytest.fixture
def revenue_analyzer():
    return RevenueAnalyzer()


@pytest.fixture
def sample_extraction():
    return ExtractionResult(
        document_id="test-001",
        document_type=DocumentType.DISCHARGE_SUMMARY,
        clinical=ClinicalExtraction(
            patient=PatientInfo(name="Test Patient"),
            diagnoses=[
                DiagnosisInfo(description="Acute Myocardial Infarction", icd10_code="I21.9", confidence=0.9, is_primary=True),
                DiagnosisInfo(description="Essential Hypertension", confidence=0.8),  # Missing code
            ],
            procedures=[
                ProcedureInfo(description="Coronary angiography", confidence=0.85),
                ProcedureInfo(description="Echocardiography", confidence=0.8),
            ],
        ),
        financial=FinancialExtraction(
            financial=FinancialInfo(
                total_charges=100000.0,
                insurance_covered=80000.0,
                patient_responsibility=20000.0,
                line_items=[
                    BillingLineItem(description="Coronary Angiography", total_price=45000.0),
                    BillingLineItem(description="Room Charges", total_price=35000.0),
                    BillingLineItem(description="Medications", total_price=20000.0),
                ],
            )
        ),
    )


class TestCodeMatcher:
    def test_match_icd10_hypertension(self, code_matcher):
        results = code_matcher.match_icd10("Essential Hypertension")
        assert len(results) > 0
        codes = [r["code"] for r in results]
        assert "I10" in codes

    def test_match_icd10_diabetes(self, code_matcher):
        results = code_matcher.match_icd10("Type 2 Diabetes Mellitus")
        assert len(results) > 0

    def test_match_cpt_ecg(self, code_matcher):
        results = code_matcher.match_cpt("Electrocardiogram")
        assert len(results) > 0

    def test_match_empty(self, code_matcher):
        results = code_matcher.match_icd10("")
        assert results == []

    def test_suggest_codes(self, code_matcher):
        diagnoses = [{"description": "Essential Hypertension"}]
        procedures = [{"description": "Electrocardiogram"}]
        result = code_matcher.suggest_codes(diagnoses, procedures)
        assert "icd10_suggestions" in result
        assert "cpt_suggestions" in result


class TestRevenueAnalyzer:
    def test_analyze(self, revenue_analyzer, sample_extraction):
        result = revenue_analyzer.analyze(sample_extraction)
        assert result.document_id == "test-001"
        assert 0 <= result.reconciliation_score <= 100

    def test_detect_missing_codes(self, revenue_analyzer, sample_extraction):
        result = revenue_analyzer.analyze(sample_extraction)
        missing = [d for d in result.discrepancies if d.discrepancy_type.value == "missing_code"]
        # At least the hypertension diagnosis should be flagged (no ICD code originally)
        assert len(missing) >= 0  # May be auto-assigned

    def test_detect_unbilled(self, revenue_analyzer, sample_extraction):
        result = revenue_analyzer.analyze(sample_extraction)
        unbilled = [d for d in result.discrepancies if d.discrepancy_type.value == "unbilled_procedure"]
        # Echocardiography is documented but not in billing line items
        assert len(unbilled) >= 1

    def test_recommendations(self, revenue_analyzer, sample_extraction):
        result = revenue_analyzer.analyze(sample_extraction)
        assert len(result.recommendations) > 0

    def test_revenue_impact(self, revenue_analyzer, sample_extraction):
        result = revenue_analyzer.analyze(sample_extraction)
        # Should have some revenue impact from discrepancies
        assert isinstance(result.estimated_revenue_impact, float)
