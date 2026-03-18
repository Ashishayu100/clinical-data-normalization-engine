"""FHIR Mapping Engine - maps extracted clinical data to FHIR R4 resources."""

from __future__ import annotations
from loguru import logger
from app.models.schemas import ExtractionResult, FHIRMappingResult
from app.fhir.resources import (
    make_patient, make_condition, make_procedure, make_observation,
    make_medication_statement, make_encounter, make_claim, make_bundle,
)


class FHIRMapper:
    """Maps extracted clinical and financial data to FHIR R4 resources."""

    def map(self, extraction: ExtractionResult) -> FHIRMappingResult:
        """Map extraction result to FHIR resources."""
        result = FHIRMappingResult(document_id=extraction.document_id)
        all_resources = []

        # 1. Create Patient resource
        patient_data = extraction.clinical.patient.model_dump()
        patient_resource = make_patient(patient_data)
        result.patient_resource = patient_resource
        patient_ref = f"Patient/{patient_resource['id']}"
        all_resources.append(patient_resource)

        # 2. Create Encounter resource
        encounter_data = {
            "admission_date": extraction.clinical.admission_date,
            "discharge_date": extraction.clinical.discharge_date,
            "hospital_name": extraction.clinical.hospital_name,
        }
        encounter_resource = make_encounter(encounter_data, patient_ref)
        result.encounter_resource = encounter_resource
        all_resources.append(encounter_resource)

        # 3. Map diagnoses to Condition resources
        for diagnosis in extraction.clinical.diagnoses:
            condition = make_condition(diagnosis.model_dump(), patient_ref)
            result.condition_resources.append(condition)
            all_resources.append(condition)

        # 4. Map procedures to Procedure resources
        for procedure in extraction.clinical.procedures:
            proc_resource = make_procedure(procedure.model_dump(), patient_ref)
            result.procedure_resources.append(proc_resource)
            all_resources.append(proc_resource)

        # 5. Map lab results to Observation resources
        for lab_result in extraction.clinical.lab_results:
            observation = make_observation(lab_result.model_dump(), patient_ref)
            result.observation_resources.append(observation)
            all_resources.append(observation)

        # 6. Map medications to MedicationStatement resources
        for medication in extraction.clinical.medications:
            med_stmt = make_medication_statement(medication.model_dump(), patient_ref)
            result.medication_resources.append(med_stmt)
            all_resources.append(med_stmt)

        # 7. Create Claim resource from financial data
        financial = extraction.financial.financial
        if financial.total_charges or financial.line_items:
            claim = make_claim(
                financial.model_dump(),
                patient_ref,
                [d.model_dump() for d in extraction.clinical.diagnoses],
                [p.model_dump() for p in extraction.clinical.procedures],
            )
            result.claim_resource = claim
            all_resources.append(claim)

        # 8. Bundle all resources
        result.bundle = make_bundle(all_resources)

        logger.info(
            f"FHIR mapping complete: {len(all_resources)} resources created "
            f"({len(result.condition_resources)} conditions, "
            f"{len(result.procedure_resources)} procedures, "
            f"{len(result.observation_resources)} observations)"
        )

        return result
