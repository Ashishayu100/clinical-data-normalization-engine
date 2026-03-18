<div align="center">

# 🏥 AI-Powered Clinical & Administrative Data Normalization Engine

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.29-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io)
[![FHIR R4](https://img.shields.io/badge/HL7%20FHIR-R4-E44D26?logo=data:image/svg+xml;base64,&logoColor=white)](https://hl7.org/fhir/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-Passing-brightgreen?logo=pytest)](tests/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](Dockerfile)
[![Code Style](https://img.shields.io/badge/Code%20Style-Ruff-D7FF64?logo=ruff)](https://docs.astral.sh/ruff/)

**An intelligent normalization layer that bridges the gap between hospital clinical data and payer billing requirements.**

*Ingest medical documents → Extract clinical & financial data with NLP → Map to FHIR R4 → Detect billing discrepancies automatically*

[Quick Start](#-quick-start) · [Architecture](#-architecture) · [API Docs](#-api-endpoints) · [Demo](#-demo) · [Contributing](#-contributing)

</div>

---

## 📋 Problem Statement (PS-2)

Revenue Reconciliation Management (RCM) inefficiencies arise because:

| Problem | Impact |
|---------|--------|
| Clinical diagnosis ≠ billing codes | **Revenue leakage** from unbilled procedures |
| Procedures not properly coded | **Claim denials** and delayed payments |
| Documents not mapped to structured fields | **Compliance risks** and audit failures |
| No intelligent normalization layer | **Manual review** bottleneck for billing teams |

> **Our Solution:** An end-to-end AI pipeline that automates the entire flow from document ingestion to revenue reconciliation, reducing manual effort by 80%+ and catching billing discrepancies in real-time.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    subgraph Input["📄 Input Layer"]
        A[PDF Documents] --> B[Text Files]
        B --> C[Scanned Images]
    end

    subgraph M1["Module 1: Data Ingestion"]
        D[PDF Parser<br/>pdfplumber]
        E[OCR Engine<br/>pytesseract]
        F[Document Classifier<br/>Weighted Scoring]
    end

    subgraph M2["Module 2: AI Extraction"]
        G[Clinical NLP<br/>spaCy Pipeline]
        H[Financial Parser<br/>Regex + NLP]
        I[Code Matcher<br/>rapidfuzz]
    end

    subgraph M3["Module 3: FHIR Mapping"]
        J[Resource Builder<br/>Patient, Condition, Procedure]
        K[Bundle Creator<br/>FHIR R4 Bundle]
        L[Validator<br/>Structural Checks]
    end

    subgraph M4["Module 4: Reconciliation"]
        M[Discrepancy Detector<br/>5 Detection Types]
        N[Revenue Analyzer<br/>Impact Estimation]
        O[Recommendation Engine<br/>Actionable Insights]
    end

    subgraph Output["📊 Output Layer"]
        P[REST API<br/>FastAPI]
        Q[Dashboard<br/>Streamlit + Plotly]
        R[Database<br/>SQLite]
    end

    Input --> M1 --> M2 --> M3 --> M4 --> Output
```

### System Flow

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  INGESTION   │────▶│  EXTRACTION  │────▶│  FHIR MAP   │────▶│  RECONCILE  │
│              │     │              │     │              │     │              │
│ PDF + OCR    │     │ Clinical NLP │     │ 7 Resource   │     │ 5 Detection │
│ Auto-Classify│     │ Financial    │     │   Types      │     │   Types     │
│ Table Extract│     │ Confidence   │     │ Validated    │     │ Score 0-100 │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
```

---

## ✨ Key Features

### Module 1: Data Ingestion
- **PDF parsing** with pdfplumber — text + table extraction
- **OCR fallback** with pytesseract for scanned/image documents
- **Auto-classification** — identifies discharge summaries, lab reports, bills, claims, prescriptions using weighted keyword scoring (25+ patterns per type)

### Module 2: AI Extraction Layer
- **Clinical extraction** — patient demographics, diagnoses (ICD-10), procedures (CPT), medications, lab results, chief complaint
- **Financial extraction** — billing line items, total charges, insurance coverage, claim numbers
- **spaCy NLP pipeline** — entity recognition, section segmentation, date/number extraction
- **Confidence scoring** on every extracted entity

### Module 3: FHIR R4 Mapping Engine
- Maps to **7 FHIR R4 resource types**: Patient, Encounter, Condition, Procedure, Observation, MedicationStatement, Claim
- Creates validated **FHIR Bundles** with proper coding systems (ICD-10-CM, CPT, LOINC)
- **Structural validation** with error/warning reporting

### Module 4: Revenue Reconciliation
- **Fuzzy code matching** (ICD-10 / CPT) with auto-suggestions using rapidfuzz
- **5 discrepancy types detected:**
  - 🔴 Missing billing codes
  - 🔴 Unbilled documented procedures (revenue leaks)
  - 🟠 Code mismatches (clinical vs billing)
  - 🟠 Duplicate charges
  - 🟡 Missing clinical documentation for high-value items
- **Reconciliation scoring** (0-100) with severity-weighted analysis
- **Revenue impact estimation** per discrepancy
- **Actionable recommendations** for billing teams

### Additional Features
- **Batch processing** — process multiple documents simultaneously
- **Interactive Plotly charts** — 7 visualization types (gauges, bars, pies, scatter)
- **CSV/JSON export** for all results
- **SQLite persistence** — full history and analytics
- **REST API** with OpenAPI documentation
- **Docker + Docker Compose** for one-command deployment

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Tesseract OCR (optional, for scanned PDFs)

### Installation

```bash
# Clone
git clone https://github.com/your-username/clinical-normalization-engine.git
cd clinical-normalization-engine

# Install
pip install -r requirements.txt
python -m spacy download en_core_web_sm

# Or use Make
make install
```

### Run

```bash
# API Server (port 8000)
make run-api

# Streamlit Dashboard (port 8501)
make run-ui

# Or use Docker Compose
docker-compose up --build
```

### Quick Demo

```bash
# Run demo on all sample documents
python -m demo.run_demo
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/v1/upload` | Upload a medical document (PDF/TXT/Image) |
| `GET` | `/api/v1/extract/{id}` | Extract clinical & financial data |
| `GET` | `/api/v1/fhir/{id}` | Map to FHIR R4 resources |
| `GET` | `/api/v1/fhir/{id}/validate` | Validate FHIR bundle |
| `GET` | `/api/v1/reconcile/{id}` | Run revenue reconciliation |
| `POST` | `/api/v1/pipeline` | **Full pipeline** (upload → extract → FHIR → reconcile) |
| `POST` | `/api/v1/batch` | **Batch process** multiple documents |
| `GET` | `/api/v1/analytics` | Aggregate analytics across all documents |
| `GET` | `/api/v1/documents` | List all processed documents (paginated) |
| `GET` | `/api/v1/export/{id}/csv` | Export discrepancies as CSV |

> Interactive API docs: `http://localhost:8000/docs`

---

## 📊 Demo Results

Results from running the pipeline on a sample discharge summary:

| Metric | Result |
|--------|--------|
| Document Classification | Discharge Summary (95% confidence) |
| Diagnoses Extracted | 4 (with ICD-10 codes) |
| Procedures Identified | 3 (with CPT matching) |
| Medications Captured | 6 (name + dosage + frequency) |
| Lab Results Parsed | 9 (with units and values) |
| FHIR Resources Generated | 18 (validated bundle) |
| Billing Discrepancies | 3 detected |
| Reconciliation Score | 85/100 |
| Revenue Impact | ₹4,000+ identified |
| Processing Time | < 2 seconds |

---

## 📁 Project Structure

```
clinical-normalization-engine/
├── app/
│   ├── main.py                          # FastAPI app with middleware
│   ├── database.py                      # SQLAlchemy + SQLite persistence
│   ├── exceptions.py                    # Custom exception hierarchy
│   ├── api/
│   │   └── routes.py                    # 10 REST endpoints
│   ├── models/
│   │   └── schemas.py                   # 20+ Pydantic models
│   ├── ingestion/
│   │   ├── pdf_parser.py                # PDF/OCR text extraction
│   │   └── document_classifier.py       # Auto document classification
│   ├── extraction/
│   │   ├── nlp_pipeline.py              # spaCy NLP pipeline
│   │   ├── clinical_extractor.py        # Clinical data extraction
│   │   └── financial_extractor.py       # Financial data extraction
│   ├── fhir/
│   │   ├── resources.py                 # FHIR R4 resource builders
│   │   ├── mapper.py                    # Extraction → FHIR mapper
│   │   └── validator.py                 # FHIR validation engine
│   └── reconciliation/
│       ├── code_matcher.py              # ICD-10/CPT fuzzy matching
│       ├── discrepancy_detector.py      # 5-type discrepancy detection
│       └── revenue_analyzer.py          # Revenue analysis engine
├── tests/                               # pytest suite (30+ tests)
│   ├── conftest.py                      # Shared fixtures
│   ├── test_ingestion.py
│   ├── test_extraction.py
│   ├── test_fhir.py
│   └── test_reconciliation.py
├── demo/
│   ├── samples/                         # 3 sample medical documents
│   ├── expected_outputs/                # Pre-generated results
│   └── run_demo.py                      # Demo runner script
├── streamlit_app.py                     # Interactive dashboard (Plotly)
├── docker-compose.yml                   # One-command deployment
├── Dockerfile
├── Makefile                             # Dev convenience commands
├── pyproject.toml                       # Modern Python packaging
├── requirements.txt
├── .github/workflows/ci.yml            # CI/CD pipeline
└── LICENSE
```

---

## 🛠️ Tech Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Backend** | FastAPI, Pydantic v2 | REST API, data validation |
| **Frontend** | Streamlit, Plotly | Interactive dashboard, charts |
| **NLP** | spaCy | Entity recognition, section parsing |
| **Document** | pdfplumber, pytesseract | PDF parsing, OCR |
| **Healthcare** | FHIR R4 | Standard resource mapping |
| **Matching** | rapidfuzz | Fuzzy ICD-10/CPT code matching |
| **Database** | SQLAlchemy, SQLite | Persistent storage, analytics |
| **Testing** | pytest, pytest-cov | Unit + integration tests |
| **DevOps** | Docker, GitHub Actions | Containerization, CI/CD |
| **Linting** | Ruff | Code quality |

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# With coverage report
pytest tests/ -v --cov=app --cov-report=term-missing

# Using Make
make test-cov
```

---

## 🐳 Deployment

```bash
# Docker Compose (recommended)
docker-compose up --build

# Access:
# API:       http://localhost:8000/docs
# Dashboard: http://localhost:8501
```

---

## 🗺️ Roadmap

- [x] PDF/OCR document ingestion
- [x] Clinical + financial NLP extraction
- [x] FHIR R4 mapping with validation
- [x] Revenue reconciliation with 5 detection types
- [x] Batch processing
- [x] Interactive Plotly dashboard
- [x] SQLite persistence + analytics
- [x] Docker + CI/CD pipeline
- [ ] ML-based code prediction (neural ICD-10 classifier)
- [ ] HL7 v2 / CDA document support
- [ ] Real-time WebSocket updates for batch jobs
- [ ] HIPAA-compliant audit logging
- [ ] Multi-language support (Hindi medical records)

---

## 📚 References

- [HL7 FHIR R4 Specification](https://hl7.org/fhir/R4/)
- [ICD-10-CM Coding Guidelines](https://www.cms.gov/medicare/coding-billing/icd-10-codes)
- [CPT Code Reference](https://www.ama-assn.org/practice-management/cpt)
- [NHA Health Claims Exchange](https://nha.gov.in/)

---

## 👥 Key Stakeholders

- Hospital billing teams
- RCM managers
- TPA coordination staff
- Claims processing executives

---

## 📄 License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.

---

<div align="center">

**Built for the Jilo Hackathon — PS-2**

*AI-Powered Clinical & Administrative Data Normalization Engine*

</div>
