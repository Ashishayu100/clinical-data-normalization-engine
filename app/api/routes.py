"""API routes for the Clinical Data Normalization Engine."""

from __future__ import annotations
import uuid
import time
import csv
import io
from datetime import datetime
from fastapi import APIRouter, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from loguru import logger

from app.models.schemas import (
    UploadResponse, ExtractionResult, FHIRMappingResult,
    ReconciliationResult, PipelineResult,
)
from app.ingestion.pdf_parser import PDFParser
from app.ingestion.document_classifier import DocumentClassifier
from app.extraction.clinical_extractor import ClinicalExtractor
from app.extraction.financial_extractor import FinancialExtractor
from app.extraction.nlp_pipeline import NLPPipeline
from app.fhir.mapper import FHIRMapper
from app.fhir.validator import FHIRValidator
from app.reconciliation.revenue_analyzer import RevenueAnalyzer
from app.database import (
    SessionLocal, save_document, save_extraction, save_fhir,
    save_reconciliation, get_analytics, DocumentRecord,
)
from app.exceptions import (
    DocumentNotFoundError, FileTooLargeError, UnsupportedFileTypeError,
)

router = APIRouter()

# Initialize components
pdf_parser = PDFParser()
classifier = DocumentClassifier()
nlp_pipeline = NLPPipeline()
clinical_extractor = ClinicalExtractor(nlp_pipeline)
financial_extractor = FinancialExtractor()
fhir_mapper = FHIRMapper()
fhir_validator = FHIRValidator()
revenue_analyzer = RevenueAnalyzer()

# In-memory cache alongside DB persistence
_cache: dict[str, dict] = {}

ALLOWED_EXTENSIONS = (".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".txt")
MAX_FILE_SIZE = 50 * 1024 * 1024


def _get_doc(doc_id: str) -> dict:
    if doc_id not in _cache:
        raise DocumentNotFoundError(doc_id)
    return _cache[doc_id]


# ─── Core Endpoints ────────────────────────────────────────────────

@router.post("/upload", response_model=UploadResponse, summary="Upload a medical document")
async def upload_document(file: UploadFile = File(...)):
    """Upload and process a medical document (PDF, image, or text file).

    Supported formats: PDF, PNG, JPG, TIFF, TXT | Max: 50MB
    """
    if not file.filename:
        raise UnsupportedFileTypeError("(empty)", ALLOWED_EXTENSIONS)

    if not any(file.filename.lower().endswith(ext) for ext in ALLOWED_EXTENSIONS):
        raise UnsupportedFileTypeError(file.filename, ALLOWED_EXTENSIONS)

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise FileTooLargeError(file.filename, len(content) / (1024 * 1024))

    doc_id = str(uuid.uuid4())[:8]

    if file.filename.lower().endswith(".txt"):
        text = content.decode("utf-8", errors="replace")
        pages = 1
    else:
        result = pdf_parser.extract_text(file_bytes=content)
        text = result["text"]
        pages = result["pages"]

    doc_type, confidence = classifier.classify(text)

    _cache[doc_id] = {
        "filename": file.filename, "text": text, "pages": pages,
        "doc_type": doc_type, "confidence": confidence,
    }

    db = SessionLocal()
    try:
        save_document(db, doc_id, file.filename, doc_type.value, pages, text[:10000], len(content))
    finally:
        db.close()

    logger.info(f"Uploaded {file.filename} -> {doc_id} ({doc_type.value}, {confidence:.0%})")
    return UploadResponse(document_id=doc_id, filename=file.filename, document_type=doc_type, pages=pages)


@router.get("/extract/{document_id}", response_model=ExtractionResult, summary="Extract clinical & financial data")
async def extract_data(document_id: str):
    """Extract clinical and financial data from an uploaded document using NLP."""
    doc = _get_doc(document_id)

    clinical = clinical_extractor.extract(doc["text"])
    financial = financial_extractor.extract(doc["text"])

    result = ExtractionResult(
        document_id=document_id, document_type=doc["doc_type"],
        clinical=clinical, financial=financial,
        raw_text=doc["text"][:5000], extraction_timestamp=datetime.now().isoformat(),
    )
    _cache[document_id]["extraction"] = result

    db = SessionLocal()
    try:
        save_extraction(db, document_id, result.model_dump())
    finally:
        db.close()

    return result


@router.get("/fhir/{document_id}", response_model=FHIRMappingResult, summary="Map to FHIR R4 resources")
async def map_to_fhir(document_id: str):
    """Map extracted data to HL7 FHIR R4 resources and create a validated Bundle."""
    doc = _get_doc(document_id)

    if "extraction" not in doc:
        await extract_data(document_id)

    fhir_result = fhir_mapper.map(_cache[document_id]["extraction"])
    validation = fhir_validator.validate_bundle(fhir_result.bundle) if fhir_result.bundle else {}
    _cache[document_id]["fhir"] = fhir_result

    db = SessionLocal()
    try:
        save_fhir(db, document_id, fhir_result.bundle, validation.get("valid", False), len(validation.get("errors", [])))
    finally:
        db.close()

    return fhir_result


@router.get("/fhir/{document_id}/validate", summary="Validate FHIR bundle")
async def validate_fhir(document_id: str):
    """Validate FHIR bundle for structural correctness."""
    doc = _get_doc(document_id)
    if "fhir" not in doc:
        await map_to_fhir(document_id)
    return fhir_validator.validate_bundle(_cache[document_id]["fhir"].bundle)


@router.get("/reconcile/{document_id}", response_model=ReconciliationResult, summary="Revenue reconciliation")
async def reconcile(document_id: str):
    """Run revenue reconciliation analysis to detect billing discrepancies."""
    doc = _get_doc(document_id)

    if "extraction" not in doc:
        await extract_data(document_id)

    result = revenue_analyzer.analyze(_cache[document_id]["extraction"])
    _cache[document_id]["reconciliation"] = result

    db = SessionLocal()
    try:
        save_reconciliation(db, document_id, result.model_dump())
    finally:
        db.close()

    return result


# ─── Pipeline Endpoints ────────────────────────────────────────────

@router.post("/pipeline", response_model=PipelineResult, summary="Run complete pipeline")
async def run_pipeline(file: UploadFile = File(...)):
    """Run the complete normalization pipeline: Upload -> Extract -> FHIR Map -> Reconcile."""
    start_time = time.time()
    upload = await upload_document(file)
    extraction = await extract_data(upload.document_id)
    fhir_result = await map_to_fhir(upload.document_id)
    reconciliation = await reconcile(upload.document_id)

    return PipelineResult(
        document_id=upload.document_id, filename=upload.filename,
        document_type=upload.document_type, extraction=extraction,
        fhir_mapping=fhir_result, reconciliation=reconciliation,
        processing_time_seconds=round(time.time() - start_time, 2),
    )


@router.post("/batch", summary="Batch process multiple documents")
async def batch_pipeline(files: list[UploadFile] = File(...)):
    """Process multiple documents through the complete pipeline."""
    results = []
    total_start = time.time()

    for file in files:
        try:
            start = time.time()
            upload = await upload_document(file)
            extraction = await extract_data(upload.document_id)
            fhir_result = await map_to_fhir(upload.document_id)
            recon = await reconcile(upload.document_id)

            results.append({
                "document_id": upload.document_id,
                "filename": upload.filename,
                "document_type": upload.document_type.value,
                "status": "success",
                "diagnoses": len(extraction.clinical.diagnoses),
                "procedures": len(extraction.clinical.procedures),
                "fhir_resources": fhir_result.bundle["total"] if fhir_result.bundle else 0,
                "reconciliation_score": recon.reconciliation_score,
                "discrepancies": recon.total_discrepancies,
                "revenue_impact": recon.estimated_revenue_impact,
                "processing_time": round(time.time() - start, 2),
            })
        except Exception as e:
            logger.error(f"Batch failed for {file.filename}: {e}")
            results.append({"filename": file.filename, "status": "error", "error": str(e)})

    return {
        "total_files": len(files),
        "successful": sum(1 for r in results if r.get("status") == "success"),
        "failed": sum(1 for r in results if r.get("status") == "error"),
        "total_processing_time": round(time.time() - total_start, 2),
        "results": results,
    }


# ─── Analytics & Export ────────────────────────────────────────────

@router.get("/analytics", summary="Get aggregate analytics")
async def analytics():
    """Get aggregate analytics across all processed documents."""
    db = SessionLocal()
    try:
        return get_analytics(db)
    finally:
        db.close()


@router.get("/documents", summary="List all documents")
async def list_documents(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    """List all processed documents with pagination."""
    db = SessionLocal()
    try:
        docs = db.query(DocumentRecord).order_by(DocumentRecord.created_at.desc()).offset(offset).limit(limit).all()
        total = db.query(DocumentRecord).count()
    finally:
        db.close()

    return {
        "total": total, "limit": limit, "offset": offset,
        "documents": [{
            "document_id": d.id, "filename": d.filename, "document_type": d.document_type,
            "pages": d.pages, "status": d.status, "file_size_bytes": d.file_size_bytes,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        } for d in docs],
    }


@router.get("/export/{document_id}/csv", summary="Export discrepancies as CSV")
async def export_csv(document_id: str):
    """Export reconciliation discrepancies as a downloadable CSV file."""
    doc = _get_doc(document_id)
    if "reconciliation" not in doc:
        await reconcile(document_id)

    recon = _cache[document_id]["reconciliation"]
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Type", "Severity", "Description", "Clinical Item", "Billing Item", "Suggested Action", "Revenue Impact"])
    for d in recon.discrepancies:
        writer.writerow([d.discrepancy_type.value, d.severity, d.description, d.clinical_item or "", d.billing_item or "", d.suggested_action, d.revenue_impact or 0])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=discrepancies_{document_id}.csv"},
    )


@router.post("/process-text", summary="Process raw text directly")
async def process_raw_text(text: str):
    """Process raw text directly (for demo/testing without file upload)."""
    doc_id = str(uuid.uuid4())[:8]
    doc_type, confidence = classifier.classify(text)
    clinical = clinical_extractor.extract(text)
    financial = financial_extractor.extract(text)

    extraction = ExtractionResult(
        document_id=doc_id, document_type=doc_type, clinical=clinical,
        financial=financial, raw_text=text[:5000], extraction_timestamp=datetime.now().isoformat(),
    )
    fhir_result = fhir_mapper.map(extraction)
    reconciliation = revenue_analyzer.analyze(extraction)

    return {
        "document_id": doc_id, "document_type": doc_type.value,
        "classification_confidence": confidence,
        "extraction": extraction.model_dump(),
        "fhir_bundle": fhir_result.bundle,
        "reconciliation": reconciliation.model_dump(),
    }
