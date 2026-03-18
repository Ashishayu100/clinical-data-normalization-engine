"""ICD-10 and CPT code matching engine using fuzzy matching."""

from __future__ import annotations
import json
from pathlib import Path
from loguru import logger

try:
    from rapidfuzz import fuzz, process
except ImportError:
    fuzz = None
    process = None


# Common ICD-10 codes for matching
ICD10_CODES = {
    "A09": "Infectious gastroenteritis and colitis",
    "A41.9": "Sepsis, unspecified organism",
    "B34.9": "Viral infection, unspecified",
    "C34.9": "Malignant neoplasm of lung",
    "D64.9": "Anaemia, unspecified",
    "E11.9": "Type 2 diabetes mellitus without complications",
    "E11.65": "Type 2 diabetes mellitus with hyperglycemia",
    "E78.5": "Dyslipidemia",
    "E87.6": "Hypokalemia",
    "G43.9": "Migraine, unspecified",
    "I10": "Essential hypertension",
    "I21.9": "Acute myocardial infarction, unspecified",
    "I25.10": "Atherosclerotic heart disease",
    "I48.91": "Atrial fibrillation",
    "I50.9": "Heart failure, unspecified",
    "J06.9": "Acute upper respiratory infection",
    "J18.9": "Pneumonia, unspecified organism",
    "J44.1": "COPD with acute exacerbation",
    "J45.9": "Asthma, unspecified",
    "J96.0": "Acute respiratory failure",
    "K21.0": "GERD with esophagitis",
    "K74.6": "Cirrhosis of liver",
    "K80.2": "Calculus of gallbladder without obstruction",
    "K92.2": "Gastrointestinal hemorrhage",
    "L03.9": "Cellulitis, unspecified",
    "M54.5": "Low back pain",
    "N17.9": "Acute kidney failure, unspecified",
    "N18.9": "Chronic kidney disease, unspecified",
    "N39.0": "Urinary tract infection",
    "R06.0": "Dyspnea",
    "R07.9": "Chest pain, unspecified",
    "R50.9": "Fever, unspecified",
    "S72.0": "Fracture of neck of femur",
    "T78.4": "Allergy, unspecified",
    "Z87.891": "Personal history of nicotine dependence",
}

# Common CPT codes for matching
CPT_CODES = {
    "99213": "Office visit, established patient, low complexity",
    "99214": "Office visit, established patient, moderate complexity",
    "99223": "Initial hospital care, high complexity",
    "99232": "Subsequent hospital care, moderate complexity",
    "99238": "Hospital discharge day management",
    "99291": "Critical care, first 30-74 minutes",
    "36415": "Collection of venous blood by venipuncture",
    "36556": "Insertion of central venous catheter",
    "43239": "Upper GI endoscopy with biopsy",
    "43249": "Upper GI endoscopy with dilation",
    "47562": "Laparoscopic cholecystectomy",
    "49505": "Inguinal hernia repair",
    "71046": "Chest X-ray, 2 views",
    "71250": "CT scan chest without contrast",
    "71260": "CT scan chest with contrast",
    "74177": "CT scan abdomen and pelvis with contrast",
    "76856": "Pelvic ultrasound",
    "80053": "Comprehensive metabolic panel",
    "85025": "Complete blood count (CBC) with differential",
    "85610": "Prothrombin time (PT)",
    "87070": "Bacterial culture",
    "88305": "Surgical pathology, gross and micro",
    "93000": "Electrocardiogram (ECG)",
    "93306": "Echocardiography, complete",
    "96374": "IV infusion, therapeutic",
    "97110": "Therapeutic exercises",
    "99285": "Emergency department visit, high severity",
}


class CodeMatcher:
    """Matches clinical descriptions to ICD-10 and CPT codes using fuzzy matching."""

    def __init__(self):
        self.icd10_codes = ICD10_CODES
        self.cpt_codes = CPT_CODES

    def match_icd10(self, description: str, threshold: int = 60) -> list[dict]:
        """Find best matching ICD-10 codes for a diagnosis description."""
        if not description or not fuzz:
            return []

        results = []
        for code, desc in self.icd10_codes.items():
            score = fuzz.token_sort_ratio(description.lower(), desc.lower())
            if score >= threshold:
                results.append({"code": code, "description": desc, "confidence": score / 100.0})

        # Also try partial matching for short descriptions
        for code, desc in self.icd10_codes.items():
            score = fuzz.partial_ratio(description.lower(), desc.lower())
            if score >= threshold + 10:
                if not any(r["code"] == code for r in results):
                    results.append({"code": code, "description": desc, "confidence": score / 100.0 * 0.9})

        results.sort(key=lambda x: x["confidence"], reverse=True)
        return results[:5]

    def match_cpt(self, description: str, threshold: int = 55) -> list[dict]:
        """Find best matching CPT codes for a procedure description."""
        if not description or not fuzz:
            return []

        results = []
        for code, desc in self.cpt_codes.items():
            score = fuzz.token_sort_ratio(description.lower(), desc.lower())
            if score >= threshold:
                results.append({"code": code, "description": desc, "confidence": score / 100.0})

        for code, desc in self.cpt_codes.items():
            score = fuzz.partial_ratio(description.lower(), desc.lower())
            if score >= threshold + 10:
                if not any(r["code"] == code for r in results):
                    results.append({"code": code, "description": desc, "confidence": score / 100.0 * 0.9})

        results.sort(key=lambda x: x["confidence"], reverse=True)
        return results[:5]

    def suggest_codes(self, diagnoses: list[dict], procedures: list[dict]) -> dict:
        """Suggest ICD-10 and CPT codes for all diagnoses and procedures."""
        icd_suggestions = {}
        cpt_suggestions = {}

        for diag in diagnoses:
            desc = diag.get("description", "")
            if desc:
                matches = self.match_icd10(desc)
                if matches:
                    icd_suggestions[desc] = matches
                    # Auto-assign best match if confidence is high
                    if matches[0]["confidence"] >= 0.8 and not diag.get("icd10_code"):
                        diag["icd10_code"] = matches[0]["code"]
                        diag["icd10_description"] = matches[0]["description"]

        for proc in procedures:
            desc = proc.get("description", "")
            if desc:
                matches = self.match_cpt(desc)
                if matches:
                    cpt_suggestions[desc] = matches
                    if matches[0]["confidence"] >= 0.8 and not proc.get("cpt_code"):
                        proc["cpt_code"] = matches[0]["code"]
                        proc["cpt_description"] = matches[0]["description"]

        return {
            "icd10_suggestions": icd_suggestions,
            "cpt_suggestions": cpt_suggestions,
        }
