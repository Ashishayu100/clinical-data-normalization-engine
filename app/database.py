"""SQLite database layer with SQLAlchemy for persistent storage."""

from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from sqlalchemy import create_engine, Column, String, Float, Integer, Text, DateTime, Boolean
from sqlalchemy.orm import sessionmaker, declarative_base
from loguru import logger

DATABASE_PATH = Path(__file__).resolve().parent.parent / "data" / "clinical_norm.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False}, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class DocumentRecord(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True)
    filename = Column(String, nullable=False)
    document_type = Column(String, nullable=False, default="unknown")
    pages = Column(Integer, default=0)
    file_size_bytes = Column(Integer, default=0)
    raw_text = Column(Text, default="")
    status = Column(String, default="uploaded")  # uploaded, extracted, mapped, reconciled
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ExtractionRecord(Base):
    __tablename__ = "extractions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(String, nullable=False, index=True)
    extraction_json = Column(Text, nullable=False)  # Full ExtractionResult as JSON
    diagnoses_count = Column(Integer, default=0)
    procedures_count = Column(Integer, default=0)
    medications_count = Column(Integer, default=0)
    lab_results_count = Column(Integer, default=0)
    total_charges = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class FHIRRecord(Base):
    __tablename__ = "fhir_mappings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(String, nullable=False, index=True)
    bundle_json = Column(Text, nullable=False)
    resource_count = Column(Integer, default=0)
    is_valid = Column(Boolean, default=False)
    validation_errors = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)


class ReconciliationRecord(Base):
    __tablename__ = "reconciliations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(String, nullable=False, index=True)
    reconciliation_json = Column(Text, nullable=False)
    score = Column(Float, default=0.0)
    discrepancy_count = Column(Integer, default=0)
    revenue_impact = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    """Create all tables."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    logger.info(f"Database initialized at {DATABASE_PATH}")


def get_db():
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def save_document(db, doc_id: str, filename: str, doc_type: str, pages: int, text: str, file_size: int = 0):
    record = DocumentRecord(
        id=doc_id, filename=filename, document_type=doc_type,
        pages=pages, raw_text=text, file_size_bytes=file_size, status="uploaded",
    )
    db.merge(record)
    db.commit()
    return record


def save_extraction(db, doc_id: str, extraction_dict: dict):
    record = ExtractionRecord(
        document_id=doc_id,
        extraction_json=json.dumps(extraction_dict, default=str),
        diagnoses_count=len(extraction_dict.get("clinical", {}).get("diagnoses", [])),
        procedures_count=len(extraction_dict.get("clinical", {}).get("procedures", [])),
        medications_count=len(extraction_dict.get("clinical", {}).get("medications", [])),
        lab_results_count=len(extraction_dict.get("clinical", {}).get("lab_results", [])),
        total_charges=extraction_dict.get("financial", {}).get("financial", {}).get("total_charges"),
    )
    db.add(record)
    # Update document status
    doc = db.query(DocumentRecord).filter_by(id=doc_id).first()
    if doc:
        doc.status = "extracted"
    db.commit()
    return record


def save_fhir(db, doc_id: str, bundle: dict, is_valid: bool, error_count: int):
    resource_count = bundle.get("total", 0) if bundle else 0
    record = FHIRRecord(
        document_id=doc_id,
        bundle_json=json.dumps(bundle, default=str),
        resource_count=resource_count,
        is_valid=is_valid,
        validation_errors=error_count,
    )
    db.add(record)
    doc = db.query(DocumentRecord).filter_by(id=doc_id).first()
    if doc:
        doc.status = "mapped"
    db.commit()
    return record


def save_reconciliation(db, doc_id: str, recon_dict: dict):
    record = ReconciliationRecord(
        document_id=doc_id,
        reconciliation_json=json.dumps(recon_dict, default=str),
        score=recon_dict.get("reconciliation_score", 0),
        discrepancy_count=recon_dict.get("total_discrepancies", 0),
        revenue_impact=recon_dict.get("estimated_revenue_impact", 0),
    )
    db.add(record)
    doc = db.query(DocumentRecord).filter_by(id=doc_id).first()
    if doc:
        doc.status = "reconciled"
    db.commit()
    return record


def get_analytics(db) -> dict:
    """Get aggregate analytics across all processed documents."""
    total_docs = db.query(DocumentRecord).count()
    total_extractions = db.query(ExtractionRecord).count()
    total_reconciliations = db.query(ReconciliationRecord).count()

    # Aggregate extraction stats
    from sqlalchemy import func
    ext_stats = db.query(
        func.sum(ExtractionRecord.diagnoses_count),
        func.sum(ExtractionRecord.procedures_count),
        func.sum(ExtractionRecord.medications_count),
        func.sum(ExtractionRecord.lab_results_count),
        func.sum(ExtractionRecord.total_charges),
    ).first()

    # Reconciliation stats
    recon_stats = db.query(
        func.avg(ReconciliationRecord.score),
        func.sum(ReconciliationRecord.discrepancy_count),
        func.sum(ReconciliationRecord.revenue_impact),
    ).first()

    # Document type distribution
    type_dist = db.query(
        DocumentRecord.document_type, func.count(DocumentRecord.id)
    ).group_by(DocumentRecord.document_type).all()

    return {
        "total_documents": total_docs,
        "total_extractions": total_extractions,
        "total_reconciliations": total_reconciliations,
        "total_diagnoses_extracted": ext_stats[0] or 0,
        "total_procedures_extracted": ext_stats[1] or 0,
        "total_medications_extracted": ext_stats[2] or 0,
        "total_lab_results_extracted": ext_stats[3] or 0,
        "total_charges_processed": ext_stats[4] or 0,
        "avg_reconciliation_score": round(recon_stats[0] or 0, 1),
        "total_discrepancies_found": recon_stats[1] or 0,
        "total_revenue_impact": round(recon_stats[2] or 0, 2),
        "document_type_distribution": {t: c for t, c in type_dist},
    }
