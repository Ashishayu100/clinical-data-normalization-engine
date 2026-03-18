"""Clinical data extraction from medical documents."""

from __future__ import annotations
import re
from loguru import logger
from app.models.schemas import (
    ClinicalExtraction, PatientInfo, DiagnosisInfo, ProcedureInfo,
    MedicationInfo, LabResult,
)
from app.extraction.nlp_pipeline import NLPPipeline


class ClinicalExtractor:
    """Extracts clinical information from medical document text."""

    def __init__(self, nlp_pipeline: NLPPipeline | None = None):
        self.nlp = nlp_pipeline or NLPPipeline()

    def extract(self, text: str) -> ClinicalExtraction:
        """Extract all clinical data from text."""
        if not text:
            return ClinicalExtraction()

        sections = self.nlp.extract_sections(text)

        return ClinicalExtraction(
            patient=self._extract_patient(text),
            diagnoses=self._extract_diagnoses(text, sections),
            procedures=self._extract_procedures(text, sections),
            medications=self._extract_medications(text, sections),
            lab_results=self._extract_lab_results(text, sections),
            chief_complaint=self._extract_field(text, r"chief\s+complaint[:\s]+(.+?)(?:\n|$)"),
            admission_date=self._extract_field(text, r"(?:date\s+of\s+)?admission[:\s]+(\S+)"),
            discharge_date=self._extract_field(text, r"(?:date\s+of\s+)?discharge[:\s]+(\S+)"),
            attending_physician=self._extract_field(text, r"(?:attending|physician|doctor)[:\s]+(?:Dr\.?\s+)?(.+?)(?:\n|$)"),
            hospital_name=self._extract_field(text, r"(?:hospital|facility|institution)[:\s]+(.+?)(?:\n|$)"),
        )

    def _extract_patient(self, text: str) -> PatientInfo:
        """Extract patient demographics."""
        return PatientInfo(
            name=self._extract_field(text, r"(?:patient\s+name|patient\s*:\s*)[:\s]+([A-Za-z\s\.]+?)(?:\n|,|$)"),
            patient_id=self._extract_field(text, r"(?:patient\s+id|mrn|uhid|registration\s+no)[:\s#]+(\S+)"),
            age=self._extract_age(text),
            gender=self._extract_gender(text),
            date_of_birth=self._extract_field(text, r"(?:d\.?o\.?b\.?|date\s+of\s+birth)[:\s]+(\S+)"),
            phone=self._extract_field(text, r"(?:phone|mobile|contact)[:\s]+([+\d\s\-()]+)"),
            insurance_id=self._extract_field(text, r"(?:insurance\s+(?:id|no|number)|policy\s+(?:no|number))[:\s#]+(\S+)"),
        )

    def _extract_age(self, text: str) -> int | None:
        match = re.search(r"(?:age)[:\s]+(\d{1,3})\s*(?:years|yrs|y)?", text, re.IGNORECASE)
        if match:
            age = int(match.group(1))
            if 0 < age < 150:
                return age
        # Try pattern like "45/M" or "32/F"
        match = re.search(r"(\d{1,3})\s*[/\\]\s*[MFmf]", text)
        if match:
            age = int(match.group(1))
            if 0 < age < 150:
                return age
        return None

    def _extract_gender(self, text: str) -> str | None:
        match = re.search(r"(?:gender|sex)[:\s]+(male|female|m|f)\b", text, re.IGNORECASE)
        if match:
            g = match.group(1).upper()
            return "Male" if g in ("M", "MALE") else "Female"
        match = re.search(r"\d{1,3}\s*[/\\]\s*([MFmf])\b", text)
        if match:
            return "Male" if match.group(1).upper() == "M" else "Female"
        return None

    def _extract_diagnoses(self, text: str, sections: dict) -> list[DiagnosisInfo]:
        """Extract diagnoses and match ICD-10 codes."""
        diagnoses = []

        # Look for explicit ICD codes in text
        icd_pattern = r"([A-Z]\d{2}(?:\.\d{1,4})?)\s*[-:]\s*(.+?)(?:\n|$)"
        for match in re.finditer(icd_pattern, text):
            diagnoses.append(DiagnosisInfo(
                description=match.group(2).strip(),
                icd10_code=match.group(1),
                confidence=0.95,
                is_primary=len(diagnoses) == 0,
            ))

        # Extract from diagnosis section
        diag_section = sections.get("diagnosis", "") or sections.get("diagnoses", "")
        if diag_section:
            lines = [l.strip() for l in diag_section.split("\n") if l.strip()]
            for i, line in enumerate(lines):
                # Skip if already captured via ICD pattern
                if any(d.description.lower() in line.lower() for d in diagnoses):
                    continue
                # Clean up numbering
                clean = re.sub(r"^[\d\.\)\-\*]+\s*", "", line).strip()
                if clean and len(clean) > 3:
                    diagnoses.append(DiagnosisInfo(
                        description=clean,
                        confidence=0.7,
                        is_primary=(i == 0 and len(diagnoses) == 0),
                    ))

        # Look for "diagnosed with" patterns
        diag_patterns = [
            r"(?:diagnosed\s+with|diagnosis\s+of|assessment)[:\s]+(.+?)(?:\.|$)",
            r"(?:primary\s+diagnosis)[:\s]+(.+?)(?:\n|$)",
            r"(?:final\s+diagnosis)[:\s]+(.+?)(?:\n|$)",
        ]
        for pattern in diag_patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                desc = match.group(1).strip()
                if desc and not any(d.description.lower() == desc.lower() for d in diagnoses):
                    diagnoses.append(DiagnosisInfo(
                        description=desc,
                        confidence=0.75,
                        is_primary=len(diagnoses) == 0,
                    ))

        return diagnoses[:20]  # Cap at 20

    def _extract_procedures(self, text: str, sections: dict) -> list[ProcedureInfo]:
        """Extract procedures and CPT codes."""
        procedures = []

        # Look for explicit CPT codes
        cpt_pattern = r"(\d{5})\s*[-:]\s*(.+?)(?:\n|$)"
        for match in re.finditer(cpt_pattern, text):
            code = match.group(1)
            if 10000 <= int(code) <= 99999:  # Valid CPT range
                procedures.append(ProcedureInfo(
                    description=match.group(2).strip(),
                    cpt_code=code,
                    confidence=0.9,
                ))

        # Extract from procedure section
        proc_section = sections.get("procedures", "")
        if proc_section:
            lines = [l.strip() for l in proc_section.split("\n") if l.strip()]
            for line in lines:
                clean = re.sub(r"^[\d\.\)\-\*]+\s*", "", line).strip()
                if clean and len(clean) > 3:
                    if not any(p.description.lower() == clean.lower() for p in procedures):
                        procedures.append(ProcedureInfo(
                            description=clean,
                            confidence=0.7,
                        ))

        # Pattern-based extraction
        proc_patterns = [
            r"(?:procedure\s+performed|surgery|operation)[:\s]+(.+?)(?:\n|$)",
            r"(?:underwent|performed)\s+(?:a\s+)?(.+?)(?:\.|on\s+\d|$)",
        ]
        for pattern in proc_patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                desc = match.group(1).strip()
                if desc and len(desc) > 3:
                    if not any(p.description.lower() == desc.lower() for p in procedures):
                        procedures.append(ProcedureInfo(description=desc, confidence=0.65))

        return procedures[:20]

    def _extract_medications(self, text: str, sections: dict) -> list[MedicationInfo]:
        """Extract medication information."""
        medications = []

        med_section = sections.get("medications", "") or sections.get("discharge medications", "")
        search_text = med_section if med_section else text

        # Pattern: Drug name + dosage + frequency
        med_pattern = r"(?:^|\n)\s*[\d\.\)\-\*]*\s*([A-Za-z]+(?:\s+[A-Za-z]+)?)\s+(\d+\s*(?:mg|mcg|ml|g|iu))\s*(?:,?\s*((?:once|twice|thrice|bd|tds|qid|od|bid|tid|hs|prn|daily|weekly)[^,\n]*))?(?:,?\s*(?:for\s+(\d+\s*(?:days|weeks|months))))?",
        for pattern in med_pattern if isinstance(med_pattern, tuple) else [med_pattern]:
            for match in re.finditer(pattern, search_text, re.IGNORECASE | re.MULTILINE):
                name = match.group(1).strip()
                if len(name) > 2 and name.lower() not in ("the", "and", "for", "tab", "cap"):
                    medications.append(MedicationInfo(
                        name=name,
                        dosage=match.group(2).strip() if match.group(2) else None,
                        frequency=match.group(3).strip() if match.lastindex >= 3 and match.group(3) else None,
                        duration=match.group(4).strip() if match.lastindex >= 4 and match.group(4) else None,
                    ))

        # Simpler pattern for medication lists
        simple_pattern = r"(?:^|\n)\s*\d+[\.\)]\s*(?:Tab\.?|Cap\.?|Inj\.?|Syp\.?)?\s*([A-Za-z][\w\s\-]+?)(?:\s+\d+\s*mg|\s*$)"
        for match in re.finditer(simple_pattern, search_text, re.IGNORECASE | re.MULTILINE):
            name = match.group(1).strip()
            if name and len(name) > 2 and not any(m.name.lower() == name.lower() for m in medications):
                medications.append(MedicationInfo(name=name))

        return medications[:30]

    def _extract_lab_results(self, text: str, sections: dict) -> list[LabResult]:
        """Extract laboratory results."""
        results = []

        lab_section = sections.get("laboratory", "") or sections.get("lab results", "") or sections.get("investigations", "")
        search_text = lab_section if lab_section else text

        # Common lab test patterns
        lab_tests = {
            "Hemoglobin": r"(?:hemoglobin|hb|hgb)[:\s]+(\d+\.?\d*)\s*(g/dl|g/l)?",
            "WBC": r"(?:wbc|white\s+blood\s+cell)[:\s]+(\d+\.?\d*)\s*(?:x\s*10[³\^]?/?[uμ]?l|cells/cumm|/cumm)?",
            "Platelet": r"(?:platelet|plt)[:\s]+(\d+\.?\d*)\s*(?:x\s*10[³\^]?/?[uμ]?l|lakhs?/?cumm)?",
            "Creatinine": r"(?:creatinine|cr)[:\s]+(\d+\.?\d*)\s*(mg/dl)?",
            "Blood Glucose": r"(?:blood\s+(?:sugar|glucose)|fbs|rbs|ppbs)[:\s]+(\d+\.?\d*)\s*(mg/dl)?",
            "Bilirubin": r"(?:total\s+)?bilirubin[:\s]+(\d+\.?\d*)\s*(mg/dl)?",
            "SGOT/AST": r"(?:sgot|ast)[:\s]+(\d+\.?\d*)\s*(u/l|iu/l)?",
            "SGPT/ALT": r"(?:sgpt|alt)[:\s]+(\d+\.?\d*)\s*(u/l|iu/l)?",
            "Urea": r"(?:blood\s+)?urea[:\s]+(\d+\.?\d*)\s*(mg/dl)?",
            "Sodium": r"(?:sodium|na\+?)[:\s]+(\d+\.?\d*)\s*(meq/l|mmol/l)?",
            "Potassium": r"(?:potassium|k\+?)[:\s]+(\d+\.?\d*)\s*(meq/l|mmol/l)?",
        }

        for test_name, pattern in lab_tests.items():
            match = re.search(pattern, search_text, re.IGNORECASE)
            if match:
                results.append(LabResult(
                    test_name=test_name,
                    value=match.group(1),
                    unit=match.group(2) if match.lastindex >= 2 and match.group(2) else None,
                ))

        # Generic pattern: test_name  value  unit  reference_range
        generic = r"([A-Za-z][\w\s/\(\)]+?)\s{2,}(\d+\.?\d*)\s+([\w/]+)\s+(?:(\d+\.?\d*\s*-\s*\d+\.?\d*))"
        for match in re.finditer(generic, search_text):
            name = match.group(1).strip()
            if name and len(name) > 2 and not any(r.test_name.lower() == name.lower() for r in results):
                results.append(LabResult(
                    test_name=name,
                    value=match.group(2),
                    unit=match.group(3),
                    reference_range=match.group(4),
                ))

        return results[:50]

    def _extract_field(self, text: str, pattern: str) -> str | None:
        """Extract a single field using regex."""
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1).strip()
            return value if value else None
        return None
