"""FHIR resource validation."""

from __future__ import annotations
from loguru import logger


REQUIRED_FIELDS = {
    "Patient": ["resourceType"],
    "Condition": ["resourceType", "subject", "code"],
    "Procedure": ["resourceType", "status", "subject", "code"],
    "Observation": ["resourceType", "status", "subject", "code"],
    "MedicationStatement": ["resourceType", "status", "subject", "medicationCodeableConcept"],
    "Encounter": ["resourceType", "status", "class", "subject"],
    "Claim": ["resourceType", "status", "type", "use", "patient"],
    "Bundle": ["resourceType", "type"],
}


class FHIRValidator:
    """Validates FHIR R4 resources for structural correctness."""

    def validate_resource(self, resource: dict) -> dict:
        """Validate a single FHIR resource.

        Returns dict with: valid (bool), errors (list), warnings (list)
        """
        errors = []
        warnings = []

        resource_type = resource.get("resourceType")
        if not resource_type:
            return {"valid": False, "errors": ["Missing resourceType"], "warnings": []}

        # Check required fields
        required = REQUIRED_FIELDS.get(resource_type, ["resourceType"])
        for field in required:
            if field not in resource:
                errors.append(f"Missing required field: {field}")

        # Validate coding systems
        self._validate_codings(resource, warnings)

        # Validate references
        self._validate_references(resource, warnings)

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
        }

    def validate_bundle(self, bundle: dict) -> dict:
        """Validate an entire FHIR Bundle."""
        errors = []
        warnings = []
        resource_results = []

        if bundle.get("resourceType") != "Bundle":
            errors.append("Not a Bundle resource")
            return {"valid": False, "errors": errors, "warnings": warnings, "resources": []}

        entries = bundle.get("entry", [])
        for i, entry in enumerate(entries):
            resource = entry.get("resource", {})
            result = self.validate_resource(resource)
            result["index"] = i
            result["resourceType"] = resource.get("resourceType", "Unknown")
            resource_results.append(result)
            errors.extend([f"Entry {i} ({resource.get('resourceType', '?')}): {e}" for e in result["errors"]])
            warnings.extend([f"Entry {i} ({resource.get('resourceType', '?')}): {w}" for w in result["warnings"]])

        return {
            "valid": len(errors) == 0,
            "total_resources": len(entries),
            "errors": errors,
            "warnings": warnings,
            "resources": resource_results,
        }

    def _validate_codings(self, resource: dict, warnings: list):
        """Check coding elements have system and code."""
        self._walk_for_coding(resource, warnings, path="")

    def _walk_for_coding(self, obj, warnings, path):
        if isinstance(obj, dict):
            if "coding" in obj:
                for i, coding in enumerate(obj["coding"]):
                    if not coding.get("system"):
                        warnings.append(f"{path}.coding[{i}]: missing system")
                    if not coding.get("code"):
                        warnings.append(f"{path}.coding[{i}]: missing code")
            for key, value in obj.items():
                self._walk_for_coding(value, warnings, f"{path}.{key}")
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                self._walk_for_coding(item, warnings, f"{path}[{i}]")

    def _validate_references(self, resource: dict, warnings: list):
        """Check reference elements."""
        self._walk_for_references(resource, warnings, path="")

    def _walk_for_references(self, obj, warnings, path):
        if isinstance(obj, dict):
            if "reference" in obj:
                ref = obj["reference"]
                if not isinstance(ref, str) or "/" not in ref:
                    warnings.append(f"{path}.reference: invalid format '{ref}'")
            for key, value in obj.items():
                self._walk_for_references(value, warnings, f"{path}.{key}")
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                self._walk_for_references(item, warnings, f"{path}[{i}]")
