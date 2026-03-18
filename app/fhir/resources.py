"""FHIR R4 resource templates for clinical data mapping."""

from __future__ import annotations
import uuid
from datetime import datetime


def generate_id() -> str:
    return str(uuid.uuid4())


def make_patient(patient_info: dict) -> dict:
    """Create a FHIR Patient resource."""
    resource = {
        "resourceType": "Patient",
        "id": generate_id(),
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/Patient"]},
        "active": True,
    }

    if patient_info.get("name"):
        parts = patient_info["name"].split()
        resource["name"] = [{
            "use": "official",
            "family": parts[-1] if len(parts) > 1 else parts[0],
            "given": parts[:-1] if len(parts) > 1 else [],
            "text": patient_info["name"],
        }]

    if patient_info.get("gender"):
        resource["gender"] = patient_info["gender"].lower()

    if patient_info.get("date_of_birth"):
        resource["birthDate"] = patient_info["date_of_birth"]

    if patient_info.get("patient_id"):
        resource["identifier"] = [{
            "use": "usual",
            "type": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/v2-0203", "code": "MR"}]},
            "value": patient_info["patient_id"],
        }]

    if patient_info.get("phone"):
        resource["telecom"] = [{"system": "phone", "value": patient_info["phone"], "use": "mobile"}]

    if patient_info.get("address"):
        resource["address"] = [{"use": "home", "text": patient_info["address"]}]

    return resource


def make_condition(diagnosis: dict, patient_ref: str) -> dict:
    """Create a FHIR Condition resource from diagnosis."""
    resource = {
        "resourceType": "Condition",
        "id": generate_id(),
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/Condition"]},
        "subject": {"reference": patient_ref},
        "clinicalStatus": {
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical", "code": "active"}]
        },
        "verificationStatus": {
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-ver-status", "code": "confirmed"}]
        },
    }

    coding = []
    if diagnosis.get("icd10_code"):
        coding.append({
            "system": "http://hl7.org/fhir/sid/icd-10-cm",
            "code": diagnosis["icd10_code"],
            "display": diagnosis.get("icd10_description") or diagnosis.get("description", ""),
        })

    resource["code"] = {
        "coding": coding,
        "text": diagnosis.get("description", ""),
    }

    if diagnosis.get("is_primary"):
        resource["category"] = [{
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-category", "code": "encounter-diagnosis"}]
        }]

    return resource


def make_procedure(procedure: dict, patient_ref: str) -> dict:
    """Create a FHIR Procedure resource."""
    resource = {
        "resourceType": "Procedure",
        "id": generate_id(),
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/Procedure"]},
        "status": "completed",
        "subject": {"reference": patient_ref},
    }

    coding = []
    if procedure.get("cpt_code"):
        coding.append({
            "system": "http://www.ama-assn.org/go/cpt",
            "code": procedure["cpt_code"],
            "display": procedure.get("cpt_description") or procedure.get("description", ""),
        })

    resource["code"] = {
        "coding": coding,
        "text": procedure.get("description", ""),
    }

    if procedure.get("date_performed"):
        resource["performedDateTime"] = procedure["date_performed"]

    return resource


def make_observation(lab_result: dict, patient_ref: str) -> dict:
    """Create a FHIR Observation resource from lab result."""
    resource = {
        "resourceType": "Observation",
        "id": generate_id(),
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/Observation"]},
        "status": "final",
        "category": [{
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/observation-category", "code": "laboratory"}]
        }],
        "subject": {"reference": patient_ref},
        "code": {"text": lab_result.get("test_name", "")},
    }

    if lab_result.get("value"):
        try:
            resource["valueQuantity"] = {
                "value": float(lab_result["value"]),
                "unit": lab_result.get("unit", ""),
            }
        except ValueError:
            resource["valueString"] = lab_result["value"]

    if lab_result.get("reference_range"):
        parts = lab_result["reference_range"].split("-")
        ref_range = {}
        if len(parts) == 2:
            try:
                ref_range["low"] = {"value": float(parts[0].strip())}
                ref_range["high"] = {"value": float(parts[1].strip())}
            except ValueError:
                pass
        if ref_range:
            resource["referenceRange"] = [ref_range]

    if lab_result.get("flag"):
        interpretation_map = {"H": "high", "L": "low", "N": "normal"}
        code = interpretation_map.get(lab_result["flag"], lab_result["flag"])
        resource["interpretation"] = [{
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation", "code": code}]
        }]

    return resource


def make_medication_statement(medication: dict, patient_ref: str) -> dict:
    """Create a FHIR MedicationStatement resource."""
    resource = {
        "resourceType": "MedicationStatement",
        "id": generate_id(),
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/MedicationStatement"]},
        "status": "active",
        "subject": {"reference": patient_ref},
        "medicationCodeableConcept": {"text": medication.get("name", "")},
    }

    dosage = {}
    if medication.get("dosage"):
        dosage["text"] = medication["dosage"]
    if medication.get("frequency"):
        dosage["text"] = (dosage.get("text", "") + " " + medication["frequency"]).strip()
    if medication.get("route"):
        dosage["route"] = {"text": medication["route"]}
    if dosage:
        resource["dosage"] = [dosage]

    return resource


def make_encounter(clinical_data: dict, patient_ref: str) -> dict:
    """Create a FHIR Encounter resource."""
    resource = {
        "resourceType": "Encounter",
        "id": generate_id(),
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/Encounter"]},
        "status": "finished",
        "class": {
            "system": "http://terminology.hl7.org/CodeSystem/v3-ActCode",
            "code": "IMP",
            "display": "inpatient encounter",
        },
        "subject": {"reference": patient_ref},
    }

    period = {}
    if clinical_data.get("admission_date"):
        period["start"] = clinical_data["admission_date"]
    if clinical_data.get("discharge_date"):
        period["end"] = clinical_data["discharge_date"]
    if period:
        resource["period"] = period

    if clinical_data.get("hospital_name"):
        resource["serviceProvider"] = {"display": clinical_data["hospital_name"]}

    return resource


def make_claim(financial_data: dict, patient_ref: str, diagnoses: list, procedures: list) -> dict:
    """Create a FHIR Claim resource."""
    resource = {
        "resourceType": "Claim",
        "id": generate_id(),
        "meta": {"profile": ["http://hl7.org/fhir/StructureDefinition/Claim"]},
        "status": "active",
        "type": {
            "coding": [{"system": "http://terminology.hl7.org/CodeSystem/claim-type", "code": "institutional"}]
        },
        "use": "claim",
        "patient": {"reference": patient_ref},
        "created": datetime.now().isoformat(),
    }

    if financial_data.get("claim_number"):
        resource["identifier"] = [{"value": financial_data["claim_number"]}]

    # Add diagnosis references
    if diagnoses:
        resource["diagnosis"] = []
        for i, diag in enumerate(diagnoses[:10]):
            entry = {
                "sequence": i + 1,
                "diagnosisCodeableConcept": {"text": diag.get("description", "")},
            }
            if diag.get("icd10_code"):
                entry["diagnosisCodeableConcept"]["coding"] = [{
                    "system": "http://hl7.org/fhir/sid/icd-10-cm",
                    "code": diag["icd10_code"],
                }]
            resource["diagnosis"].append(entry)

    # Add line items
    if financial_data.get("line_items"):
        resource["item"] = []
        for i, item in enumerate(financial_data["line_items"][:50]):
            claim_item = {
                "sequence": i + 1,
                "productOrService": {"text": item.get("description", "")},
                "quantity": {"value": item.get("quantity", 1)},
            }
            if item.get("code"):
                claim_item["productOrService"]["coding"] = [{
                    "system": "http://www.ama-assn.org/go/cpt",
                    "code": item["code"],
                }]
            if item.get("total_price"):
                claim_item["net"] = {"value": item["total_price"], "currency": "INR"}
            resource["item"].append(claim_item)

    if financial_data.get("total_charges"):
        resource["total"] = {"value": financial_data["total_charges"], "currency": "INR"}

    return resource


def make_bundle(resources: list) -> dict:
    """Create a FHIR Bundle containing all resources."""
    return {
        "resourceType": "Bundle",
        "id": generate_id(),
        "type": "collection",
        "timestamp": datetime.now().isoformat(),
        "total": len(resources),
        "entry": [
            {
                "fullUrl": f"urn:uuid:{res.get('id', generate_id())}",
                "resource": res,
            }
            for res in resources
        ],
    }
