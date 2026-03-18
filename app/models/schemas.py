"""Pydantic schemas for the Clinical Data Normalization Engine."""

from __future__ import annotations
from pydantic import BaseModel, Field
from enum import Enum
from datetime import date, datetime
from typing import Optional


class DocumentType(str, Enum):
    DISCHARGE_SUMMARY = "discharge_summary"
    LAB_REPORT = "lab_report"
    DIAGNOSTIC_REPORT = "diagnostic_report"
    BILL = "bill"
    CLAIM = "claim"
    PRESCRIPTION = "prescription"
    UNKNOWN = "unknown"


class UploadResponse(BaseModel):
    document_id: str
    filename: str
    document_type: DocumentType
    pages: int
    status: str = "processed"


class PatientInfo(BaseModel):
    name: Optional[str] = None
    patient_id: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    date_of_birth: Optional[str] = None
    address: Optional[str] = None
    phone: Optional[str] = None
    insurance_id: Optional[str] = None


class DiagnosisInfo(BaseModel):
    description: str
    icd10_code: Optional[str] = None
    icd10_description: Optional[str] = None
    confidence: float = 0.0
    is_primary: bool = False


class ProcedureInfo(BaseModel):
    description: str
    cpt_code: Optional[str] = None
    cpt_description: Optional[str] = None
    date_performed: Optional[str] = None
    confidence: float = 0.0


class MedicationInfo(BaseModel):
    name: str
    dosage: Optional[str] = None
    frequency: Optional[str] = None
    route: Optional[str] = None
    duration: Optional[str] = None


class LabResult(BaseModel):
    test_name: str
    value: Optional[str] = None
    unit: Optional[str] = None
    reference_range: Optional[str] = None
    flag: Optional[str] = None  # H, L, N


class BillingLineItem(BaseModel):
    description: str
    code: Optional[str] = None
    quantity: int = 1
    unit_price: Optional[float] = None
    total_price: Optional[float] = None


class FinancialInfo(BaseModel):
    total_charges: Optional[float] = None
    total_paid: Optional[float] = None
    insurance_covered: Optional[float] = None
    patient_responsibility: Optional[float] = None
    line_items: list[BillingLineItem] = []
    claim_number: Optional[str] = None
    bill_date: Optional[str] = None


class ClinicalExtraction(BaseModel):
    patient: PatientInfo = Field(default_factory=PatientInfo)
    diagnoses: list[DiagnosisInfo] = []
    procedures: list[ProcedureInfo] = []
    medications: list[MedicationInfo] = []
    lab_results: list[LabResult] = []
    chief_complaint: Optional[str] = None
    admission_date: Optional[str] = None
    discharge_date: Optional[str] = None
    attending_physician: Optional[str] = None
    hospital_name: Optional[str] = None


class FinancialExtraction(BaseModel):
    financial: FinancialInfo = Field(default_factory=FinancialInfo)


class ExtractionResult(BaseModel):
    document_id: str
    document_type: DocumentType
    clinical: ClinicalExtraction = Field(default_factory=ClinicalExtraction)
    financial: FinancialExtraction = Field(default_factory=FinancialExtraction)
    raw_text: str = ""
    extraction_timestamp: str = ""


class FHIRMappingResult(BaseModel):
    document_id: str
    patient_resource: Optional[dict] = None
    condition_resources: list[dict] = []
    procedure_resources: list[dict] = []
    medication_resources: list[dict] = []
    observation_resources: list[dict] = []
    claim_resource: Optional[dict] = None
    encounter_resource: Optional[dict] = None
    bundle: Optional[dict] = None


class DiscrepancyType(str, Enum):
    MISSING_CODE = "missing_code"
    CODE_MISMATCH = "code_mismatch"
    UNBILLED_PROCEDURE = "unbilled_procedure"
    UPCODING = "upcoding"
    DOWNCODING = "downcoding"
    MISSING_DOCUMENTATION = "missing_documentation"
    DUPLICATE_CHARGE = "duplicate_charge"


class Discrepancy(BaseModel):
    discrepancy_type: DiscrepancyType
    severity: str = "medium"  # low, medium, high, critical
    description: str
    clinical_item: Optional[str] = None
    billing_item: Optional[str] = None
    suggested_action: str = ""
    revenue_impact: Optional[float] = None


class ReconciliationResult(BaseModel):
    document_id: str
    total_discrepancies: int = 0
    discrepancies: list[Discrepancy] = []
    estimated_revenue_impact: float = 0.0
    reconciliation_score: float = 0.0  # 0-100
    recommendations: list[str] = []


class PipelineResult(BaseModel):
    document_id: str
    filename: str
    document_type: DocumentType
    extraction: ExtractionResult
    fhir_mapping: FHIRMappingResult
    reconciliation: ReconciliationResult
    processing_time_seconds: float = 0.0
