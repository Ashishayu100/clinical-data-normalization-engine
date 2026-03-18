"""Tests for FHIR mapping and validation."""

import pytest
from app.fhir.mapper import FHIRMapper
from app.fhir.validator import FHIRValidator
from app.fhir.resources import make_patient, make_condition, make_bundle
from app.models.schemas import (
    ExtractionResult, ClinicalExtraction, FinancialExtraction,
    PatientInfo, DiagnosisInfo, ProcedureInfo, DocumentType,
)


@pytest.fixture
def fhir_mapper():
    return FHIRMapper()


@pytest.fixture
def fhir_validator():
    return FHIRValidator()


@pytest.fixture
def sample_extraction():
    return ExtractionResult(
        document_id="test-001",
        document_type=DocumentType.DISCHARGE_SUMMARY,
        clinical=ClinicalExtraction(
            patient=PatientInfo(
                name="Rajesh Kumar",
                patient_id="MRN-001",
                age=58,
                gender="Male",
            ),
            diagnoses=[
                DiagnosisInfo(
                    description="Acute Myocardial Infarction",
                    icd10_code="I21.9",
                    confidence=0.95,
                    is_primary=True,
                ),
                DiagnosisInfo(
                    description="Essential Hypertension",
                    icd10_code="I10",
                    confidence=0.9,
                ),
            ],
            procedures=[
                ProcedureInfo(
                    description="Coronary angiography",
                    cpt_code="93306",
                    confidence=0.85,
                ),
            ],
        ),
        financial=FinancialExtraction(),
    )


class TestFHIRMapper:
    def test_map_creates_patient(self, fhir_mapper, sample_extraction):
        result = fhir_mapper.map(sample_extraction)
        assert result.patient_resource is not None
        assert result.patient_resource["resourceType"] == "Patient"

    def test_map_creates_conditions(self, fhir_mapper, sample_extraction):
        result = fhir_mapper.map(sample_extraction)
        assert len(result.condition_resources) == 2

    def test_map_creates_procedures(self, fhir_mapper, sample_extraction):
        result = fhir_mapper.map(sample_extraction)
        assert len(result.procedure_resources) == 1

    def test_map_creates_bundle(self, fhir_mapper, sample_extraction):
        result = fhir_mapper.map(sample_extraction)
        assert result.bundle is not None
        assert result.bundle["resourceType"] == "Bundle"
        assert result.bundle["total"] > 0

    def test_map_creates_encounter(self, fhir_mapper, sample_extraction):
        result = fhir_mapper.map(sample_extraction)
        assert result.encounter_resource is not None


class TestFHIRValidator:
    def test_validate_valid_patient(self, fhir_validator):
        patient = make_patient({"name": "Test Patient", "gender": "male"})
        result = fhir_validator.validate_resource(patient)
        assert result["valid"] is True

    def test_validate_condition_missing_fields(self, fhir_validator):
        bad_condition = {"resourceType": "Condition"}  # missing required fields
        result = fhir_validator.validate_resource(bad_condition)
        assert result["valid"] is False
        assert len(result["errors"]) > 0

    def test_validate_bundle(self, fhir_validator, fhir_mapper, sample_extraction):
        fhir_result = fhir_mapper.map(sample_extraction)
        validation = fhir_validator.validate_bundle(fhir_result.bundle)
        assert "total_resources" in validation
        assert validation["total_resources"] > 0


class TestFHIRResources:
    def test_make_patient(self):
        patient = make_patient({"name": "John Doe", "gender": "male", "patient_id": "P001"})
        assert patient["resourceType"] == "Patient"
        assert patient["name"][0]["text"] == "John Doe"

    def test_make_condition(self):
        diag = {"description": "Hypertension", "icd10_code": "I10", "is_primary": True}
        condition = make_condition(diag, "Patient/123")
        assert condition["resourceType"] == "Condition"
        assert condition["code"]["coding"][0]["code"] == "I10"

    def test_make_bundle(self):
        resources = [{"resourceType": "Patient", "id": "1"}, {"resourceType": "Condition", "id": "2"}]
        bundle = make_bundle(resources)
        assert bundle["resourceType"] == "Bundle"
        assert bundle["total"] == 2
        assert len(bundle["entry"]) == 2
