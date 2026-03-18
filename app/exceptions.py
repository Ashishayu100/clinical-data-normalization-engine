"""Custom exceptions for the Clinical Normalization Engine."""

from __future__ import annotations


class NormEngineError(Exception):
    """Base exception for the normalization engine."""

    def __init__(self, message: str, code: str = "NORM_ERROR", details: dict | None = None):
        self.message = message
        self.code = code
        self.details = details or {}
        super().__init__(self.message)


class DocumentNotFoundError(NormEngineError):
    """Raised when a document ID doesn't exist."""

    def __init__(self, document_id: str):
        super().__init__(
            message=f"Document '{document_id}' not found",
            code="DOC_NOT_FOUND",
            details={"document_id": document_id},
        )


class DocumentParsingError(NormEngineError):
    """Raised when PDF/document parsing fails."""

    def __init__(self, filename: str, reason: str = ""):
        super().__init__(
            message=f"Failed to parse document '{filename}': {reason}",
            code="PARSE_ERROR",
            details={"filename": filename, "reason": reason},
        )


class ExtractionError(NormEngineError):
    """Raised when data extraction fails."""

    def __init__(self, document_id: str, module: str, reason: str = ""):
        super().__init__(
            message=f"Extraction failed for '{document_id}' in {module}: {reason}",
            code="EXTRACTION_ERROR",
            details={"document_id": document_id, "module": module, "reason": reason},
        )


class FHIRMappingError(NormEngineError):
    """Raised when FHIR mapping fails."""

    def __init__(self, document_id: str, reason: str = ""):
        super().__init__(
            message=f"FHIR mapping failed for '{document_id}': {reason}",
            code="FHIR_ERROR",
            details={"document_id": document_id, "reason": reason},
        )


class FileTooLargeError(NormEngineError):
    """Raised when uploaded file exceeds size limit."""

    def __init__(self, filename: str, size_mb: float, max_mb: int = 50):
        super().__init__(
            message=f"File '{filename}' ({size_mb:.1f}MB) exceeds maximum size ({max_mb}MB)",
            code="FILE_TOO_LARGE",
            details={"filename": filename, "size_mb": size_mb, "max_mb": max_mb},
        )


class UnsupportedFileTypeError(NormEngineError):
    """Raised when file type is not supported."""

    def __init__(self, filename: str, allowed: tuple):
        super().__init__(
            message=f"Unsupported file type for '{filename}'. Allowed: {', '.join(allowed)}",
            code="UNSUPPORTED_TYPE",
            details={"filename": filename, "allowed": list(allowed)},
        )
